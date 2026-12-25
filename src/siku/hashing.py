"""共享的文件内容哈希；任何需要「文件 → SHA-256 十六进制」的模块统一引用。

独立的叶子模块：不 import 其他 siku 包，避免同步与摄取之间的循环导入。
"""

from __future__ import annotations

import hashlib
from pathlib import Path

_IO_CHUNK = 1024 * 1024


def sha256_of(path: Path) -> str:
    """流式计算文件内容的 SHA-256 十六进制摘要。"""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(_IO_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()
