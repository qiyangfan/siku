"""检索 SQLite 与向量目录的路径及文件操作。"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

DATABASE_NAME = "retrieval.sqlite3"
VECTORS_DIR_NAME = "vectors"
TEMP_DB_SUFFIX = ".tmp"
TEMP_VECTORS_SUFFIX = ".tmp"
SQLITE_SIDECARS = ("-wal", "-shm")

__all__ = (
    "commit_markers_match",
    "database_path",
    "remove_sqlite_sidecars",
    "remove_staged_artifacts",
    "replace_staged_pair",
    "replace_staged_sqlite",
    "staged_artifact_paths",
    "vectors_dir_path",
)


def database_path(data_dir: Path) -> Path:
    return data_dir / DATABASE_NAME


def vectors_dir_path(data_dir: Path) -> Path:
    return data_dir / VECTORS_DIR_NAME


def staged_artifact_paths(data_dir: Path) -> tuple[Path, Path]:
    return (
        data_dir / (DATABASE_NAME + TEMP_DB_SUFFIX),
        data_dir / (VECTORS_DIR_NAME + TEMP_VECTORS_SUFFIX),
    )


def commit_markers_match(db_commit: str | None, vectors_commit: str | None) -> bool:
    return db_commit is not None and vectors_commit is not None and db_commit == vectors_commit


def remove_sqlite_sidecars(database: Path) -> None:
    for suffix in SQLITE_SIDECARS:
        sidecar = Path(str(database) + suffix)
        if sidecar.exists():
            sidecar.unlink()


def remove_staged_artifacts(staged_db: Path, staged_vectors: Path) -> None:
    for suffix in ("", *SQLITE_SIDECARS):
        candidate = Path(str(staged_db) + suffix)
        if candidate.exists():
            candidate.unlink()
    if staged_vectors.is_dir():
        shutil.rmtree(staged_vectors, ignore_errors=True)


def replace_staged_pair(
    final_db: Path,
    final_vectors: Path,
    staged_db: Path,
    staged_vectors: Path,
) -> None:
    remove_sqlite_sidecars(final_db)
    if final_vectors.is_dir():
        shutil.rmtree(final_vectors)
    os.replace(staged_vectors, final_vectors)
    os.replace(staged_db, final_db)


def replace_staged_sqlite(staged_db: Path, final_db: Path) -> None:
    remove_sqlite_sidecars(final_db)
    os.replace(staged_db, final_db)
