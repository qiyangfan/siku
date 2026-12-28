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

    def _recorder(
        data_dir: Path,
        registry: SyncRegistry,
        *,
        retry_user_removal_source_id: str | None = None,
    ) -> None:
        calls.append(data_dir)
        original(
            data_dir,
            registry,
            retry_user_removal_source_id=retry_user_removal_source_id,
        )

    monkeypatch.setattr(sync_locking, "ensure_library_writable", _recorder)

    data_dir = app_client.app.state.data_dir  # type: ignore[attr-defined]
    feed = tmp_path / "feed"
    feed.mkdir()
    created = app_client.post("/api/library/sources", json={"path": str(feed)})
    assert created.status_code == 200
    source_id = created.json()["id"]
    assert calls == [data_dir]  # 登记创建写入注册表前也先检查同库清理状态

    assert (
        app_client.put(f"/api/library/sources/{source_id}", json={"enabled": False}).status_code
        == 200
    )
    assert calls == [data_dir, data_dir]
    calls.clear()

    assert app_client.delete(f"/api/library/sources/{source_id}").status_code == 200
    assert calls == [data_dir]


def test_wiki_custom_data_dir_skips_managed_cleanup_check(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """wiki 和 graph 一样，只对应用管理的数据目录检查移除恢复状态。"""
    calls: list[Path] = []
    original = _ensure_library_writable

    def _recorder(
        data_dir: Path,
        registry: SyncRegistry,
        *,
        retry_user_removal_source_id: str | None = None,
    ) -> None:
        calls.append(data_dir)
        original(
            data_dir,
            registry,
            retry_user_removal_source_id=retry_user_removal_source_id,
        )

    monkeypatch.setattr(sync_locking, "ensure_library_writable", _recorder)

    default_data_dir = app_client.app.state.data_dir  # type: ignore[attr-defined]
    custom_data_dir = tmp_path / "custom-data"
    app_client.post("/api/wiki", json={"data_dir": str(custom_data_dir)})
    assert calls == []

    calls.clear()
    app_client.post("/api/wiki", json={})
    assert calls == [default_data_dir]


def test_graph_guard_checks_only_managed_data_dir(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """自定义输出目录不读应用注册表的清理状态；默认目录仍执行检查。"""
    calls: list[Path] = []
    original = _ensure_library_writable

    def _recorder(
        data_dir: Path,
        registry: SyncRegistry,
        *,
        retry_user_removal_source_id: str | None = None,
    ) -> None:
        calls.append(data_dir)
        original(
            data_dir,
            registry,
            retry_user_removal_source_id=retry_user_removal_source_id,
        )

    monkeypatch.setattr(sync_locking, "ensure_library_writable", _recorder)

    custom_data_dir = tmp_path / "graph-data"
    app_client.post("/api/graph", json={"data_dir": str(custom_data_dir)})
    assert calls == []
    app_client.post("/api/graph", json={})
    assert calls == [app_client.app.state.data_dir]  # type: ignore[attr-defined]


def test_guard_for_checks_only_managed_data_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """移除恢复状态按实际派生数据目录判断，独立目标不会被误拦。"""
    calls: list[Path] = []
    monkeypatch.setattr(
        sync_locking,
        "ensure_library_writable",
        lambda data_dir, registry, **_kwargs: calls.append(data_dir),
    )
    registry = SyncRegistry(tmp_path / "library.sqlite3")
    default_vault = tmp_path / "vault"
    default_vault.mkdir()
    custom_vault = tmp_path / "elsewhere"
    custom_vault.mkdir()

    with sync_locking.library_write_guard_for(
        target_vault=custom_vault,
        data_dir=tmp_path / "custom-data",
        managed_data_dir=tmp_path / "managed-data",
        registry=registry,
        timeout=1.0,
    ):
        pass
    assert calls == []  # 自定义 vault：跳过检查

    with sync_locking.library_write_guard_for(
        target_vault=default_vault,
        data_dir=tmp_path / "managed-data",
        managed_data_dir=tmp_path / "managed-data",
        registry=registry,
        timeout=1.0,
    ):
        pass
    assert calls == [tmp_path / "managed-data"]  # 管理库：按实际 data_dir 检查

    calls.clear()
    with sync_locking.library_write_guard_for(
        target_vault=custom_vault,
        data_dir=tmp_path / "managed-data",
        managed_data_dir=tmp_path / "managed-data",
        registry=registry,
        timeout=1.0,
    ):
        pass
    assert calls == [tmp_path / "managed-data"]  # 自定义 vault 仍共享管理数据目录


def test_different_vaults_sharing_data_dir_share_write_lock(tmp_path: Path) -> None:
    """不同 vault 写入同一派生目录时必须互斥。"""
    default_vault = tmp_path / "vault"
    custom_vault = tmp_path / "custom-vault"
    data_dir = tmp_path / "data"

    with (
        sync_locking.library_write_lock(default_vault, data_dir=data_dir, timeout=0.1),
        pytest.raises(sync_locking.LibraryWriteBusyError),
        sync_locking.library_write_lock(custom_vault, data_dir=data_dir, timeout=0.01),
    ):
        raise AssertionError("shared data lock was not enforced")


def test_multi_path_write_lock_uses_one_timeout_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    requested_timeouts: list[float] = []
    now = 0.0

    class AdvancingLock:
        def acquire(self, *, timeout: float, poll_interval: float) -> None:
            nonlocal now
            requested_timeouts.append(timeout)
            now += 0.75

        def release(self) -> None:
            pass

    monkeypatch.setattr(sync_locking, "monotonic", lambda: now)
    monkeypatch.setattr(sync_locking, "_open_lock", lambda _root: AdvancingLock())

    with sync_locking.library_write_lock(
        tmp_path / "vault", data_dir=tmp_path / "data", timeout=1.0
    ):
        pass

    assert requested_timeouts == [1.0, 0.25]


def test_resolved_vault_alias_runs_managed_recovery_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[Path] = []
    monkeypatch.setattr(
        sync_locking,
        "ensure_library_writable",
        lambda data_dir, registry: calls.append(data_dir),
    )
    registry = SyncRegistry(tmp_path / "registry.sqlite3")
    default_vault = tmp_path / "vault"
    default_vault.mkdir()
    aliased_vault = default_vault / ".." / "vault"

    with sync_locking.library_write_guard_for(
        target_vault=aliased_vault,
        data_dir=tmp_path / "data",
        managed_data_dir=tmp_path / "data",
        registry=registry,
        timeout=1.0,
    ):
        pass
    assert calls == [tmp_path / "data"]
