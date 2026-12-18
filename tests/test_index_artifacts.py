"""检索索引成对工件文件操作测试。"""

import os
from pathlib import Path

import pytest

from siku.retrieve.index_artifacts import (
    commit_markers_match,
    database_path,
    remove_staged_artifacts,
    replace_staged_pair,
    replace_staged_sqlite,
    staged_artifact_paths,
    vectors_dir_path,
)


def test_artifact_paths_and_commit_marker_match() -> None:
    data_dir = Path("/tmp/siku-index")
    assert database_path(data_dir) == data_dir / "retrieval.sqlite3"
    assert vectors_dir_path(data_dir) == data_dir / "vectors"
    assert staged_artifact_paths(data_dir) == (
        data_dir / "retrieval.sqlite3.tmp",
        data_dir / "vectors.tmp",
    )
    assert commit_markers_match("same", "same")
    assert not commit_markers_match(None, "same")
    assert not commit_markers_match("same", None)
    assert not commit_markers_match("left", "right")


def test_remove_staged_artifacts_cleans_sqlite_sidecars_and_vector_tree(
    tmp_path: Path,
) -> None:
    staged_db, staged_vectors = staged_artifact_paths(tmp_path)
    for suffix in ("", "-wal", "-shm"):
        Path(f"{staged_db}{suffix}").touch()
    (staged_vectors / "nested").mkdir(parents=True)
    (staged_vectors / "nested" / "payload").touch()

    remove_staged_artifacts(staged_db, staged_vectors)

    assert not staged_db.exists()
    assert not Path(f"{staged_db}-wal").exists()
    assert not Path(f"{staged_db}-shm").exists()
    assert not staged_vectors.exists()


def test_replace_staged_pair_orders_vectors_before_sqlite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    final_db = database_path(tmp_path)
    final_vectors = vectors_dir_path(tmp_path)
    staged_db, staged_vectors = staged_artifact_paths(tmp_path)
    final_db.touch()
    (final_vectors / "old").mkdir(parents=True)
    for suffix in ("-wal", "-shm"):
        Path(f"{final_db}{suffix}").touch()
    staged_db.touch()
    (staged_vectors / "new").mkdir(parents=True)
    replacements: list[tuple[str, str]] = []
    original_replace = os.replace

    def record_replace(source: str | Path, target: str | Path) -> None:
        replacements.append((Path(source).name, Path(target).name))
        original_replace(source, target)

    monkeypatch.setattr("siku.retrieve.index_artifacts.os.replace", record_replace)
    replace_staged_pair(final_db, final_vectors, staged_db, staged_vectors)

    assert replacements == [
        ("vectors.tmp", "vectors"),
        ("retrieval.sqlite3.tmp", "retrieval.sqlite3"),
    ]
    assert (final_vectors / "new").is_dir()
    assert not Path(f"{final_db}-wal").exists()
    assert not Path(f"{final_db}-shm").exists()


def test_replace_staged_pair_propagates_sqlite_replace_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    final_db = database_path(tmp_path)
    final_vectors = vectors_dir_path(tmp_path)
    staged_db, staged_vectors = staged_artifact_paths(tmp_path)
    staged_db.touch()
    staged_vectors.mkdir()
    original_replace = os.replace
    replacement_count = 0

    def fail_second_replace(source: str | Path, target: str | Path) -> None:
        nonlocal replacement_count
        replacement_count += 1
        if replacement_count == 2:
            raise OSError("sqlite replace failed")
        original_replace(source, target)

    monkeypatch.setattr("siku.retrieve.index_artifacts.os.replace", fail_second_replace)
    with pytest.raises(OSError, match="sqlite replace failed"):
        replace_staged_pair(final_db, final_vectors, staged_db, staged_vectors)
    assert final_vectors.is_dir()
    assert staged_db.is_file()


def test_replace_staged_sqlite_cleans_sidecars_before_replacing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    final_db = database_path(tmp_path)
    staged_db, _ = staged_artifact_paths(tmp_path)
    staged_db.touch()
    for suffix in ("-wal", "-shm"):
        Path(f"{final_db}{suffix}").touch()
    replacements: list[tuple[str, str]] = []
    original_replace = os.replace

    def record_replace(source: str | Path, target: str | Path) -> None:
        replacements.append((Path(source).name, Path(target).name))
        original_replace(source, target)

    monkeypatch.setattr("siku.retrieve.index_artifacts.os.replace", record_replace)
    replace_staged_sqlite(staged_db, final_db)

    assert replacements == [("retrieval.sqlite3.tmp", "retrieval.sqlite3")]
    assert final_db.is_file()
    assert not Path(f"{final_db}-wal").exists()
    assert not Path(f"{final_db}-shm").exists()
