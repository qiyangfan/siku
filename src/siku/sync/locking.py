"""同库写入的跨进程互斥。

资料库导入、摄取、扫描、清理、索引/图谱/Wiki 构建、移除与来源启停共享一把
``vault/.siku/library.lock`` 文件锁，覆盖 HTTP 与 CLI 进程。锁路径固定且不进语料
清单；进程内单任务槽仍负责状态与反馈。
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock, Timeout

from siku.sync.registry import SyncRegistry, library_db_path
from siku.sync.removal import ensure_library_writable

LOCK_DIR_NAME = ".siku"
LOCK_FILE_NAME = "library.lock"


class LibraryWriteBusyError(RuntimeError):
    """同库写入互斥冲突：另一进程（或本进程另一入口）持有写锁。"""


def library_lock_path(vault: Path) -> Path:
    return vault / LOCK_DIR_NAME / LOCK_FILE_NAME


def _open_lock(vault: Path) -> FileLock:
    lock_path = library_lock_path(vault)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    return FileLock(str(lock_path))


@contextmanager
def library_write_lock(vault: Path, *, timeout: float = 0.0) -> Iterator[None]:
    """取得同库写入权；冲突时抛 ``LibraryWriteBusyError``。

    ``timeout=0`` 即非阻塞探测（自动扫描顺延路径）；手动入口传短超时
    （如 1–2 秒）以平滑同进程的正常交接，仍冲突则如实报忙。
    """
    lock = _open_lock(vault)
    try:
        lock.acquire(timeout=timeout, poll_interval=0.05)
    except Timeout as exc:
        raise LibraryWriteBusyError(
            "another siku process is writing to this library; retry after it finishes"
        ) from exc
    try:
        yield
    finally:
        lock.release()


# 各消费面写命令的锁等待上限：正常交接够用，真冲突时快速报忙。
# CLI、MCP、HTTP 三面同值；忙文案与忙码分面定义，但语义同源。
WRITE_LOCK_TIMEOUT_SECS = 2.0


@contextmanager
def library_write_guard(vault: Path, data_dir: Path | None) -> Iterator[None]:
    """写命令的统一前置：跨进程写锁与中断移除的恢复；忙时抛 LibraryWriteBusyError。

    CLI 面经 :func:`siku.cli.core.cli_write_guard` 把忙转成退出；MCP 面捕获后转
    McpToolError。
    """
    with library_write_lock(vault, timeout=WRITE_LOCK_TIMEOUT_SECS):
        if data_dir is not None:
            ensure_library_writable(data_dir, SyncRegistry(library_db_path(data_dir)))
        yield
