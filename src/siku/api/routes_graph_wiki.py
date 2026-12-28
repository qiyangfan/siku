"""图谱（/api/graph*）与 wiki（/api/wiki*）路由：构建写盘与只读查询。

依赖在注册期经闭包参数捕获（与 routes_library 同一口径），不读请求期
application.state；不 import 应用工厂，避免循环导入。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse

from siku.api.http_help import (
    HTTP_WRITE_LOCK_TIMEOUT_SECS,
    LIBRARY_BUSY_RESPONSE,
    GraphBuilder,
    GraphExtractorFactory,
    SummarizerFactory,
    WikiGenerator,
    error_response,
    log_and_map,
)
from siku.api.messages import map_domain_error, map_read_error
from siku.api.models import (
    GraphExtractorResponse,
    GraphRequest,
    GraphResponse,
    GraphSearchResponse,
    GraphStatsResponse,
    GraphSubgraphResponse,
    WikiEntriesResponse,
    WikiEntryDetailResponse,
    WikiRequest,
    WikiResponse,
)
from siku.api.reading import (
    graph_neighbors,
    graph_overview,
    graph_search,
    graph_stats,
    list_wiki_entries,
    read_wiki_entry,
)
from siku.graph.community import SummaryIdentity
from siku.graph.models import GraphExtractor
from siku.sync.locking import LibraryWriteBusyError, library_write_guard_for
from siku.sync.registry import SyncRegistry
from siku.wiki.summarizer import Summarizer

logger = logging.getLogger(__name__)

# 图谱查询面的界限（HTTP Query 与 MCP Field 两入口同值，单点声明防漂移）。
GRAPH_SEARCH_DEFAULT_LIMIT = 20
GRAPH_SEARCH_MAX_LIMIT = 100
GRAPH_NEIGHBORS_DEFAULT_LIMIT = 50
GRAPH_NEIGHBORS_MAX_LIMIT = 200
GRAPH_NEIGHBORS_MAX_DEPTH = 2


def register_graph_wiki_routes(
    application: FastAPI,
    *,
    vault: Path,
    data_dir: Path,
    graph_extractor_factory: GraphExtractorFactory,
    graph_builder: GraphBuilder,
    wiki_generator: WikiGenerator,
    summarizer_factory: SummarizerFactory,
    api_key_env: str,
    sync_registry: SyncRegistry,
) -> None:
    """注册图谱与 wiki 路由；依赖在注册期经闭包捕获，请求期不再读 state。"""
    _register_graph_build(
        application,
        vault=vault,
        data_dir=data_dir,
        graph_extractor_factory=graph_extractor_factory,
        graph_builder=graph_builder,
        summarizer_factory=summarizer_factory,
        wiki_generator=wiki_generator,
        api_key_env=api_key_env,
        sync_registry=sync_registry,
    )
    _register_graph_views(application, data_dir=data_dir, api_key_env=api_key_env)
    _register_wiki_build(
        application,
        vault=vault,
        data_dir=data_dir,
        wiki_generator=wiki_generator,
        summarizer_factory=summarizer_factory,
        api_key_env=api_key_env,
        sync_registry=sync_registry,
    )
    _register_wiki_views(application, data_dir=data_dir, api_key_env=api_key_env)


def _register_graph_build(
    application: FastAPI,
    *,
    vault: Path,
    data_dir: Path,
    graph_extractor_factory: GraphExtractorFactory,
    graph_builder: GraphBuilder,
    wiki_generator: WikiGenerator,
    summarizer_factory: SummarizerFactory,
    api_key_env: str,
    sync_registry: SyncRegistry,
) -> None:
    """注册图谱与 wiki 构建路由。"""

    @application.post("/api/graph", response_model=GraphResponse)
    def graph(request: GraphRequest) -> GraphResponse | JSONResponse:
        target_vault = request.vault or vault
        target_data_dir = request.data_dir or data_dir
        extractor: GraphExtractor | None = None
        try:
            configured_extractor = graph_extractor_factory()
            extractor = configured_extractor
            # 图谱构建与移除、摄取共用写锁与中断移除恢复（统一守卫）。
            with library_write_guard_for(
                target_vault=target_vault,
                data_dir=target_data_dir,
                managed_data_dir=data_dir,
                registry=sync_registry,
                timeout=HTTP_WRITE_LOCK_TIMEOUT_SECS,
            ):
                result = graph_builder(
                    target_vault,
                    target_data_dir,
                    extractor,
                    rebuild=request.rebuild,
                    summary_identity=SummaryIdentity(model_id=extractor.model_id),
                )
        except LibraryWriteBusyError:
            # 资源由 finally 统一关闭，这里只转错误响应。
            return error_response(*LIBRARY_BUSY_RESPONSE)
        except Exception as exc:
            return log_and_map(
                logger,
                "API graph",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_domain_error(e, api_key_env=api_key_env, surface="http"),
            )
        finally:
            if extractor is not None:
                extractor.close()
        report = result.report
        return GraphResponse(
            chunks=report.counts.chunks,
            nodes=report.counts.nodes,
            edges=report.counts.edges,
            communities=report.counts.communities,
            ambiguous_entities=report.counts.ambiguous_entities,
            cache_hits=report.calls.cache_hits,
            llm_calls=report.calls.llm_calls,
            warnings=list(report.warnings),
            empty_corpus=result.empty_corpus,
            extractor=GraphExtractorResponse(
                id=report.identity.extractor_id,
                model=report.identity.model_id,
                prompt_version=report.identity.prompt_version,
            ),
        )

    # HTTP 面不随图谱构建顺带生成 wiki（与 CLI 面的分叉见 graph-wiki spec「空语料的
    # 两面行为」）：`empty_corpus` 经响应字段返回，由客户端（WikiView 两段式引导）决策。


def _register_graph_views(
    application: FastAPI,
    *,
    data_dir: Path,
    api_key_env: str,
) -> None:
    @application.get("/api/graph/stats", response_model=GraphStatsResponse)
    def graph_stats_view() -> GraphStatsResponse | JSONResponse:
        """读取节点、边与社区计数及类型分布。"""
        try:
            return graph_stats(data_dir)
        except Exception as exc:
            return log_and_map(
                logger,
                "API graph stats",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_read_error(e, api_key_env=api_key_env),
            )

    @application.get("/api/graph/overview", response_model=GraphSubgraphResponse)
    def graph_overview_view(
        limit: Annotated[int, Query(ge=1, le=500)] = 200,
    ) -> GraphSubgraphResponse | JSONResponse:
        """返回度数最高的 N 个节点及它们之间的边；超限时标记截断。"""
        try:
            return graph_overview(data_dir, limit=limit)
        except Exception as exc:
            return log_and_map(
                logger,
                "API graph overview",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_read_error(e, api_key_env=api_key_env),
            )

    @application.get("/api/graph/search", response_model=GraphSearchResponse)
    def graph_search_view(
        q: Annotated[str, Query(min_length=1)],
        limit: Annotated[int, Query(ge=1, le=GRAPH_SEARCH_MAX_LIMIT)] = GRAPH_SEARCH_DEFAULT_LIMIT,
    ) -> GraphSearchResponse | JSONResponse:
        """按名称大小写不敏感包含匹配搜索实体，按度数降序，超限时标记截断。"""
        if not q.strip():
            return error_response(422, "invalid_request", "请求参数无效，请检查后重试。")
        try:
            return graph_search(data_dir, query=q, limit=limit)
        except Exception as exc:
            return log_and_map(
                logger,
                "API graph search",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_read_error(e, api_key_env=api_key_env),
            )

    @application.get("/api/graph/neighbors/{entity_id}", response_model=GraphSubgraphResponse)
    def graph_neighbors_view(
        entity_id: str,
        limit: Annotated[
            int, Query(ge=1, le=GRAPH_NEIGHBORS_MAX_LIMIT)
        ] = GRAPH_NEIGHBORS_DEFAULT_LIMIT,
        depth: Annotated[int, Query(ge=1, le=GRAPH_NEIGHBORS_MAX_DEPTH)] = 1,
    ) -> GraphSubgraphResponse | JSONResponse:
        """返回中心节点的有界 BFS 邻域；节点数超限时标记截断。"""
        try:
            return graph_neighbors(data_dir, entity_id, limit=limit, depth=depth)
        except Exception as exc:
            return log_and_map(
                logger,
                "API graph neighbors",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_read_error(e, api_key_env=api_key_env),
            )


def _register_wiki_build(
    application: FastAPI,
    *,
    vault: Path,
    data_dir: Path,
    wiki_generator: WikiGenerator,
    summarizer_factory: SummarizerFactory,
    api_key_env: str,
    sync_registry: SyncRegistry,
) -> None:
    @application.post("/api/wiki", response_model=WikiResponse)
    def wiki(request: WikiRequest) -> WikiResponse | JSONResponse:
        target_data_dir = request.data_dir or data_dir
        summarizer: Summarizer | None = None
        try:
            summarizer = summarizer_factory()
            # wiki 写盘与移除共用写锁与中断移除恢复（统一守卫，清理态跟随实际写入的
            # data_dir；隔离目标不拦）。
            with library_write_guard_for(
                target_vault=vault,
                data_dir=target_data_dir,
                managed_data_dir=data_dir,
                registry=sync_registry,
                timeout=HTTP_WRITE_LOCK_TIMEOUT_SECS,
            ):
                result = wiki_generator(target_data_dir, summarizer)
        except LibraryWriteBusyError:
            # 资源由 finally 统一关闭，这里只转错误响应。
            return error_response(*LIBRARY_BUSY_RESPONSE)
        except Exception as exc:
            return log_and_map(
                logger,
                "API wiki",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_domain_error(e, api_key_env=api_key_env, surface="http"),
            )
        finally:
            if summarizer is not None:
                summarizer.close()
        return WikiResponse(
            entries=result.entry_count,
            cache_hits=result.cache_hits,
            llm_calls=result.llm_calls,
            empty_graph=result.empty_graph,
        )


def _register_wiki_views(application: FastAPI, *, data_dir: Path, api_key_env: str) -> None:
    """注册 wiki 只读路由。"""

    @application.get("/api/wiki/entries", response_model=WikiEntriesResponse)
    def wiki_entries_view() -> WikiEntriesResponse | JSONResponse:
        """读取 data/wiki/entries 下的条目清单，不触发生成。"""
        try:
            entries = list_wiki_entries(data_dir)
        except Exception as exc:
            return log_and_map(
                logger,
                "API wiki entries listing",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_read_error(e, api_key_env=api_key_env),
            )
        return WikiEntriesResponse(entries=entries)

    @application.get("/api/wiki/entries/{community_id}", response_model=WikiEntryDetailResponse)
    def wiki_entry_view(community_id: int) -> WikiEntryDetailResponse | JSONResponse:
        """读取单条 wiki 的 Markdown 与时效元数据。"""
        try:
            return read_wiki_entry(data_dir, community_id)
        except Exception as exc:
            return log_and_map(
                logger,
                "API wiki entry detail",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_read_error(e, api_key_env=api_key_env),
            )
