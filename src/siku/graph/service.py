"""图谱构建编排：扫描 chunk → 缓存优先抽取 → 合并 → 社区发现 → parquet 落盘。

编排约束：
- 逐 chunk 抽取成功即写缓存，中断后重跑自动续传；
- 全部产物在抽取完成后一次性落盘，失败不写半成品图谱；
- `--rebuild` 忽略缓存强制重抽；换模型/换 prompt 版本由缓存键变化显式失效。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import networkx as nx

from siku.graph.cache import ExtractionCache, extraction_cache_key
from siku.graph.community import (
    DEFAULT_SUMMARY_IDENTITY,
    SummaryIdentity,
    build_memory_graph,
    detect_communities,
    internal_relation_triples,
    summary_cache_key,
)
from siku.graph.merge import merge_extractions
from siku.graph.models import Community, GraphExtraction, GraphExtractor, MergedGraph
from siku.graph.report import (
    GraphCallStats,
    GraphCounts,
    GraphHealthReport,
    GraphIdentity,
    scale_warnings,
)
from siku.graph.store import cache_file_path, save_graph
from siku.retrieve.errors import NotesDirMissingError
from siku.retrieve.models import ChunkRecord
from siku.retrieve.notes_reader import read_note
from siku.sync.vault_layout import NOTES_DIR_NAME

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GraphBuildResult:
    """一次图谱构建的产出：体检报告 + 语料是否为空的标记。"""

    report: GraphHealthReport
    empty_corpus: bool


def load_chunks(vault: Path) -> tuple[ChunkRecord, ...]:
    """扫描 `vault/notes/` 全部投影并解析为 chunk 序列（阅读顺序）。

    复用 `retrieve.notes_reader` 的解析器，本模块不重复实现投影解析。
    """
    notes_dir = vault / NOTES_DIR_NAME
    if not notes_dir.is_dir():
        raise NotesDirMissingError(f"No notes directory under vault: {notes_dir}")
    chunks: list[ChunkRecord] = []
    for note in sorted(path for path in notes_dir.rglob("*.md") if path.is_file()):
        _, note_chunks = read_note(note, vault)
        chunks.extend(note_chunks)
    return tuple(chunks)


def _extract_chunks(
    chunks: tuple[ChunkRecord, ...],
    extractor: GraphExtractor,
    cache: ExtractionCache,
    *,
    rebuild: bool,
) -> tuple[list[tuple[ChunkRecord, GraphExtraction]], int, int]:
    """逐 chunk 抽取（缓存优先），返回 (chunk, 抽取) 序列与命中/调用计数。"""
    pairs: list[tuple[ChunkRecord, GraphExtraction]] = []
    cache_hits = 0
    llm_calls = 0
    for chunk in chunks:
        cache_key = extraction_cache_key(
            chunk.chunk_id,
            extractor.extractor_id,
            extractor.model_id,
            extractor.prompt_version,
        )
        extraction = None if rebuild else cache.get_extraction(cache_key)
        if extraction is not None:
            cache_hits += 1
        else:
            logger.info(
                "extracting chunk via LLM: chunk_id=%s extractor=%s model=%s",
                chunk.chunk_id,
                extractor.extractor_id,
                extractor.model_id,
            )
            extraction = extractor.extract(chunk)
            llm_calls += 1
            # 逐 chunk 落缓存：中断重跑自动续传，不重复烧 key
            cache.put_extraction(cache_key, extraction)
        pairs.append((chunk, extraction))
    return pairs, cache_hits, llm_calls


def _community_rows(
    merged: MergedGraph,
    memory_graph: nx.Graph,
    summary_identity: SummaryIdentity,
) -> tuple[Community, ...]:
    """按社区发现结果生成社区记录；摘要键与 wiki 阶段的过期校验共用同一函数。"""
    entity_by_id = {entity.entity_id: entity for entity in merged.entities}
    return tuple(
        Community(
            community_id=community_id,
            member_entity_ids=members,
            level=0,
            summary_cache_key=summary_cache_key(
                [entity_by_id[member] for member in members],
                internal_relation_triples(merged.relations, set(members)),
                identity=summary_identity,
            ),
        )
        for community_id, members in enumerate(detect_communities(memory_graph))
    )


def build_graph(
    vault: Path,
    data_dir: Path,
    extractor: GraphExtractor,
    *,
    rebuild: bool = False,
    summary_identity: SummaryIdentity = DEFAULT_SUMMARY_IDENTITY,
) -> GraphBuildResult:
    """构建图谱并原子落盘三件 parquet，返回体检报告。

    `summary_identity` 是社区摘要缓存键的摘要器身份，必须与后续 `siku wiki`
    使用的摘要器一致。
    """
    chunks = load_chunks(vault)
    cache = ExtractionCache(cache_file_path(data_dir))
    try:
        pairs, cache_hits, llm_calls = _extract_chunks(chunks, extractor, cache, rebuild=rebuild)
        merged = merge_extractions(pairs)
        memory_graph = build_memory_graph(merged.entities, merged.relations)
        communities = _community_rows(merged, memory_graph, summary_identity)
        save_graph(data_dir, merged.entities, merged.relations, communities)
        # 产物发布成功才记录抽取器身份，供自动维护检查配置是否匹配；
        # 构建失败不落身份，避免把旧产物的身份误记为当前通道
        cache.put_build_identity(
            extractor.extractor_id, extractor.model_id, extractor.prompt_version
        )
    finally:
        cache.close()

    edge_count = memory_graph.number_of_edges()
    report = GraphHealthReport(
        identity=GraphIdentity(
            extractor_id=extractor.extractor_id,
            model_id=extractor.model_id,
            prompt_version=extractor.prompt_version,
        ),
        counts=GraphCounts(
            chunks=len(chunks),
            nodes=memory_graph.number_of_nodes(),
            edges=edge_count,
            communities=len(communities),
            ambiguous_entities=len(merged.ambiguous_entity_names),
        ),
        calls=GraphCallStats(cache_hits=cache_hits, llm_calls=llm_calls),
        warnings=scale_warnings(edge_count=edge_count),
    )
    logger.info(
        "graph built: nodes=%d edges=%d communities=%d cache_hits=%d llm_calls=%d",
        report.counts.nodes,
        report.counts.edges,
        report.counts.communities,
        cache_hits,
        llm_calls,
    )
    return GraphBuildResult(report=report, empty_corpus=not chunks)
