"""HTTP 面共用的响应、锁口径与装配类型别名。

路由按资源拆分到多个模块后仍需共享同一套错误体与忙等语义，放这里避免路由
模块互相 import 或反向依赖应用工厂造成循环导入。工厂类型别名也在此单点声明
（应用工厂、路由模块与任务管理器共用同一份形状）。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from fastapi.responses import JSONResponse

from siku.api.messages import ErrorMapping, map_domain_error
from siku.api.models import ErrorResponse
from siku.graph.models import GraphExtractor
from siku.graph.refresh import GraphRefreshOutcome
from siku.graph.service import GraphBuildResult
from siku.ingest import IngestReport
from siku.qa.providers import AnswerProvider
from siku.retrieve.models import IndexReport
from siku.retrieve.service import SearchService
from siku.sync.scanner import SourcePlan
from siku.sync.service import ScanObserver
from siku.wiki.service import WikiResult
from siku.wiki.summarizer import Summarizer

# 同库写入的锁等待上限：HTTP 请求不能长等，比 CLI/MCP 的
# ``sync.locking.WRITE_LOCK_TIMEOUT_SECS``（2.0s）更短；与任务槽取锁同值。
HTTP_WRITE_LOCK_TIMEOUT_SECS = 1.0
# 跨进程写锁冲突（任务槽冲突见 routes_library 的 library_job_busy，二者语义不同）。
LIBRARY_BUSY_RESPONSE = (
    409,
    "library_write_busy",
    "另一个 siku 进程正在写入该资料库，请等待其完成后再试。",
)
# 进程内任务槽冲突（与跨进程写锁冲突分码：一个是本进程有任务在跑，一个是别的进程持锁）。
JOB_BUSY_RESPONSE = (
    409,
    "library_job_busy",
    "已有一个摄取或重建任务正在执行，请等待其完成后再试。",
)

# ---- 装配工厂类型别名（应用工厂/路由模块/任务管理器共用，禁止各文件重声明） ----

IngestHandler = Callable[[Path, Path], IngestReport]
SearchServiceFactory = Callable[[Path], SearchService]
GraphExtractorFactory = Callable[[], GraphExtractor]
GraphBuilder = Callable[..., GraphBuildResult]
SummarizerFactory = Callable[[], Summarizer]
WikiGenerator = Callable[[Path, Summarizer], WikiResult]
AnswerProviderFactory = Callable[[], AnswerProvider]
IndexRunner = Callable[[bool], IndexReport]
# 图谱自动维护执行体：返回执行或跳过结果及通知。
GraphRefreshRunner = Callable[[], GraphRefreshOutcome]
# 扫描执行体签名：(full, 槽外计划或 None, 观察者)。None 时由任务体自行生成计划。
ScanRunner = Callable[[bool, list[SourcePlan] | None, ScanObserver], None]
PurgeRunner = Callable[[ScanObserver], int]
# 清理是否只涉及 user_removed 标记（无模型消减发布已完成，可跳过 embedding 索引同步）
PurgeOnlyUserRemovalsProbe = Callable[[], bool]
# 单来源确认移除执行体：返回是否完整收尾（False = 取消或可重试失败）
RemoveRunner = Callable[[str, ScanObserver], bool]
# 调度线程的槽外检测提供者
PlanProvider = Callable[[bool], list[SourcePlan]]

__all__ = [
    "HTTP_WRITE_LOCK_TIMEOUT_SECS",
    "JOB_BUSY_RESPONSE",
    "LIBRARY_BUSY_RESPONSE",
    "AnswerProviderFactory",
    "GraphBuilder",
    "GraphExtractorFactory",
    "GraphRefreshRunner",
    "IndexRunner",
    "IngestHandler",
    "PlanProvider",
    "PurgeOnlyUserRemovalsProbe",
    "PurgeRunner",
    "RemoveRunner",
    "ScanRunner",
    "SearchServiceFactory",
    "SummarizerFactory",
    "WikiGenerator",
    "error_response",
    "log_and_map",
    "paths_overlap",
]


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    """按统一错误体构造 JSON 响应。"""
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(code=code, message=message).model_dump(),
    )


def log_and_map(
    log: logging.Logger,
    event: str,
    exc: Exception,
    *,
    api_key_env: str,
    mapper: Callable[[Exception], ErrorMapping] | None = None,
) -> JSONResponse:
    """路由 except 块的统一出口：debug 日志 + 领域映射 + 错误响应。

    mapper 缺省用通用 map_domain_error；ask 面传 map_ask_error，读面传 map_read_error。
    日志用调用方模块的 logger（log 参数），事件名带调用面语境。
    """
    log.debug("%s failed: error_class=%s detail=%s", event, type(exc).__name__, exc)
    log.debug("%s stack trace:", event, exc_info=exc)
    mapping = (
        mapper
        if mapper is not None
        else (lambda e: map_domain_error(e, api_key_env=api_key_env, surface="http"))
    )(exc)
    return error_response(mapping.status_code, mapping.code, mapping.message)


def paths_overlap(a: str, b: str) -> bool:
    """两个已解析路径相等或存在包含关系时返回 True。"""
    parts_a = Path(a).parts
    parts_b = Path(b).parts
    common = min(len(parts_a), len(parts_b))
    return parts_a[:common] == parts_b[:common]
