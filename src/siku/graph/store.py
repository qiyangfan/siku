"""图谱本体 parquet 落盘与加载：entities/relations/communities 三件。

写读全部确定性排序，产物字节级稳定；写入走临时文件 + `os.replace` 原子替换，
崩溃不留半成品。
"""

from __future__ import annotations

import logging
import os
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from siku.graph.errors import GraphArtifactsMissingError, GraphStoreCorruptError
from siku.graph.models import Community, Entity, Relation, SourceAnchor

logger = logging.getLogger(__name__)

GRAPH_DIR_NAME = "graph"
CACHE_FILE_NAME = "cache.sqlite3"
ENTITIES_FILE = "entities.parquet"
RELATIONS_FILE = "relations.parquet"
COMMUNITIES_FILE = "communities.parquet"

_ANCHOR_SCHEMA = pa.struct(
    [
        pa.field("chunk_id", pa.string(), nullable=False),
        pa.field("source_hash", pa.string(), nullable=False),
        pa.field("note_path", pa.string(), nullable=False),
        pa.field("anchor", pa.string(), nullable=False),
    ]
)
_ENTITIES_SCHEMA = pa.schema(
    [
        pa.field("entity_id", pa.string(), nullable=False),
        pa.field("name", pa.string(), nullable=False),
        pa.field("type", pa.string(), nullable=False),
        pa.field("anchors", pa.list_(_ANCHOR_SCHEMA), nullable=False),
    ]
)
_RELATIONS_SCHEMA = pa.schema(
    [
        pa.field("source_entity", pa.string(), nullable=False),
        pa.field("target_entity", pa.string(), nullable=False),
        pa.field("type", pa.string(), nullable=False),
        # 首见原文证据供 wiki 条目和社区摘要使用。
        pa.field("evidence", pa.string(), nullable=False),
        pa.field("anchors", pa.list_(_ANCHOR_SCHEMA), nullable=False),
    ]
)
_COMMUNITIES_SCHEMA = pa.schema(
    [
        pa.field("community_id", pa.int64(), nullable=False),
        pa.field("member_entity_ids", pa.list_(pa.string()), nullable=False),
        pa.field("level", pa.int64(), nullable=False),
        pa.field("summary_cache_key", pa.string(), nullable=False),
    ]
)


def graph_dir_path(data_dir: Path) -> Path:
    return data_dir / GRAPH_DIR_NAME


def cache_file_path(data_dir: Path) -> Path:
    """抽取/摘要缓存库的唯一位置（`data/graph/cache.sqlite3`）。"""
    return graph_dir_path(data_dir) / CACHE_FILE_NAME


def graph_file_paths(data_dir: Path) -> tuple[Path, Path, Path]:
    graph_dir = graph_dir_path(data_dir)
    return (graph_dir / ENTITIES_FILE, graph_dir / RELATIONS_FILE, graph_dir / COMMUNITIES_FILE)


def save_graph(
    data_dir: Path,
    entities: Sequence[Entity],
    relations: Sequence[Relation],
    communities: Sequence[Community],
) -> None:
    """三件表原子落盘；行序在写入前确定性排序，字节级稳定。"""
    graph_dir = graph_dir_path(data_dir)
    graph_dir.mkdir(parents=True, exist_ok=True)
    _write_parquet(
        graph_dir / ENTITIES_FILE,
        _ENTITIES_SCHEMA,
        [
            {
                "entity_id": entity.entity_id,
                "name": entity.name,
                "type": entity.type,
                "anchors": [anchor_payload(anchor) for anchor in entity.anchors],
            }
            for entity in sorted(entities, key=lambda item: item.entity_id)
        ],
    )
    _write_parquet(
        graph_dir / RELATIONS_FILE,
        _RELATIONS_SCHEMA,
        [
            {
                "source_entity": relation.source_entity_id,
                "target_entity": relation.target_entity_id,
                "type": relation.type,
                "evidence": relation.evidence,
                "anchors": [anchor_payload(anchor) for anchor in relation.anchors],
            }
            for relation in sorted(
                relations,
                key=lambda item: (item.source_entity_id, item.target_entity_id, item.type),
            )
        ],
    )
    _write_parquet(
        graph_dir / COMMUNITIES_FILE,
        _COMMUNITIES_SCHEMA,
        [
            {
                "community_id": community.community_id,
                "member_entity_ids": list(community.member_entity_ids),
                "level": community.level,
                "summary_cache_key": community.summary_cache_key,
            }
            for community in sorted(communities, key=lambda item: item.community_id)
        ],
    )


