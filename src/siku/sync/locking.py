"""同库写入的跨进程互斥。

资料库导入、摄取、扫描、清理、索引/图谱/Wiki 构建、移除与来源启停按顺序锁住
vault 和派生数据目录，覆盖 HTTP 与 CLI 进程。锁路径固定且不进语料清单；进程内
单任务槽仍负责状态与反馈。
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from time import monotonic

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


def acquire_write_locks(locks: list[FileLock], timeout: float) -> list[FileLock]:
    """按顺序取得多把锁，所有锁共用同一段等待时间。"""
    deadline = monotonic() + timeout if timeout >= 0 else None
    acquired: list[FileLock] = []
    try:
        for lock in locks:
            remaining = timeout if deadline is None else max(0.0, deadline - monotonic())
            lock.acquire(timeout=remaining, poll_interval=0.05)
            acquired.append(lock)
    except BaseException:
        for lock in reversed(acquired):
            lock.release()
        raise
    return acquired


@contextmanager
def library_write_lock(
    vault: Path, *, data_dir: Path | None = None, timeout: float = 0.0
) -> Iterator[None]:
    """取得同库写入权；冲突时抛 ``LibraryWriteBusyError``。

    ``timeout=0`` 即非阻塞探测（自动扫描顺延路径）；手动入口传短超时
    （如 1–2 秒）以平滑同进程的正常交接，仍冲突则如实报忙。
    """
    roots = {vault.resolve()}
    if data_dir is not None:
        roots.add(data_dir.resolve())
    locks = [_open_lock(root) for root in sorted(roots)]
    try:
        acquired = acquire_write_locks(locks, timeout)
    except Timeout as exc:
        raise LibraryWriteBusyError(
            "another siku process is writing to this library; retry after it finishes"
        ) from exc
    try:
        yield
    finally:
        for lock in reversed(acquired):
            lock.release()


# CLI/MCP 面写命令的锁等待上限：正常交接够用，真冲突时快速报忙。
# HTTP 面单独定义更短的 api.http_help.HTTP_WRITE_LOCK_TIMEOUT_SECS（1.0s，请求不能长等）。
WRITE_LOCK_TIMEOUT_SECS = 2.0


@contextmanager
def library_write_guard(
    vault: Path,
    data_dir: Path | None,
    *,
    retry_user_removal_source_id: str | None = None,
) -> Iterator[None]:
    """写命令的统一前置：跨进程写锁与中断移除的恢复；忙时抛 LibraryWriteBusyError。

    CLI 面经 :func:`siku.cli.core.cli_write_guard` 把忙转成退出；MCP 面捕获后转
    McpToolError。
    """
    with library_write_lock(vault, data_dir=data_dir, timeout=WRITE_LOCK_TIMEOUT_SECS):
        if data_dir is not None:
            registry = SyncRegistry(library_db_path(data_dir))
            ensure_library_writable(
                data_dir,
                registry,
                retry_user_removal_source_id=retry_user_removal_source_id,
            )
        yield


@contextmanager
def library_write_guard_for(
    *,
    target_vault: Path,
    data_dir: Path,
    managed_data_dir: Path,
    registry: SyncRegistry,
    timeout: float,
) -> Iterator[None]:
    """锁住实际 vault 和数据目录；写入应用管理目录时先恢复未完成的移除。"""
    with library_write_lock(target_vault, data_dir=data_dir, timeout=timeout):
        if data_dir.resolve() == managed_data_dir.resolve():
            ensure_library_writable(data_dir, registry)
        yield
