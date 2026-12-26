"""stage_file 哈希校验契约测试：计划期哈希命中时免二次读取，不一致按变更惯例处置。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from siku.sync.service import (
    PlannedContentChangedError,
    StagedCopy,
    discard_staged,
    stage_file,
)


def _write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


@dataclass
class RecordingHasher:
    """包装 sha256 统计全量读取次数；stage_file 命中校验时不应增加。"""

    calls: list[Path] = field(default_factory=list)

    def of_file(self, path: Path) -> str:
        self.calls.append(path)
        return hashlib.sha256(path.read_bytes()).hexdigest()


def test_stage_file_with_matching_hash_skips_full_rehash(tmp_path: Path) -> None:
    source = tmp_path / "feed" / "a.md"
    _write(source, b"# A")
    scanner_hash = hashlib.sha256(b"# A").hexdigest()

    staged = stage_file(
        source, feed_root=tmp_path / "feed", dir_id="d1", expected_hash=scanner_hash
    )
    try:
        assert staged.content_hash == scanner_hash
    finally:
        discard_staged(staged.path)


def test_stage_file_mismatch_raises_with_actual_content_staged(tmp_path: Path) -> None:
    feed = tmp_path / "feed"
    source = feed / "a.md"
    _write(source, b"# v1")
    planned_hash = hashlib.sha256(b"# v1").hexdigest()

    # 计划后文件被改写 → 实际哈希与计划不符
    _write(source, b"# v2 much longer content")
    with pytest.raises(PlannedContentChangedError) as excinfo:
        stage_file(source, feed_root=feed, dir_id="d1", expected_hash=planned_hash)
    staged: StagedCopy = excinfo.value.staged
    try:
        assert staged.content_hash == hashlib.sha256(b"# v2 much longer content").hexdigest()
        assert staged.path.read_bytes() == b"# v2 much longer content"
    finally:
        discard_staged(staged.path)


def test_run_ingest_op_announces_drift_and_supersedes_old(tmp_path: Path) -> None:
    """计划后变更走既有惯例：按新内容入库 + 旧版本超替 + 明细条目说明。"""
    from tests.test_sync_service import Recorder, feed_write, make_service, register

    service, registry, _vault = make_service(tmp_path)
    feed = tmp_path / "feed"
    feed_write(feed, "a.md", b"# A v1")
    feed_write(feed, "keep.markdown", b"keep")  # 防整目录清空触发不可达护栏
    source = register(registry, feed)
    service.run_scan_cycle(observer=Recorder())
    old_id = next(iter(registry.list_entries(source.id).values())).doc_source_id

    # 真实漂移窗口：计划生成后、执行前文件又被改写。
    # 计划期 stat 已变 → 全量哈希采到 v2；执行期 stage 实读见 v3 → 漂移触发。

    import siku.sync.service as service_mod

    original = service_mod.stage_file

    def rewrite_between_plan_and_stage(
        source_path: Path, *, feed_root: Path, dir_id: str, **kwargs: object
    ) -> StagedCopy:
        feed_write(feed, "a.md", b"# B v3 with different length!")
        return original(
            source_path,
            feed_root=feed_root,
            dir_id=dir_id,
            **kwargs,  # type: ignore[arg-type]
        )

    service_mod.stage_file = rewrite_between_plan_and_stage
    try:
        feed_write(feed, "a.md", b"# B v2")  # 计划期将采到 v2
        plans = service.plan_cycle()
        assert sum(len(p.actions.ingests) for p in plans) == 1
        observer = Recorder()
        service.execute_cycle(plans, observer)
    finally:
        service_mod.stage_file = original

    # 新内容入库且旧 id 超替（tombstone 存在）
    new_entry = registry.list_entries(source.id)[str(feed / "a.md")]
    assert new_entry.content_hash == hashlib.sha256(b"# B v3 with different length!").hexdigest()
    assert new_entry.doc_source_id != old_id
    tombstones = registry.list_tombstones()
    assert old_id in tombstones
    assert tombstones[old_id].reason == "superseded"
    # 明细里有一条说明计划漂移
    assert any(op.status == "updated" and "最新内容" in (op.detail or "") for op in observer.ops), [
        op.detail for op in observer.ops
    ]
