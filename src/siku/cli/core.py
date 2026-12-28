"""CLI 命令共用的装配助手：模型通道组件、写锁守卫、错误文案与统一失败出口。"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import NoReturn

import typer

from siku.api.messages import (
    map_domain_error,
)
from siku.cli.app import RerankerMode
from siku.graph.providers import (
    DEFAULT_API_KEY_ENV,
)
from siku.model_supply import (
    ChannelValues,
    ProtocolConfigError,
    ResolvedChannel,
    build_embedding_provider,
    build_reranker_optional,
    resolve_embedding_channel,
    resolve_llm_channel,
    resolve_rerank_channel,
)
from siku.retrieve.errors import (
    ModelConfigFileError,
    ModelConfigFileUnreadableError,
    ModelNotAvailableError,
)
from siku.retrieve.providers import EmbeddingProvider, RerankerProvider, base_url_host
from siku.sync.locking import LibraryWriteBusyError, library_write_guard

logger = logging.getLogger(__name__)


def embedding_component(
    cli_values: ChannelValues, dimensions: int | None
) -> tuple[ResolvedChannel, EmbeddingProvider]:
    """解析并装配 embedding 通道；未配置时抛带指引的 ModelNotAvailableError。"""
    channel = resolve_embedding_channel(cli_values)
    return channel, build_embedding_provider(channel, dimensions=dimensions)


def reranker_component(
    reranker_mode: RerankerMode | None, cli_values: ChannelValues
) -> tuple[ResolvedChannel | None, RerankerProvider | None]:
    """解析并装配 rerank 通道；模式语义是 :func:`model_supply.build_reranker_optional`
    单点策略的 CLI 映射（mode=api 即 strict，缺省/none 即兜底），不在本层另写口径。"""
    if reranker_mode is RerankerMode.NONE:
        return None, None
    return build_reranker_optional(cli_values, strict=reranker_mode is RerankerMode.API)


def rerank_mode_text(reranker: RerankerProvider | None) -> str:
    """检索/评测输出中的重排模式明示文案（rerank=none 不静默）。"""
    if reranker is None:
        return "none（RRF-only）"
    return str(reranker.model_id)


def _config_file_gap_text() -> str:
    """配置文件对模型供给无效时的播报文案；不能误报为通道未配置。"""
    return "配置文件无效（非未配置，可在设置页重新保存覆盖）"


def announce_supply_channels(
    embedding_supply: ChannelValues,
    rerank_supply: ChannelValues,
    llm: ResolvedChannel | None,
) -> None:
    """启动时在 stderr 明示三通道解析结果；embedding 未配置只告警，不阻止启动。"""
    try:
        embedding_channel = resolve_embedding_channel(embedding_supply)
        embedding_text = f"{embedding_channel.model}@{base_url_host(embedding_channel.base_url)}"
    except ModelConfigFileError:
        embedding_text = _config_file_gap_text()
    except ModelNotAvailableError:
        embedding_text = "未配置（检索/问答将返回配置指引错误）"
    try:
        rerank_channel = resolve_rerank_channel(rerank_supply)
        rerank_text = f"{rerank_channel.model}@{base_url_host(rerank_channel.base_url)}"
    except ModelConfigFileError:
        rerank_text = _config_file_gap_text()
    except ModelNotAvailableError:
        rerank_text = "none（RRF-only）"
    if llm is not None:
        llm_text = f"{llm.model}@{base_url_host(llm.base_url)}"
    else:
        llm_text = "invalid（协议取值越界，本服务内不可用）"
    typer.echo(
        f"模型供给: embedding={embedding_text} rerank={rerank_text} llm={llm_text}",
        err=True,
    )
    logger.info(
        "model supply channels: llm=%s embedding=%s rerank=%s",
        llm_text,
        embedding_text,
        rerank_text,
    )


@contextmanager
def cli_write_guard(
    vault: Path,
    data_dir: Path | None,
    *,
    retry_user_removal_source_id: str | None = None,
) -> Iterator[None]:
    """CLI 面守卫：忙时按 CLI 口径报错退出。

    锁本体与守卫实现在 :mod:`siku.sync.locking`；CLI 面只做忙态转译。
    """
    try:
        with library_write_guard(
            vault, data_dir, retry_user_removal_source_id=retry_user_removal_source_id
        ):
            yield
    except LibraryWriteBusyError as exc:
        fail("另一个 siku 进程正在写入该资料库，请等待其完成后再重试本命令。", exc)


def llm_config_error_message(exc: ModelNotAvailableError) -> str:
    """LLM 通道解析失败的 CLI 文案；配置类错误统一走映射层。"""
    if isinstance(exc, (ProtocolConfigError, ModelConfigFileError, ModelConfigFileUnreadableError)):
        # 配置类错误统一走映射层，不把内部英文异常暴露给用户。
        return map_domain_error(exc, api_key_env=DEFAULT_API_KEY_ENV).message
    return f"LLM 通道配置无效：{exc}"


def config_file_error_message(exc: ModelConfigFileError) -> str:
    """无效配置文件的 CLI 文案；使用原异常以保留字段级 `detail`。"""
    return map_domain_error(exc, api_key_env=DEFAULT_API_KEY_ENV).message


def resolve_llm_or_fail(
    base_url: str | None, model: str | None, api_key_env: str | None, protocol: str | None
) -> ResolvedChannel:
    """解析 LLM 通道；不可用即按 CLI 口径中文报错退出。

    graph/wiki 等强依赖 LLM 的命令共用：serve 的容错路径（协议非法仅禁用通道）
    不走本助手。
    """
    try:
        return resolve_llm_channel(
            ChannelValues(
                base_url=base_url, model=model, api_key_env=api_key_env, protocol=protocol
            )
        )
    except ModelNotAvailableError as exc:
        fail(llm_config_error_message(exc), exc)


def fail(message: str, exc: Exception) -> NoReturn:
    # 技术细节只进 DEBUG 日志，用户面只输出中文文案。
    logger.debug("command failed: error_class=%s", type(exc).__name__, exc_info=exc)
    typer.echo(message, err=True)
    raise typer.Exit(code=1) from exc
