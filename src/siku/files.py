"""共享的原子文件写入：同目录临时文件 + ``os.replace`` 原子替换。

纯「内存内容 → 文件」与「文件 → 文件复制」两个变体的单点实现；带流式哈希或目录
整体换装的写路径（摄取暂存、上传暂存、wiki 条目目录换装）模板不同构，不收编。
``fsync``/``mode`` 由调用方按崩溃安全与权限语义显式声明（如配置文件的 0600）。
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path


def atomic_write_bytes(
    path: Path, data: bytes, *, mode: int | None = None, fsync: bool = False
) -> None:
    """字节内容原子写入；写失败不留临时残片。

    ``mode`` 在替换前施加于临时文件（避免继承被放宽的旧权限）；``fsync`` 供需要
    崩溃一致性的调用方（配置文件）开启。
    """
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            if fsync:
                handle.flush()
                os.fsync(handle.fileno())
        if mode is not None:
            os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def atomic_write_text(
    path: Path, text: str, *, encoding: str = "utf-8", mode: int | None = None
) -> None:
    """文本内容原子写入（``atomic_write_bytes`` 的编码便捷形态）。"""
    atomic_write_bytes(path, text.encode(encoding), mode=mode)


def atomic_copy_file(source: Path, target: Path) -> None:
    """文件复制语义（保留元数据，``copy2``）经临时文件原子落到目标路径。"""
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=f"{target.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    os.close(fd)
    try:
        shutil.copy2(source, tmp_path)
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
