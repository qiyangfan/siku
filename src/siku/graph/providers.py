"""LLM provider 协议与 openai 兼容通道（httpx 直连，不引入 openai SDK）。

BYO key 默认读 `SIKU_LLM_API_KEY`，校验延迟到真正调用：全部命中缓存时无需 key，
需要调用而缺失时抛 `LlmNotConfiguredError`。HTTP 层异常统一翻译为领域错误（ADR-0005）。
"""

from __future__ import annotations

import json
import logging
import os
from typing import Protocol

import httpx

from siku.graph.errors import (
    LlmAuthError,
    LlmConnectionError,
    LlmEmptyResponseError,
    LlmInputTooLongError,
    LlmNotConfiguredError,
    LlmProviderError,
    LlmRateLimitError,
)

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL_ID = "deepseek-chat"
DEFAULT_API_KEY_ENV = "SIKU_LLM_API_KEY"
DEFAULT_TIMEOUT_SECONDS = 60.0

# LLM 线协议枚举（跨语言契约 token，ADR-0012）；放在此层避免与 model_supply 循环导入。
PROTOCOL_OPENAI_CHAT = "openai-chat"
PROTOCOL_ANTHROPIC = "anthropic"
PROTOCOL_OPENAI_RESPONSES = "openai-responses"
LLM_PROTOCOLS = (PROTOCOL_OPENAI_CHAT, PROTOCOL_ANTHROPIC, PROTOCOL_OPENAI_RESPONSES)

# anthropic 协议固定版本头与补全上限。
ANTHROPIC_VERSION_HEADER = "2023-06-01"
DEFAULT_MAX_TOKENS = 8192

# HTTP 400 响应中判定"超出上下文窗口"的关键词（各家兼容端点措辞不一，取并集）
_CONTEXT_OVERFLOW_HINTS = (
    "maximum context length",
    "context_length_exceeded",
    "context length",
    "input too long",
    "input is too long",
    "too many tokens",
    "prompt is too long",
)


class LlmProvider(Protocol):
    """LLM 补全通道协议：领域层只依赖此接口，测试注入可编程 fake。"""

    model_id: str

    def complete(self, system: str, user: str) -> str:
        """执行一次补全；失败必须抛领域错误。"""
        ...

    def close(self) -> None:
        """释放底层连接资源；进程退出或装配点 finally 调用。"""
        ...


