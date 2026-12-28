"""FastAPI 应用工厂：只负责 HTTP 契约和领域服务编排。"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import (
    AbstractContextManager,
    asynccontextmanager,
    contextmanager,
    nullcontext,
)
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any
from uuid import uuid4

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from siku import __version__
from siku.api.http_help import (
    HTTP_WRITE_LOCK_TIMEOUT_SECS,
    LIBRARY_BUSY_RESPONSE,
    AnswerProviderFactory,
    GraphBuilder,
    GraphExtractorFactory,
    IndexRunner,
    IngestHandler,
    SearchServiceFactory,
    SummarizerFactory,
    WikiGenerator,
    error_response,
    log_and_map,
)
from siku.api.library import LibraryJobManager, SyncScheduler
from siku.api.library_view import AttachmentDigestCache
from siku.api.messages import map_ask_error, map_domain_error, map_read_error
from siku.api.models import (
    AskCitationResponse,
    AskRequest,
    AskResponse,
    AskRetrievalResponse,
    ErrorResponse,
    HealthResponse,
    IngestRequest,
    IngestResponse,
    NoteDetailResponse,
    NotesPageResponse,
    SearchRequest,
    SearchResponse,
    SearchResultResponse,
    SettingsResponse,
    SettingsTestRequest,
    SettingsTestResponse,
    SettingsUpdateRequest,
    SettingsWriteResponse,
)
from siku.api.reading import list_notes, read_note_detail
from siku.api.routes_graph_wiki import register_graph_wiki_routes
from siku.api.routes_library import register_library_routes
from siku.api.settings import (
    SettingsValidationError,
    apply_update,
    default_config_path,
    embedding_rebuild_warnings,
    map_probe_error,
    masked_view,
    probe_channel,
    resolve_probe_target,
)
from siku.extractors import suffix_whitelist
from siku.graph.extractor import LlmGraphExtractor
from siku.graph.providers import (
    DEFAULT_API_KEY_ENV,
    HttpxLlmProvider,
)
from siku.graph.refresh import (
    GraphRefreshOutcome,
    llm_extractor_factory,
    maybe_refresh_graph,
)
from siku.graph.service import build_graph
from siku.ingest import ingest_path
from siku.model_supply import (
    ChannelValues,
    ModelSupplyConfig,
    build_answer_provider,
    build_embedding_provider,
    build_search_service,
    llm_env_fallback_channel,
    load_config,
    resolve_embedding_channel,
    save_config,
)
from siku.qa.service import run_ask_entry
from siku.retrieve.errors import (
    InvalidQueryError,
    ModelConfigFileError,
    ModelNotAvailableError,
)
from siku.retrieve.indexer import sync_index
from siku.retrieve.models import IndexReport, SearchOptions, SearchResult
from siku.retrieve.service import SearchService
from siku.sync.locking import LibraryWriteBusyError, library_write_guard_for
from siku.sync.registry import SyncRegistry, library_db_path
from siku.sync.scanner import SourcePlan
from siku.sync.service import ScanObserver, SyncService
from siku.wiki.service import generate_wiki
from siku.wiki.summarizer import CommunitySummarizer

logger = logging.getLogger(__name__)

DEFAULT_VAULT = Path("vault")
DEFAULT_DATA_DIR = Path("data")
ALLOWED_CORS_ORIGINS = ("http://127.0.0.1:5173", "http://localhost:5173")
SNAPSHOT_GENERATOR = "uv run python -m siku.api.contract --refresh"


def _supply_search_service(
    data_dir: Path,
    embedding_supply: ChannelValues | None,
    rerank_supply: ChannelValues | None,
    embedding_dimensions: int | None = None,
) -> SearchService:
    """装配检索服务；委托 model_supply 的单一路径（MCP/CLI 同口径）。"""
    return build_search_service(
        embedding_supply,
        rerank_supply,
        data_dir,
        dimensions=embedding_dimensions,
    )


class _SearchSupplyCache:
    """进程内缓存检索服务，跨请求复用 provider 连接池；设置写入后经 :meth:`invalidate` 重建。"""

    def __init__(
        self,
        embedding_supply: ChannelValues | None,
        rerank_supply: ChannelValues | None,
        embedding_dimensions: int | None,
    ) -> None:
        self._embedding_supply = embedding_supply
        self._rerank_supply = rerank_supply
        self._embedding_dimensions = embedding_dimensions
        self._entry: _CachedSearchService | None = None
        self._lock = threading.Lock()

    def get(self, data_dir: Path) -> SearchService:
        with self._lock:
            return self._entry_for(data_dir).service

    @contextmanager
    def lease(self, data_dir: Path) -> Iterator[SearchService]:
        with self._lock:
            entry = self._entry_for(data_dir)
            entry.leases += 1
        try:
            yield entry.service
        finally:
            with self._lock:
                entry.leases -= 1
                if entry.retired and entry.leases == 0:
                    entry.service.close()

    def _entry_for(self, data_dir: Path) -> _CachedSearchService:
        if self._entry is None:
            self._entry = _CachedSearchService(
                _supply_search_service(
                    data_dir,
                    self._embedding_supply,
                    self._rerank_supply,
                    self._embedding_dimensions,
                )
            )
        return self._entry

    def invalidate(self) -> None:
        with self._lock:
            entry = self._entry
            self._entry = None
            if entry is not None:
                entry.retired = True
                if entry.leases == 0:
                    entry.service.close()


class _CachedSearchService:
    def __init__(self, service: SearchService) -> None:
        self.service = service
        self.leases = 0
        self.retired = False


def _llm_provider_factory(
    llm_supply: ChannelValues | None,
) -> Callable[[], HttpxLlmProvider]:
    """每次请求重新解析 LLM 通道并新建 provider，用后由调用方关闭。"""

    def factory() -> HttpxLlmProvider:
        return build_answer_provider(llm_supply)

    return factory


def _supply_index_runner(
    vault: Path,
    data_dir: Path,
    embedding_supply: ChannelValues | None,
    embedding_dimensions: int | None,
) -> IndexRunner:
    """每个索引任务重新解析 embedding 通道并新建 provider，任务结束即关闭。"""

    def runner(rebuild: bool) -> IndexReport:
        channel = resolve_embedding_channel(embedding_supply)
        embedding = build_embedding_provider(channel, dimensions=embedding_dimensions)
        try:
            return sync_index(vault, data_dir, embedding, rebuild=rebuild)
        finally:
            embedding.close()

    return runner


def _supply_graph_refresh_runner(
    vault: Path,
    data_dir: Path,
    llm_supply: ChannelValues | None,
    registry: SyncRegistry,
) -> Callable[[], GraphRefreshOutcome]:
    """构建图谱自动维护执行器；开关每轮现读，资格闸门通过后才解析 LLM 通道。"""

    def runner() -> GraphRefreshOutcome:
        return maybe_refresh_graph(
            vault=vault,
            data_dir=data_dir,
            extractor_factory=llm_extractor_factory(llm_supply),
            auto_refresh_enabled=registry.get_graph_auto_refresh(),
        )

    return runner


def create_app(
    *,
    vault: Path = DEFAULT_VAULT,
    data_dir: Path = DEFAULT_DATA_DIR,
    api_key_env: str = DEFAULT_API_KEY_ENV,
    llm_supply: ChannelValues | None = None,
    embedding_supply: ChannelValues | None = None,
    rerank_supply: ChannelValues | None = None,
    embedding_dimensions: int | None = None,
    ingest_handler: IngestHandler = ingest_path,
    index_runner: IndexRunner | None = None,
    graph_refresh_runner: Callable[[], GraphRefreshOutcome] | None = None,
    search_service_factory: SearchServiceFactory | None = None,
    graph_extractor_factory: GraphExtractorFactory | None = None,
    graph_builder: GraphBuilder = build_graph,
    summarizer_factory: SummarizerFactory | None = None,
    wiki_generator: WikiGenerator = generate_wiki,
    answer_provider_factory: AnswerProviderFactory | None = None,
    ui_dir: Path | None = None,
) -> FastAPI:
    """创建 localhost API 应用。

    CLI 通道参数与配置按分层解析，设置写入后免重启生效；显式注入的工厂参数优先于
    供给参数。
    """
    search_cache: _SearchSupplyCache | None = None
    if search_service_factory is not None:
        resolved_search_factory = search_service_factory
    else:
        search_cache = _SearchSupplyCache(embedding_supply, rerank_supply, embedding_dimensions)
        resolved_search_factory = search_cache.get
    search_service_lease_factory: Callable[[Path], AbstractContextManager[SearchService]] = (
        search_cache.lease
        if search_cache is not None
        else lambda target: nullcontext(resolved_search_factory(target))
    )
    llm_providers = _llm_provider_factory(llm_supply)
    # 设置视图需计入 serve 的 CLI 配置层，否则可用通道会显示为未配置。
    cli_supply_layer = ModelSupplyConfig(
        llm=llm_supply or ChannelValues(),
        embedding=embedding_supply or ChannelValues(),
        rerank=rerank_supply or ChannelValues(),
    )
    resolved_answer_provider_factory = answer_provider_factory or llm_providers
    resolved_graph_extractor_factory = graph_extractor_factory or (
        lambda: LlmGraphExtractor(provider=llm_providers())
    )
    resolved_summarizer_factory = summarizer_factory or (
        lambda: CommunitySummarizer(provider=llm_providers())
    )

    # 来源目录同步：注册表随应用持有，轮询调度线程由 lifespan 启停。
    sync_registry = SyncRegistry(library_db_path(data_dir))
    sync_service = SyncService(
        sync_registry,
        vault=vault,
        data_dir=data_dir,
        ingest_handler=ingest_handler,
        whitelist=suffix_whitelist(),
    )

    def _scan_job_body(full: bool, plans: list[SourcePlan] | None, observer: ScanObserver) -> None:
        # plans 非 None 表示调度器已在槽外完成检测；None 时在任务体内扫描。
        if plans is None:
            sync_service.run_scan_cycle(full=full, observer=observer)
        else:
            sync_service.execute_cycle(plans, observer)

    library_jobs = LibraryJobManager(
        vault=vault,
        data_dir=data_dir,
        registry=sync_registry,
        ingest_handler=ingest_handler,
        index_runner=index_runner
        or _supply_index_runner(vault, data_dir, embedding_supply, embedding_dimensions),
        api_key_env=api_key_env,
        scan_runner=_scan_job_body,
        purge_runner=sync_service.run_purge,
        purge_only_user_removals=sync_service.purge_only_user_removals,
        remove_runner=sync_service.run_removal,
        graph_refresh_runner=graph_refresh_runner
        or _supply_graph_refresh_runner(vault, data_dir, llm_supply, sync_registry),
    )
    sync_scheduler = SyncScheduler(
        sync_registry,
        library_jobs,
        plan_provider=sync_service.plan_cycle,
        reconcile_probe=sync_service.pending_reconcile,
    )

    @asynccontextmanager
    async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
        sync_scheduler.start()
        yield
        sync_scheduler.stop()

    application = FastAPI(
        title="siku API",
        version=__version__,
        description="siku 本地优先知识库的 localhost HTTP API。",
        lifespan=_lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(ALLOWED_CORS_ORIGINS),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["*"],
    )

    # 附件哈希缓存随应用生命周期存在。
    digest_cache = AttachmentDigestCache()
    # state 仅用于内省与测试：所有端点经注册期闭包引用同一批实例，请求期不读 state。
    _expose_state(
        application,
        vault=vault,
        data_dir=data_dir,
        api_key_env=api_key_env,
        search_cache=search_cache,
        ingest_handler=ingest_handler,
        digest_cache=digest_cache,
        library_jobs=library_jobs,
        sync_registry=sync_registry,
        sync_service=sync_service,
        search_service_factory=resolved_search_factory,
        graph_extractor_factory=resolved_graph_extractor_factory,
        graph_builder=graph_builder,
        summarizer_factory=resolved_summarizer_factory,
        wiki_generator=wiki_generator,
        answer_provider_factory=resolved_answer_provider_factory,
    )

    _register_error_handlers(application)

    @application.get("/api/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(status="ok", version=__version__)

    # 资料库、图谱与 wiki 路由按资源拆到独立模块注册；注册顺序沿用拆分前的路径顺序，
    # 以免契约快照与文档顺序漂移（/api/ingest 在资料库路由之前）。
    _register_ingest_route(
        application,
        vault=vault,
        data_dir=data_dir,
        ingest_handler=ingest_handler,
        api_key_env=api_key_env,
        sync_registry=sync_registry,
    )
    register_library_routes(
        application,
        vault=vault,
        data_dir=data_dir,
        sync_registry=sync_registry,
        library_jobs=library_jobs,
        digest_cache=digest_cache,
        api_key_env=api_key_env,
    )

    _register_core_routes(
        application,
        vault=vault,
        data_dir=data_dir,
        search_service_lease_factory=search_service_lease_factory,
        answer_provider_factory=resolved_answer_provider_factory,
        api_key_env=api_key_env,
    )
    register_graph_wiki_routes(
        application,
        vault=vault,
        data_dir=data_dir,
        graph_extractor_factory=resolved_graph_extractor_factory,
        graph_builder=graph_builder,
        wiki_generator=wiki_generator,
        summarizer_factory=resolved_summarizer_factory,
        api_key_env=api_key_env,
        sync_registry=sync_registry,
    )

    _register_settings_routes(
        application,
        cli_supply_layer=cli_supply_layer,
        llm_supply=llm_supply,
        data_dir=data_dir,
        search_supply_cache=search_cache,
        api_key_env=api_key_env,
    )
    if ui_dir is not None:
        application.mount("/", StaticFiles(directory=ui_dir, html=True), name="ui")

    _install_openapi(application)
    return application


def _expose_state(
    application: FastAPI,
    *,
    vault: Path,
    data_dir: Path,
    api_key_env: str,
    search_cache: _SearchSupplyCache | None,
    ingest_handler: IngestHandler,
    digest_cache: AttachmentDigestCache,
    library_jobs: LibraryJobManager,
    sync_registry: SyncRegistry,
    sync_service: SyncService,
    search_service_factory: SearchServiceFactory,
    graph_extractor_factory: GraphExtractorFactory,
    graph_builder: GraphBuilder,
    summarizer_factory: SummarizerFactory,
    wiki_generator: WikiGenerator,
    answer_provider_factory: AnswerProviderFactory,
) -> None:
    """应用级实例挂载到 state（内省与测试入口；请求期一律走注册期闭包）。"""
    application.state.vault = vault
    application.state.data_dir = data_dir
    application.state.api_key_env = api_key_env
    application.state.search_supply_cache = search_cache
    application.state.ingest_handler = ingest_handler
    application.state.digest_cache = digest_cache
    application.state.library_jobs = library_jobs
    application.state.sync_registry = sync_registry
    application.state.sync_service = sync_service
    application.state.search_service_factory = search_service_factory
    application.state.graph_extractor_factory = graph_extractor_factory
    application.state.graph_builder = graph_builder
    application.state.summarizer_factory = summarizer_factory
    application.state.wiki_generator = wiki_generator
    application.state.answer_provider_factory = answer_provider_factory


def _register_error_handlers(application: FastAPI) -> None:
    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = str(uuid4())
        # 每个校验失败都分配 request_id：进日志，也随错误体返回便于对账。
        logger.info(
            "API validation rejected request: request_id=%s path=%s error_count=%d",
            request_id,
            request.url.path,
            len(exc.errors()),
        )
        # 与 error_response 同一错误体，附加 request_id 便于日志对账（向后兼容）。
        payload = ErrorResponse(code="invalid_request", message="请求参数无效，请检查后重试。")
        return JSONResponse(
            status_code=422,
            content={**payload.model_dump(), "request_id": request_id},
        )

    @application.exception_handler(StarletteHTTPException)
    async def handle_http_error(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if exc.status_code == 404:
            return error_response(404, "not_found", "请求路径不存在。")
        if exc.status_code == 405:
            return error_response(405, "method_not_allowed", "请求方法不被支持。")
        return error_response(exc.status_code, "http_error", "HTTP 请求失败。")

    @application.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        # 框架回调不是 except 块，显式传异常对象才能保留堆栈
        logger.error("unhandled API error: error_class=%s", type(exc).__name__, exc_info=exc)
        return error_response(500, "internal_error", "服务内部错误，请重试；技术详情见日志。")


def _search_result_response(result: SearchResult) -> SearchResultResponse:
    """检索命中 → API 响应；字段表复用内核 to_payload 单点（JSON 键序即对外契约）。"""
    return SearchResultResponse.model_validate(result.to_payload())


def _register_core_routes(
    application: FastAPI,
    *,
    vault: Path,
    data_dir: Path,
    search_service_lease_factory: Callable[[Path], AbstractContextManager[SearchService]],
    answer_provider_factory: AnswerProviderFactory,
    api_key_env: str,
) -> None:
    _register_notes_routes(application, vault=vault, api_key_env=api_key_env)
    _register_retrieval_routes(
        application,
        data_dir=data_dir,
        search_service_lease_factory=search_service_lease_factory,
        answer_provider_factory=answer_provider_factory,
        api_key_env=api_key_env,
    )


def _register_notes_routes(application: FastAPI, *, vault: Path, api_key_env: str) -> None:
    @application.get("/api/notes", response_model=NotesPageResponse)
    def notes_list_view(
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> NotesPageResponse | JSONResponse:
        """分页读取笔记投影，按 note_path 字典序排序。"""
        try:
            notes, total = list_notes(vault, page, page_size)
        except Exception as exc:
            return log_and_map(
                logger,
                "API notes listing",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_read_error(e, api_key_env=api_key_env),
            )
        return NotesPageResponse(
            notes=notes,
            total=total,
            page=page,
            page_size=page_size,
        )

    @application.get("/api/notes/{source_id}", response_model=NoteDetailResponse)
    def note_detail_view(source_id: str) -> NoteDetailResponse | JSONResponse:
        """读取单篇投影的 Markdown 全文（不含 frontmatter）与区块锚点。"""
        try:
            return read_note_detail(vault, source_id)
        except Exception as exc:
            return log_and_map(
                logger,
                "API note detail",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_read_error(e, api_key_env=api_key_env),
            )


def _register_ingest_route(
    application: FastAPI,
    *,
    vault: Path,
    data_dir: Path,
    ingest_handler: IngestHandler,
    api_key_env: str,
    sync_registry: SyncRegistry,
) -> None:
    @application.post("/api/ingest", response_model=IngestResponse)
    def ingest(request: IngestRequest) -> IngestResponse | JSONResponse:
        target_vault = request.vault or vault
        try:
            # 摄取与资料库任务共享跨进程写锁与中断移除恢复（统一守卫）；
            # 实际共享应用数据目录时也执行清理态检查。
            with library_write_guard_for(
                target_vault=target_vault,
                data_dir=data_dir,
                managed_data_dir=data_dir,
                registry=sync_registry,
                timeout=HTTP_WRITE_LOCK_TIMEOUT_SECS,
            ):
                report = ingest_handler(request.source, target_vault)
        except LibraryWriteBusyError:
            return error_response(*LIBRARY_BUSY_RESPONSE)
        except Exception as exc:
            return log_and_map(logger, "API ingest", exc, api_key_env=api_key_env)
        return IngestResponse(
            created=report.created,
            updated=report.updated,
            skipped=report.skipped,
            ignored=report.ignored,
        )


def _register_retrieval_routes(
    application: FastAPI,
    *,
    data_dir: Path,
    search_service_lease_factory: Callable[[Path], AbstractContextManager[SearchService]],
    answer_provider_factory: AnswerProviderFactory,
    api_key_env: str,
) -> None:
    @application.post("/api/search", response_model=SearchResponse)
    def search(request: SearchRequest) -> SearchResponse | JSONResponse:
        options = SearchOptions(top_k=request.top_k, candidate_k=request.candidate_k)
        try:
            if not request.query.strip():
                raise InvalidQueryError("Query must not be empty")
            with search_service_lease_factory(data_dir) as service:
                results = service.search(request.query, options)
        except Exception as exc:
            return log_and_map(logger, "API search", exc, api_key_env=api_key_env)
        return SearchResponse(
            query=request.query,
            top_k=request.top_k,
            candidate_k=request.candidate_k,
            results=[_search_result_response(result) for result in results],
        )

    @application.post("/api/ask", response_model=AskResponse)
    def ask(request: AskRequest) -> AskResponse | JSONResponse:
        request_id = str(uuid4())
        logger.info("API ask started: request_id=%s", request_id)
        try:
            with search_service_lease_factory(data_dir) as service:
                result = run_ask_entry(
                    answer_provider_factory=answer_provider_factory,
                    search_service_factory=lambda: service,
                    close_search_service=False,
                    question=request.question,
                    top_k=request.top_k,
                    candidate_k=request.candidate_k,
                    request_id=request_id,
                    log_scope="API ask",
                    log=logger,
                )
        except Exception as exc:
            return log_and_map(
                logger,
                f"API ask request_id={request_id}",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_ask_error(e, api_key_env=api_key_env),
            )
        return AskResponse(
            request_id=request_id,
            question=request.question.strip(),
            answer=result.answer,
            insufficient_evidence=result.insufficient_evidence,
            citations=[AskCitationResponse(**asdict(citation)) for citation in result.citations],
            retrieval=AskRetrievalResponse(**asdict(result.retrieval)),
            model=result.model,
        )


def _register_settings_routes(
    application: FastAPI,
    *,
    cli_supply_layer: ModelSupplyConfig,
    llm_supply: ChannelValues | None,
    data_dir: Path,
    search_supply_cache: _SearchSupplyCache | None,
    api_key_env: str,
) -> None:
    _register_settings_read(
        application,
        cli_supply_layer=cli_supply_layer,
        llm_supply=llm_supply,
        api_key_env=api_key_env,
    )
    _register_settings_write(
        application,
        cli_supply_layer=cli_supply_layer,
        llm_supply=llm_supply,
        data_dir=data_dir,
        search_supply_cache=search_supply_cache,
        api_key_env=api_key_env,
    )
    _register_settings_test(application, api_key_env=api_key_env)


def _register_settings_read(
    application: FastAPI,
    *,
    cli_supply_layer: ModelSupplyConfig,
    llm_supply: ChannelValues | None,
    api_key_env: str,
) -> None:
    @application.get("/api/settings", response_model=SettingsResponse)
    def read_settings() -> SettingsResponse | JSONResponse:
        """返回三通道掩码视图；凭证不回显，环境变量覆盖字段会标注。

        配置文件确证无效时允许保存覆盖；权限或 IO 错误则不允许。
        """
        try:
            config = load_config()
            view = masked_view(
                config,
                default_config_path(),
                # 与请求期使用同一份文件配置计算回退视图，避免再次读取后状态不一致。
                llm_fallback=llm_env_fallback_channel(llm_supply, config=config),
                cli=cli_supply_layer,
            )
        except Exception as exc:
            # ModelNotAvailableError 与其余异常出口逐字相同，合并为一个分支。
            return log_and_map(logger, "API settings read", exc, api_key_env=api_key_env)
        return view


def _register_settings_write(
    application: FastAPI,
    *,
    cli_supply_layer: ModelSupplyConfig,
    llm_supply: ChannelValues | None,
    data_dir: Path,
    search_supply_cache: _SearchSupplyCache | None,
    api_key_env: str,
) -> None:
    @application.put("/api/settings", response_model=SettingsWriteResponse)
    def write_settings(update: SettingsUpdateRequest) -> SettingsWriteResponse | JSONResponse:
        """合并并原子写入 config.toml（0600），失效检索缓存后返回新视图。

        保存后免重启生效；请求体（含 key）不进日志。

        仅当配置文件确证无效时，才以空文件层合并并覆盖；权限或 IO 错误不覆盖。
        """
        recovered = False
        try:
            try:
                current = load_config()
            except ModelConfigFileError:
                logger.warning(
                    "settings write overwriting invalid config file: path=%s"
                    " error_class=ModelConfigFileError",
                    default_config_path(),
                )
                current = ModelSupplyConfig()
                recovered = True
            merged = apply_update(current, update)
            save_config(merged)
        except SettingsValidationError as exc:
            return error_response(422, "invalid_settings", str(exc))
        except Exception as exc:
            # 文件层错误、协议越界与文件不可读分别映射为各自的领域错误。
            return log_and_map(logger, "API settings write", exc, api_key_env=api_key_env)
        if search_supply_cache is not None:
            search_supply_cache.invalidate()
        warnings = embedding_rebuild_warnings(merged, data_dir)
        try:
            payload = masked_view(
                merged,
                default_config_path(),
                # 使用刚写入的配置计算视图，避免回读文件造成状态不一致。
                llm_fallback=llm_env_fallback_channel(llm_supply, config=merged),
                cli=cli_supply_layer,
            )
        except ModelNotAvailableError as exc:
            # 保存已成功；视图失败时仍返回成功事实、重建告警和设置读取面的错误映射。
            mapping = map_domain_error(exc, api_key_env=api_key_env, surface="http")
            logger.debug(
                "API settings write succeeded, view degraded: error_class=%s", type(exc).__name__
            )
            status_code, code, text = mapping.status_code, mapping.code, mapping.message
            facts = ["本次提交的配置已写入本机配置文件（免重启生效）"]
            if recovered:
                facts.append("原先无效的配置文件已被本次保存覆盖")
            facts.append(text)
            if warnings:
                facts.extend(warnings)
            return error_response(status_code, code, "；".join(facts))
        return SettingsWriteResponse(
            **payload.model_dump(),
            warnings=warnings,
            invalid_config_file_overwritten=recovered,
        )


def _register_settings_test(application: FastAPI, *, api_key_env: str) -> None:
    @application.post("/api/settings/test", response_model=SettingsTestResponse)
    def test_settings(request: SettingsTestRequest) -> SettingsTestResponse | JSONResponse:
        """对单通道发起最小连通性探测：不持久化，不回显上游错误体。"""
        started = time.perf_counter()
        # 解析失败时 protocol 保持 None，异常映射按无协议处理。
        protocol: str | None = None
        try:
            target = resolve_probe_target(request)
            probe_channel(
                channel=target.channel,
                base_url=target.base_url,
                model=target.model,
                api_key=target.api_key,
                api_key_env=target.api_key_env,
                protocol=target.protocol,
            )
        except SettingsValidationError as exc:
            return error_response(422, "invalid_settings", str(exc))
        except Exception as exc:
            return log_and_map(
                logger,
                "API settings test",
                exc,
                api_key_env=api_key_env,
                mapper=lambda e: map_probe_error(e, request.channel, protocol),
            )
        latency_ms = int((time.perf_counter() - started) * 1000)
        return SettingsTestResponse(ok=True, channel=request.channel, latency_ms=latency_ms)


def _install_openapi(application: FastAPI) -> None:
    original_openapi = application.openapi

    def openapi_with_generator() -> dict[str, Any]:
        schema = original_openapi()
        return {"x-siku-generated-by": SNAPSHOT_GENERATOR, **schema}

    application.openapi = openapi_with_generator  # type: ignore[method-assign]
