"""清理态守卫统一的回归测试（第四轮结构治理 P8/P4 行为增强）。

行为口径：HTTP 写入口（ingest/graph/wiki/来源登记写）统一经
``library_write_guard_for``——管理库写入先完成中断的移除恢复；隔离目标
（自定义 vault）不拦清理态检查。wiki 面从「按 data_dir 判据跳过」对齐为
「跟随实际写入的 data_dir」，来源登记写补齐此前缺失的恢复前置。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from siku.retrieve.models import IndexReport
from siku.sync import locking as sync_locking
from siku.sync.registry import SyncRegistry
from siku.sync.removal import ensure_library_writable as _ensure_library_writable


@pytest.fixture()
def app_client(tmp_path: Path) -> TestClient:
    from siku.api.app import create_app

    vault = tmp_path / "vault"
    data_dir = tmp_path / "data"

    def _index_runner(rebuild: bool) -> IndexReport:
        return IndexReport(
            created=0,
            updated=0,
            skipped=0,
            removed=0,
            total_chunks=0,
            index_version=1,
            rebuilt=rebuild,
        )

    application = create_app(vault=vault, data_dir=data_dir, index_runner=_index_runner)
    application.state.vault = vault
    application.state.data_dir = data_dir
    return TestClient(application)


def test_registry_write_route_runs_recovery_step(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """来源启停/删除登记写走统一守卫：清理态检查（中断移除恢复）先于写登记执行。"""
    calls: list[Path] = []
    original = _ensure_library_writable

    def _recorder(data_dir: Path, registry: SyncRegistry) -> None:
        calls.append(data_dir)
        original(data_dir, registry)

    monkeypatch.setattr(sync_locking, "ensure_library_writable", _recorder)

    data_dir = app_client.app.state.data_dir  # type: ignore[attr-defined]
    feed = tmp_path / "feed"
    feed.mkdir()
    created = app_client.post("/api/library/sources", json={"path": str(feed)})
    assert created.status_code == 200
    source_id = created.json()["id"]
    assert calls == []  # 登记创建无写锁，不触发守卫

    assert (
        app_client.put(f"/api/library/sources/{source_id}", json={"enabled": False}).status_code
        == 200
    )
    assert calls == [data_dir]
    calls.clear()

    assert app_client.delete(f"/api/library/sources/{source_id}").status_code == 200
    assert calls == [data_dir]


def test_wiki_custom_data_dir_runs_cleanup_check(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """wiki 面对齐 graph 口径：自定义 data_dir 也按实际写入目标做清理态检查。"""
    calls: list[Path] = []
    original = _ensure_library_writable

    def _recorder(data_dir: Path, registry: SyncRegistry) -> None:
        calls.append(data_dir)
        original(data_dir, registry)

    monkeypatch.setattr(sync_locking, "ensure_library_writable", _recorder)

    default_data_dir = app_client.app.state.data_dir  # type: ignore[attr-defined]
    custom_data_dir = tmp_path / "custom-data"
    app_client.post("/api/wiki", json={"data_dir": str(custom_data_dir)})
    assert calls == [custom_data_dir]

    calls.clear()
    app_client.post("/api/wiki", json={})
    assert calls == [default_data_dir]


def test_graph_guard_checks_actual_data_dir(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """graph 面守卫保持既有口径：清理态检查跟随实际写入的 data_dir。"""
    calls: list[Path] = []
    original = _ensure_library_writable

    def _recorder(data_dir: Path, registry: SyncRegistry) -> None:
        calls.append(data_dir)
        original(data_dir, registry)

    monkeypatch.setattr(sync_locking, "ensure_library_writable", _recorder)

    custom_data_dir = tmp_path / "graph-data"
    app_client.post("/api/graph", json={"data_dir": str(custom_data_dir)})
    assert calls == [custom_data_dir]


def test_guard_for_skips_isolated_targets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """隔离目标（自定义 vault）不拦清理态检查：这是守卫判据的既有设计。"""
    calls: list[Path] = []
    monkeypatch.setattr(
        sync_locking,
        "ensure_library_writable",
        lambda data_dir, registry: calls.append(data_dir),
    )
    registry = SyncRegistry(tmp_path / "library.sqlite3")
    default_vault = tmp_path / "vault"
    default_vault.mkdir()
    custom_vault = tmp_path / "elsewhere"
    custom_vault.mkdir()

    with sync_locking.library_write_guard_for(
        default_vault,
        target_vault=custom_vault,
        data_dir=tmp_path / "custom-data",
        registry=registry,
        timeout=1.0,
    ):
        pass
    assert calls == []  # 自定义 vault：跳过检查

    with sync_locking.library_write_guard_for(
        default_vault,
        target_vault=default_vault,
        data_dir=tmp_path / "managed-data",
        registry=registry,
        timeout=1.0,
    ):
        pass
    assert calls == [tmp_path / "managed-data"]  # 管理库：按实际 data_dir 检查
