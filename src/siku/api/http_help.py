"""HTTP 面共用的响应与锁口径小工具。

路由按资源拆分到多个模块后仍需共享同一套错误体与忙等语义，放这里避免路由
模块互相 import 或反向依赖应用工厂造成循环导入。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from fastapi.responses import JSONResponse

from siku.api.messages import ErrorMapping, map_domain_error
from siku.api.models import ErrorResponse

# 同库写入的锁等待上限：HTTP 请求不能长等，比 CLI/MCP（2.0s）更短。
WRITE_LOCK_TIMEOUT_SECS = 1.0
# 跨进程写锁冲突（任务槽冲突见 routes_library 的 library_job_busy，二者语义不同）。
LIBRARY_BUSY_RESPONSE = (
    409,
    "library_write_busy",
    "另一个 siku 进程正在写入该资料库，请等待其完成后再试。",
)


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


def close_if_supported(resource: object) -> None:
    """资源带 close 方法时关闭它，否则静默跳过。"""
    close = getattr(resource, "close", None)
    if callable(close):
        close()


def paths_overlap(a: str, b: str) -> bool:
    """两个已解析路径相等或存在包含关系时返回 True。"""
    parts_a = Path(a).parts
    parts_b = Path(b).parts
    common = min(len(parts_a), len(parts_b))
    return parts_a[:common] == parts_b[:common]