class HttpxLlmProvider:
    """多协议 LLM 通道（httpx 直连）。

    协议差异收敛在 `_build_request` / `_extract_content`，三个协议都用 temperature=0
    且非流式。`api_key` 显式传入时直接使用，否则按 `api_key_env` 在调用时惰性读取；
    `transport` 仅供测试注入。
    """

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        model_id: str = DEFAULT_MODEL_ID,
        api_key_env: str = DEFAULT_API_KEY_ENV,
        api_key: str | None = None,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        transport: httpx.BaseTransport | None = None,
        protocol: str = PROTOCOL_OPENAI_CHAT,
    ) -> None:
        if protocol not in LLM_PROTOCOLS:
            raise LlmNotConfiguredError(
                f"Unknown LLM protocol: {protocol!r}; expected one of {', '.join(LLM_PROTOCOLS)}"
            )
        self._base_url = base_url.rstrip("/")
        self._api_key_env = api_key_env
        self._api_key = api_key
        self._protocol = protocol
        # Client 构造不发起连接，保持"调用时才需要 key/网络"的惰性语义
        self._client = httpx.Client(timeout=timeout_seconds, transport=transport)
        self.model_id: str = model_id

    def complete(self, system: str, user: str) -> str:
        api_key = self._resolve_api_key()
        path, payload, extra_headers = self._build_request(system, user, api_key)
        try:
            response = self._client.post(
                f"{self._base_url}{path}",
                headers=extra_headers,
                json=payload,
            )
        except (httpx.HTTPError, httpx.InvalidURL, RuntimeError) as exc:
            # HTTP 层异常与 InvalidURL、关闭后的连接池错误统一归一，禁止裸穿透。
            raise LlmConnectionError(f"LLM request failed: {exc}") from exc
        return self._interpret(response)

    def close(self) -> None:
        """释放底层连接池（常驻进程场景必需，CLI 一次性进程亦应显式关闭）。"""
        self._client.close()

    def _build_request(
        self, system: str, user: str, api_key: str
    ) -> tuple[str, dict[str, object], dict[str, str]]:
        """按协议构造 ``(路径, 请求体, 额外头)``；凭证头的差异也在此收敛。"""
        if self._protocol == PROTOCOL_ANTHROPIC:
            return (
                "/v1/messages",
                {
                    "model": self.model_id,
                    "system": system,
                    # 协议必填字段，超长输入由超长错误处理。
                    "max_tokens": DEFAULT_MAX_TOKENS,
                    "messages": [{"role": "user", "content": user}],
                    "temperature": 0,
                    "stream": False,
                },
                {
                    "x-api-key": api_key,
                    "anthropic-version": ANTHROPIC_VERSION_HEADER,
                },
            )
        if self._protocol == PROTOCOL_OPENAI_RESPONSES:
            return (
                "/responses",
                {
                    "model": self.model_id,
                    "instructions": system,
                    "input": user,
                    "max_output_tokens": DEFAULT_MAX_TOKENS,
                    "temperature": 0,
                    "stream": False,
                },
                {"Authorization": f"Bearer {api_key}"},
            )
        return (
            "/chat/completions",
            {
                "model": self.model_id,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                # 温度固定 0：同输入同输出，是"重建产物 diff 为空"闸门的前提之一
                "temperature": 0,
                "stream": False,
            },
            {"Authorization": f"Bearer {api_key}"},
        )

    def _resolve_api_key(self) -> str:
        raw = self._api_key if self._api_key is not None else os.environ.get(self._api_key_env, "")
        api_key = raw.strip()
        if not api_key:
            raise LlmNotConfiguredError(
                f"LLM API key is not configured; set the {self._api_key_env} "
                "environment variable with your own key (BYO key)"
            )
        return api_key

    def _interpret(self, response: httpx.Response) -> str:
        if response.status_code == 429:
            raise LlmRateLimitError("LLM service rate limited the request (HTTP 429)")
        body = response.text
        if response.status_code >= 400:
            # 401/403 单独分型；上游错误体可能含凭证片段，不回显。
            if response.status_code in (401, 403):
                logger.debug(
                    "llm endpoint rejected credentials: status=%d base_url_host=%s model=%s",
                    response.status_code,
                    httpx.URL(self._base_url).host,
                    self.model_id,
                )
                raise LlmAuthError(
                    f"LLM endpoint rejected the credentials (HTTP {response.status_code}). "
                    "Check that the api_key / api_key_env belongs to the same vendor "
                    "and account as the configured base_url."
                )
            lowered = body.lower()
            overflow = response.status_code == 400 and any(
                hint in lowered for hint in _CONTEXT_OVERFLOW_HINTS
            )
            if overflow:
                raise LlmInputTooLongError("LLM input exceeds the model context window")
            raise LlmProviderError(
                f"LLM service returned HTTP {response.status_code}: {body[:200]}"
            )
        try:
            data = response.json()
        except json.JSONDecodeError as exc:
            raise LlmProviderError(f"LLM service returned non-JSON body: {exc}") from exc
        content = self._extract_content(data)
        if not content.strip():
            raise LlmEmptyResponseError("LLM service returned an empty completion")
        return content

    def _extract_content(self, data: object) -> str:
        """按协议从成功响应体抽取补全文本；形状不符一律按空响应处理。"""
        if not isinstance(data, dict):
            return ""
        if self._protocol == PROTOCOL_ANTHROPIC:
            return _extract_anthropic_text(data)
        if self._protocol == PROTOCOL_OPENAI_RESPONSES:
            return _extract_responses_text(data)
        return _extract_chat_text(data)


def _extract_anthropic_text(data: dict[str, object]) -> str:
    """拼接 anthropic `content` 中全部 text 块。"""
    blocks = data.get("content")
    if not isinstance(blocks, list):
        return ""
    parts: list[str] = []
    for block in blocks:
        if not isinstance(block, dict) or block.get("type") != "text":
            continue
        text = block.get("text")
        if isinstance(text, str):
            parts.append(text)
    return "".join(parts)


def _extract_responses_text(data: dict[str, object]) -> str:
    """拼接 openai responses `output` 中全部 message 的 output_text 片段。"""
    outputs = data.get("output")
    if not isinstance(outputs, list):
        return ""
    parts: list[str] = []
    for item in outputs:
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        content = item.get("content")
        if not isinstance(content, list):
            continue
        for part in content:
            if not isinstance(part, dict) or part.get("type") != "output_text":
                continue
            text = part.get("text")
            if isinstance(text, str):
                parts.append(text)
    return "".join(parts)


def _extract_chat_text(data: dict[str, object]) -> str:
    """取 openai chat `choices[0].message.content`；仅接受字符串形态。"""
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    first = choices[0]
    if not isinstance(first, dict):
        return ""
    message = first.get("message")
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    return content if isinstance(content, str) else ""