def anchor_payload(anchor: SourceAnchor) -> dict[str, str]:
    return {
        "chunk_id": anchor.chunk_id,
        "source_hash": anchor.source_hash,
        "note_path": anchor.note_path,
        "anchor": anchor.anchor,
    }


def load_graph(
    data_dir: Path,
) -> tuple[tuple[Entity, ...], tuple[Relation, ...], tuple[Community, ...]]:
    """加载三件表并按实体表解析关系展示名。

    产物缺失抛 `GraphArtifactsMissingError`；文件不可读或三件表引用不一致
    （混版损坏）抛 `GraphStoreCorruptError`——全部为可删除重建的派生物。
    """
    paths = graph_file_paths(data_dir)
    missing = [path for path in paths if not path.is_file()]
    if missing:
        raise GraphArtifactsMissingError(
            "Graph artifacts are missing: "
            + ", ".join(path.name for path in missing)
            + "; run 'siku graph' first"
        )
    entity_rows, relation_rows, community_rows = _read_tables(paths, data_dir)
    entities, entity_names = _load_entities(entity_rows)
    relations = _load_relations(relation_rows, entity_names)
    communities = _load_communities(community_rows, entity_names)
    return entities, relations, communities


def _read_tables(
    paths: tuple[Path, Path, Path], data_dir: Path
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """读取三件 parquet；不可读统一报混版损坏。"""
    entities_path, relations_path, communities_path = paths
    try:
        return (
            pq.read_table(entities_path).to_pylist(),
            pq.read_table(relations_path).to_pylist(),
            pq.read_table(communities_path).to_pylist(),
        )
    except (pa.ArrowInvalid, OSError) as exc:
        raise GraphStoreCorruptError(
            f"Graph artifacts under {data_dir} are not readable parquet: {exc}; "
            "delete the graph data directory and run 'siku graph' to rebuild"
        ) from exc


def _load_entities(
    rows: list[dict[str, Any]],
) -> tuple[tuple[Entity, ...], dict[str, str]]:
    entity_names = {row["entity_id"]: row["name"] for row in rows}
    entities = tuple(
        Entity(
            entity_id=row["entity_id"],
            name=row["name"],
            type=row["type"],
            anchors=_anchors_of(row["anchors"]),
        )
        for row in rows
    )
    return entities, entity_names


def _load_relations(
    rows: list[dict[str, Any]], entity_names: dict[str, str]
) -> tuple[Relation, ...]:
    for row in rows:
        # 关系引用了不存在的实体说明三件表混版，报损坏而不是静默回退裸 id。
        for endpoint in (row["source_entity"], row["target_entity"]):
            if endpoint not in entity_names:
                raise GraphStoreCorruptError(
                    f"Relation references unknown entity {endpoint!r}; "
                    "graph artifacts are inconsistent — delete the graph data "
                    "directory and run 'siku graph' to rebuild"
                )
    return tuple(
        Relation(
            source_entity_id=row["source_entity"],
            target_entity_id=row["target_entity"],
            source_name=entity_names[row["source_entity"]],
            target_name=entity_names[row["target_entity"]],
            type=row["type"],
            evidence=row["evidence"],
            anchors=_anchors_of(row["anchors"]),
        )
        for row in rows
    )


def _load_communities(
    rows: list[dict[str, Any]], entity_names: dict[str, str]
) -> tuple[Community, ...]:
    for community_index, row in enumerate(rows):
        for member_id in row["member_entity_ids"]:
            if member_id not in entity_names:
                raise GraphStoreCorruptError(
                    f"Community {community_index} references unknown entity "
                    f"{member_id!r}; graph artifacts are inconsistent — delete the "
                    "graph data directory and run 'siku graph' to rebuild"
                )
    return tuple(
        Community(
            community_id=row["community_id"],
            member_entity_ids=tuple(row["member_entity_ids"]),
            level=row["level"],
            summary_cache_key=row["summary_cache_key"],
        )
        for row in rows
    )


def _anchors_of(raw: list[dict[str, str]]) -> tuple[SourceAnchor, ...]:
    return tuple(
        SourceAnchor(
            chunk_id=item["chunk_id"],
            source_hash=item["source_hash"],
            note_path=item["note_path"],
            anchor=item["anchor"],
        )
        for item in raw
    )


def _write_parquet(path: Path, schema: pa.Schema, rows: list[dict[str, Any]]) -> None:
    table = pa.Table.from_pylist(rows, schema=schema)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        pq.write_table(table, tmp_path)
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    logger.debug("parquet written: path=%s rows=%d", path, len(rows))
