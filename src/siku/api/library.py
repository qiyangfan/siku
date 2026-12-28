"""桌面资料库：上传暂存与进程内摄取/重建任务管理。

只读清单推导见 `siku.api.library_view`。任务状态保存在进程内存，任务串行执行；
重启后任务状态丢失，重新执行依靠幂等语义。
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from filelock import FileLock, Timeout

from siku.api.http_help import (
    HTTP_WRITE_LOCK_TIMEOUT_SECS,
    GraphRefreshRunner,
    IndexRunner,
    IngestHandler,
    PlanProvider,
    PurgeOnlyUserRemovalsProbe,
    PurgeRunner,
    RemoveRunner,
    ScanRunner,
)
from siku.api.messages import ingest_error_message, map_domain_error
from siku.api.models import (
    ItemStatus,
    JobKind,
    JobPhase,
    JobState,
    LibraryJobItemResponse,
    LibraryJobResponse,
)
from siku.ingest import IngestError, IngestReport
from siku.sync.locking import acquire_write_locks, library_lock_path
from siku.sync.registry import SyncRegistry
from siku.sync.removal import ensure_library_writable
from siku.sync.scanner import SourcePlan
from siku.sync.service import (
    STAGING_ROOT as STAGING_ROOT_SYNC,
)
from siku.sync.service import (
    ScanOpResult,
)
from siku.sync.service import (
    discard_staged as _discard_staged,
)
from siku.vault_layout import SOURCE_ID_SHORT_LEN

logger = logging.getLogger(__name__)

# 上传暂存根目录；按内容哈希分目录，使同内容同名文件得到同一路径并可幂等跳过。
# 残留文件位于系统临时目录，可安全忽略。与同步扫描的 STAGING_ROOT 共用同一目录。
STAGING_ROOT = STAGING_ROOT_SYNC


def discard_staged(path: Path) -> None:
    """上传暂存的用毕即删；委托同步层的逐级清空实现（同目录约定）。"""
    _discard_staged(path)


_STAGE_IO_CHUNK = 1024 * 1024


def stage_upload(filename: str, stream: BinaryIO) -> Path:
    """把上传流写入按内容哈希命名的暂存路径。

    文件名只取末段以防路径穿越；同内容同名重导入会得到同一路径，由管线幂等跳过。
    """
    safe_name = Path(filename).name
    if not safe_name or safe_name in {".", ".."}:
        raise ValueError(f"Invalid upload filename: {filename!r}")
    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    scratch = STAGING_ROOT / f".upload-{uuid4().hex}.tmp"
    digest = hashlib.sha256()
    try:
        with scratch.open("wb") as sink:
            while chunk := stream.read(_STAGE_IO_CHUNK):
                digest.update(chunk)
                sink.write(chunk)
        target = STAGING_ROOT / digest.hexdigest()[:SOURCE_ID_SHORT_LEN] / safe_name
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(scratch, target)
    finally:
        scratch.unlink(missing_ok=True)
    return target


class LibraryJobBusyError(RuntimeError):
    """已有任务在跑时再次触发（HTTP 409 library_job_busy）。"""


class LibraryJobNotRunningError(RuntimeError):
    """取消一个非运行中任务（HTTP 409 library_job_not_running）。"""


@dataclass
class _JobItem:
    name: str
    path: str
    status: ItemStatus
    detail: str | None = None


@dataclass
class _JobProgress:
    total: int = 0
    done: int = 0
    failed: int = 0
    current: str | None = None


@dataclass
class _JobResult:
    error: str | None = None
    # 收尾阶段生成的通知（图谱刷新结果或失败原因）
    notice: str | None = None
    # 任务终态先暂存在结果中，所有写锁释放后才写入对外可见的 state
    terminal_state: JobState | None = None


@dataclass
class _Job:
    job_id: str
    kind: JobKind
    state: JobState = "running"
    phase: JobPhase = "ingesting"
    progress: _JobProgress = field(default_factory=_JobProgress)
    items: list[_JobItem] = field(default_factory=list)
    result: _JobResult = field(default_factory=_JobResult)


@dataclass(frozen=True)
class JobSpec:
    """一种任务种类的声明式描述：start_* 入口只做参数装配，不各自手写启动流程。

    ``runner`` 是绑定好本次参数的任务体；``progress`` 是每次启动的逐次状态。
    新增任务种类 = 增加一个 ``_run_*`` 任务体 +
    一条 start_* 薄入口（或直接以本表参数调用 ``_begin_job``），骨架与收尾不再复制。
    """

    kind: JobKind
    runner: Callable[[_Job], None]
    phase: JobPhase = "ingesting"
    progress: _JobProgress | None = None
    recover_before_write: bool = True


# ---- 进程内任务管理（单任务槽） ----


class LibraryJobManager:
    """进程内单任务槽：一次只跑一个资料库任务，状态只存内存。

    任务在 daemon 线程中串行执行，避免并发写 SQLite；取消在当前文件处理完后生效。每个任务启动时
    取得 vault 写锁，冲突抛 ``LibraryJobBusyError``；任务开始时先完成中断的消减发布。
    """

    _LOCK_ACQUIRE_TIMEOUT_SECS: float = HTTP_WRITE_LOCK_TIMEOUT_SECS

    def __init__(
        self,
        *,
        vault: Path,
        data_dir: Path | None = None,
        registry: SyncRegistry | None = None,
        ingest_handler: IngestHandler,
        index_runner: IndexRunner,
        api_key_env: str,
        scan_runner: ScanRunner | None = None,
        purge_runner: PurgeRunner | None = None,
        purge_only_user_removals: PurgeOnlyUserRemovalsProbe | None = None,
        remove_runner: RemoveRunner | None = None,
        graph_refresh_runner: GraphRefreshRunner | None = None,
    ) -> None:
        self._targets = _JobTargets(
            vault=vault, data_dir=data_dir, registry=registry, api_key_env=api_key_env
        )
        self._runners = _JobRunners(
            ingest=ingest_handler,
            index=index_runner,
            scan=scan_runner,
            purge=purge_runner,
            purge_only_user_removals=purge_only_user_removals,
            remove=remove_runner,
            graph_refresh=graph_refresh_runner,
        )
        self._lock = threading.Lock()
        self._job: _Job | None = None
        self._cancel = threading.Event()
        lock_roots = {vault.resolve()}
        if data_dir is not None:
            lock_roots.add(data_dir.resolve())
        # thread_local=False：请求线程取得、任务线程释放。
        self._write_locks = [
            FileLock(
                str(library_lock_path(root)),
                thread_local=False,
                timeout=self._LOCK_ACQUIRE_TIMEOUT_SECS,
            )
            for root in sorted(lock_roots)
        ]

    # -- 写锁生命周期 --

    def _acquire_write_lock(self) -> None:
        try:
            acquire_write_locks(self._write_locks, self._LOCK_ACQUIRE_TIMEOUT_SECS)
        except Timeout as exc:
            raise LibraryJobBusyError("another siku process is writing to this library") from exc

    def _release_write_lock(self) -> None:
        for lock in reversed(self._write_locks):
            try:
                lock.release()
            except RuntimeError:
                logger.debug("library write lock already released", exc_info=True)

    def _recover_before_write(self) -> None:
        """任务体第一步（写锁已持有）：完成上次中断的移除发布。"""
        if self._targets.registry is not None and self._targets.data_dir is not None:
            ensure_library_writable(self._targets.data_dir, self._targets.registry)

    def _spawn(self, spec: JobSpec, job: _Job) -> None:
        """启动任务线程；写锁在任务所有写入与发布结束后释放。

        恢复步骤与任务体的异常都落到 failed 终态，避免任务槽永久返回 409。
        终态暂存到任务对象，所有写锁释放后才对外可见。
        """

        def _wrapped() -> None:
            try:
                try:
                    # 清理和移除任务会自行重试 user_removed 收尾，因此跳过通用恢复检查。
                    if spec.recover_before_write:
                        self._recover_before_write()
                    spec.runner(job)
                except Exception as exc:
                    logger.debug(
                        "library job crashed: job_id=%s error_class=%s",
                        job.job_id,
                        type(exc).__name__,
                        exc_info=True,
                    )
                    self._fail_job(
                        job,
                        map_domain_error(
                            exc, api_key_env=self._targets.api_key_env, surface="http"
                        ).message,
                    )
            finally:
                self._release_write_lock()
                with self._lock:
                    if job.result.terminal_state is None:
                        job.result.terminal_state = "failed"
                        job.result.error = "library job ended without a terminal result"
                    job.state = job.result.terminal_state
                    job.progress.current = None

        threading.Thread(target=_wrapped, daemon=True, name="siku-library-job").start()

    # -- 公开接口（HTTP 端点调用） --

    def _begin_job(self, spec: JobSpec) -> LibraryJobResponse:
        """五个 start_* 入口的统一骨架：建任务 → 占槽 → 取写锁 → 落终态前先应答。

        锁顺序（manager 锁 → 进程写锁）、事件创建与应答时机与拆分前逐字一致；
        spawn 在锁外进行，请求线程不等待任务体执行。
        """
        with self._lock:
            self._raise_if_busy()
            self._acquire_write_lock()
            job = _Job(
                job_id=uuid4().hex,
                kind=spec.kind,
                phase=spec.phase,
                progress=spec.progress or _JobProgress(),
            )
            self._job = job
            self._cancel = threading.Event()
            response = self._to_response(job)
        self._spawn(spec, job)
        return response

    def start_ingest(self, staged_paths: list[Path]) -> LibraryJobResponse:
        return self._begin_job(
            JobSpec(
                kind="ingest",
                runner=lambda job: self._run_ingest(job, list(staged_paths)),
                progress=_JobProgress(total=len(staged_paths)),
            )
        )

    def start_rebuild(self) -> LibraryJobResponse:
        return self._begin_job(JobSpec(kind="rebuild", runner=self._run_rebuild))

    def start_scan(
        self, *, full: bool = False, plans: list[SourcePlan] | None = None
    ) -> LibraryJobResponse:
        """立即执行一轮来源扫描，与其它资料库任务共用单任务槽。

        ``plans`` 非 None 时只执行槽外已算好的计划；None 时由任务体自行计划并执行。
        写锁冲突时自动调度跳过本轮，手动扫描报忙。
        """
        if self._runners.scan is None:
            raise RuntimeError("scan runner is not configured")
        return self._begin_job(
            JobSpec(
                kind="scan",
                runner=lambda job: self._run_scan(job, full, plans),
                phase="scanning",
            )
        )

    def try_start_scan(self, *, full: bool = False, plans: list[SourcePlan] | None = None) -> bool:
        """槽空闲时启动自动扫描；忙时跳过本轮。"""
        try:
            self.start_scan(full=full, plans=plans)
        except LibraryJobBusyError:
            return False
        except RuntimeError:
            return False
        return True

    def start_purge(self) -> LibraryJobResponse:
        """物理清理全部已标记文档；唯一删除路径，端点层已强制确认标记。"""
        if self._runners.purge is None:
            raise RuntimeError("purge runner is not configured")
        return self._begin_job(
            JobSpec(
                kind="purge",
                runner=self._run_purge,
                phase="purging",
                recover_before_write=False,
            )
        )

    def start_remove(self, source_id: str) -> LibraryJobResponse:
        """单来源确认移除任务；资格由端点层预判，任务体取得写锁后复核。"""
        if self._runners.remove is None:
            raise RuntimeError("remove runner is not configured")
        return self._begin_job(
            JobSpec(
                kind="remove",
                runner=lambda job: self._run_remove(job, source_id),
                phase="purging",
                progress=_JobProgress(total=1),
                recover_before_write=False,
            )
        )

    def snapshot(self, job_id: str) -> LibraryJobResponse | None:
        with self._lock:
            job = self._job
            if job is None or job.job_id != job_id:
                return None
            return self._to_response(job)

    def request_cancel(self, job_id: str) -> LibraryJobResponse | None:
        with self._lock:
            job = self._job
            if job is None or job.job_id != job_id:
                return None
            if job.state != "running":
                raise LibraryJobNotRunningError(f"job {job_id} is not running (state={job.state})")
            self._cancel.set()
            return self._to_response(job)

    # -- 内部实现 --

    def _fail_job(self, job: _Job, message: str) -> None:
        """暂存失败结果；对外终态在任务释放写锁后发布。"""
        with self._lock:
            job.result.terminal_state = "failed"
            job.result.error = message

    def _raise_if_busy(self) -> None:
        if self._job is not None and self._job.state == "running":
            raise LibraryJobBusyError(f"job {self._job.job_id} is still running")

    def _to_response(self, job: _Job) -> LibraryJobResponse:
        return LibraryJobResponse(
            job_id=job.job_id,
            kind=job.kind,
            state=job.state,
            phase=job.phase,
            total=job.progress.total,
            done=job.progress.done,
            failed=job.progress.failed,
            current=job.progress.current,
            items=[
                LibraryJobItemResponse(
                    name=item.name, path=item.path, status=item.status, detail=item.detail
                )
                for item in job.items
            ],
            error=job.result.error,
            notice=job.result.notice,
        )

    def _append_item(self, job: _Job, item: _JobItem) -> None:
        with self._lock:
            job.items.append(item)

    # ---- 扫描观察者回调（_JobObserver 的唯一写入口） ----

    def record_total(self, job: _Job, total: int) -> None:
        with self._lock:
            job.progress.total = total

    def record_op_started(self, job: _Job, label: str) -> None:
        with self._lock:
            job.progress.current = label

    def record_op_finished(self, job: _Job, result: ScanOpResult) -> None:
        with self._lock:
            job.items.append(
                _JobItem(
                    name=result.name,
                    path=result.path,
                    status=result.status,
                    detail=result.detail,
                )
            )
            job.progress.done += 1
            if result.status == "failed":
                job.progress.failed += 1
            job.progress.current = None

    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def _finish_with_index(self, job: _Job, *, rebuild: bool, cancelled: bool = False) -> None:
        """任务收尾：按需衔接索引并落终态；索引失败时任务失败。

        取消只停止尚未开始的工作，已入库或已清理的变更仍发布到索引。
        """
        if not rebuild:
            with self._lock:
                has_changes = any(
                    item.status in ("created", "updated", "removed") for item in job.items
                )
            if not has_changes:
                self._set_terminal_state(job, cancelled=cancelled)
                return
        with self._lock:
            job.phase = "indexing"
            job.progress.current = None
        try:
            self._runners.index(rebuild)
        except Exception as exc:
            logger.debug(
                "library index sync failed: error_class=%s detail=%s",
                type(exc).__name__,
                exc,
                exc_info=True,
            )
            # 错误文案面向桌面用户：指向设置页，不含配置路径与命令行教程。
            message = map_domain_error(
                exc, api_key_env=self._targets.api_key_env, surface="http"
            ).message
            self._fail_job(job, message)
            return
        if not rebuild:
            self._refresh_graph_after_index(job, cancelled=cancelled)
        self._set_terminal_state(job, cancelled=cancelled)

    def _set_terminal_state(self, job: _Job, *, cancelled: bool) -> None:
        """终态写入的统一出口：cancelled 与 succeeded 二选一。"""
        with self._lock:
            job.result.terminal_state = "cancelled" if cancelled else "succeeded"

    def _finish_after_body(self, job: _Job, *, rebuild: bool = False) -> None:
        """任务体之后的统一骨架：取消门 → 索引收尾 → 终态。

        取消只停止尚未开始的工作；已入库或已清理的变更仍发布到索引。
        """
        if self._cancel.is_set():
            with self._lock:
                job.progress.current = None
            self._finish_with_index(job, rebuild=rebuild, cancelled=True)
            return
        self._finish_with_index(job, rebuild=rebuild)

    def _refresh_graph_after_index(self, job: _Job, *, cancelled: bool) -> None:
        """索引发布后按开关增量维护图谱。

        取消的任务不触发；刷新失败只写通知，不改任务终态，旧图谱保持可读。
        """
        if cancelled or self._runners.graph_refresh is None:
            return
        try:
            outcome = self._runners.graph_refresh()
        except Exception as exc:
            logger.debug(
                "library graph auto refresh failed: error_class=%s detail=%s",
                type(exc).__name__,
                exc,
                exc_info=True,
            )
            with self._lock:
                job.result.notice = "图谱自动更新失败：旧图谱保持有效，请稍后重试或显式更新图谱。"
            return
        if outcome.message is not None:
            with self._lock:
                job.result.notice = outcome.message

    def _record_report(self, job: _Job, source_name: str, report: IngestReport) -> None:
        for item in report.items:
            self._append_item(
                job,
                _JobItem(
                    name=item.source_path.name,
                    path=item.attachment_path.relative_to(self._targets.vault).as_posix(),
                    status=item.status,
                ),
            )
        for ignored in report.ignored_paths:
            self._append_item(
                job,
                _JobItem(
                    name=ignored.name,
                    path=source_name,
                    status="ignored",
                    detail="不支持的文件类型，已忽略。",
                ),
            )

    def _record_failure(self, job: _Job, path: Path, exc: Exception) -> None:
        if isinstance(exc, IngestError):
            detail = ingest_error_message(exc)
        else:
            detail = "文件处理失败：请查看服务日志；技术详情见日志。"
        logger.debug(
            "library ingest item failed: file=%s error_class=%s detail=%s",
            path.name,
            type(exc).__name__,
            exc,
            exc_info=exc,
        )
        self._append_item(
            job, _JobItem(name=path.name, path=path.name, status="failed", detail=detail)
        )

    def _run_ingest(self, job: _Job, staged: list[Path]) -> None:
        processed = 0
        cancelled = False
        for path in staged:
            if self._cancel.is_set():
                cancelled = True
                break
            with self._lock:
                job.progress.current = path.name
            try:
                report = self._runners.ingest(path, self._targets.vault)
            except Exception as exc:  # IngestError 与未预期异常都归一为失败条目
                self._record_failure(job, path, exc)
                with self._lock:
                    job.progress.failed += 1
            else:
                self._record_report(job, path.name, report)
            finally:
                discard_staged(path)
                with self._lock:
                    job.progress.done += 1
                    job.progress.current = None
            processed += 1
        if cancelled:
            for path in staged[processed:]:
                discard_staged(path)
        # 取消后仍发布已入库的变更，避免文档暂时无法检索（骨架统一处理）。
        self._finish_after_body(job)

    def _run_rebuild(self, job: _Job) -> None:
        self._finish_with_index(job, rebuild=True)

    def _run_scan(self, job: _Job, full: bool, plans: list[SourcePlan] | None) -> None:
        """扫描任务体：计划与执行交给 sync 执行体，进度经观察者写入任务快照。

        顶层异常必须转为任务失败，否则任务槽会一直返回 409。
        """
        scan_runner = self._runners.scan
        if scan_runner is None:
            raise RuntimeError("scan runner is not configured")
        try:
            scan_runner(full, plans, _JobObserver(self, job))
        except Exception as exc:
            logger.debug(
                "library scan job failed: error_class=%s", type(exc).__name__, exc_info=True
            )
            self._fail_job(job, "扫描执行失败：请查看服务日志后重试；已完成的动作保持有效。")
            return
        self._finish_after_body(job)

    def _run_purge(self, job: _Job) -> None:
        purge_runner = self._runners.purge
        if purge_runner is None:
            raise RuntimeError("purge runner is not configured")
        # user_removed 已由无模型消减发布完成，跳过需要 embedding 的索引同步。
        # 判定逻辑在 sync 层（purge_only_user_removals），API 层不读登记表做策略。
        probe = self._runners.purge_only_user_removals
        only_user_removals = probe is not None and probe()
        try:
            purge_runner(_JobObserver(self, job))
        except Exception as exc:
            logger.debug(
                "library purge job failed: error_class=%s", type(exc).__name__, exc_info=True
            )
            self._fail_job(job, "清理执行失败：请查看服务日志后重试；未删除的标记仍保留。")
            return
        if only_user_removals:
            with self._lock:
                job.progress.current = None
            self._set_terminal_state(job, cancelled=self._cancel.is_set())
            return
        self._finish_after_body(job)

    def _run_remove(self, job: _Job, source_id: str) -> None:
        """移除任务体；索引消减内含在执行体内，收尾不再触发模型相关同步。"""
        remove_runner = self._runners.remove
        if remove_runner is None:
            raise RuntimeError("remove runner is not configured")
        try:
            if self._targets.registry is not None and self._targets.data_dir is not None:
                ensure_library_writable(
                    self._targets.data_dir,
                    self._targets.registry,
                    retry_user_removal_source_id=source_id,
                )
            completed = remove_runner(source_id, _JobObserver(self, job))
        except Exception as exc:
            logger.debug(
                "library remove job failed: source_id=%s error_class=%s",
                source_id,
                type(exc).__name__,
                exc_info=True,
            )
            message = map_domain_error(
                exc, api_key_env=self._targets.api_key_env, surface="http"
            ).message
            self._fail_job(job, message)
            return
        with self._lock:
            if completed:
                job.result.terminal_state = "succeeded"
            elif self._cancel.is_set():
                job.result.terminal_state = "cancelled"
            else:
                job.result.terminal_state = "failed"
                job.result.error = (
                    "移除未完成：受管文件、索引或图谱/Wiki 收尾存在失败；可按同一来源重试。"
                )


@dataclass(frozen=True)
class _JobTargets:
    """任务管理器的目标环境；字段总是一起传递，api_key_env 属环境配置。"""

    vault: Path
    data_dir: Path | None = None
    registry: SyncRegistry | None = None
    api_key_env: str = ""


@dataclass(frozen=True)
class _JobRunners:
    """任务体的可注入执行器；聚合后管理器只持有两个配置对象。"""

    ingest: IngestHandler
    index: IndexRunner
    scan: ScanRunner | None = None
    purge: PurgeRunner | None = None
    purge_only_user_removals: PurgeOnlyUserRemovalsProbe | None = None
    remove: RemoveRunner | None = None
    graph_refresh: GraphRefreshRunner | None = None


class _JobObserver:
    """把任务快照适配为 sync 执行体需要的 ``ScanObserver``。"""

    def __init__(self, manager: LibraryJobManager, job: _Job) -> None:
        self._manager = manager
        self._job = job

    def set_total(self, total: int) -> None:
        self._manager.record_total(self._job, total)

    def op_started(self, label: str) -> None:
        self._manager.record_op_started(self._job, label)

    def op_finished(self, result: ScanOpResult) -> None:
        self._manager.record_op_finished(self._job, result)

    def is_cancelled(self) -> bool:
        return self._manager.cancelled()


class SyncScheduler:
    """内置轮询调度：每轮读取扫描间隔，≤0 时关闭自动扫描。

    检测在任务槽外完成，有变更或待对账时才尝试启动扫描；槽忙则丢弃本轮计划。等待按
    1 秒切片，间隔修改即时生效；检测异常只记日志，线程不退出。
    """

    _JOIN_TIMEOUT_SECS: float = 5

    def __init__(
        self,
        registry: SyncRegistry,
        manager: LibraryJobManager,
        *,
        plan_provider: PlanProvider,
        reconcile_probe: Callable[[], bool] | None = None,
    ) -> None:
        self._registry = registry
        self._manager = manager
        self._plan_provider = plan_provider
        self._reconcile_probe = reconcile_probe
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        # 每次启停换新 Event，旧线程只监听已停止的旧 Event。
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._loop, args=(self._stop,), daemon=True, name="siku-sync-scheduler"
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=self._JOIN_TIMEOUT_SECS)
            self._thread = None

    def _loop(self, stop_event: threading.Event) -> None:
        since_last = 0.0
        while True:
            if stop_event.wait(timeout=1.0):
                return
            interval = self._registry.get_scan_interval()
            if interval <= 0:
                since_last = 0.0
                continue
            since_last += 1.0
            if since_last < interval:
                continue
            since_last = 0.0
            try:
                plans = self._plan_provider(False)
                needs_reconcile = self._reconcile_probe() if self._reconcile_probe else False
            except Exception:
                logger.exception("sync plan cycle failed; deferring this round")
                continue
            # 即使没有扫描变更，只要有待对账的检疫移位也要进入任务槽。
            if any(plan.has_work for plan in plans) or needs_reconcile:
                self._manager.try_start_scan(full=False, plans=plans)
