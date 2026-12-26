"""CLI 命令共用的异常到失败出口映射：同一 except 结构只写一次。"""

from __future__ import annotations

from siku.api.messages import graph_error_message, retrieval_error_message
from siku.cli.core import fail
from siku.graph.errors import GraphError
from siku.retrieve.errors import RetrievalError


def graph_stage_fail(prefix: str, exc: GraphError | RetrievalError, api_key_env: str) -> None:
    """图谱/wiki 阶段的统一失败出口：检索错误与图谱错误分别映射文案后退出。"""
    if isinstance(exc, RetrievalError):
        fail(f"{prefix}: {retrieval_error_message(exc)}", exc)
    fail(f"{prefix}: {graph_error_message(exc, api_key_env)}", exc)
