"""检索 SQLite 与向量目录的路径及文件操作。"""

from __future__ import annotations

import os
import shutil
from collections.abc import Sequence
from pathlib import Path

from siku.retrieve.errors import IndexCorruptError
from siku.retrieve.store import SqliteIndex
from siku.retrieve.vector_store import LanceVectorStore, read_commit_marker

DATABASE_NAME = "retrieval.sqlite3"
VECTORS_DIR_NAME = "vectors"
TEMP_DB_SUFFIX = ".tmp"
TEMP_VECTORS_SUFFIX = ".tmp"
SQLITE_SIDECARS = ("-wal", "-shm")

__all__ = (
    "commit_markers_match",
    "copy_sources_between_stores",
    "database_path",
    "ensure_commit_consistency",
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


def ensure_commit_consistency(index: SqliteIndex, vectors_dir: Path) -> None:
    """校验索引元数据与向量目录的提交凭证一致；不一致按索引损坏拒绝使用。

    ``vectors_dir`` 不存在时按凭证缺失处理（与各调用点原行为一致）。
    """
    db_commit = index.get_meta("vectors_commit")
    vectors_commit = read_commit_marker(vectors_dir) if vectors_dir.is_dir() else None
    if not commit_markers_match(db_commit, vectors_commit):
        raise IndexCorruptError(
            "Index metadata and vector store commit markers do not match; "
            "the index is in an inconsistent state. "
            "Run 'siku index --rebuild' to regenerate it."
        )


def copy_sources_between_stores(
    src_index: SqliteIndex,
    src_vectors: Path,
    dst_index: SqliteIndex,
    dst_vectors: LanceVectorStore,
    source_ids: Sequence[str],
) -> int:
    """把 ``source_ids`` 指代来源的文档/块/FTS5 与向量行整体搬到目标索引对。

    SQLite 侧经 ``copy_sources_from`` 整表搬运；向量侧逐块取行，行数与块数
    不一致视为源索引损坏。返回复制的块数。
    """
    dst_index.copy_sources_from(src_index, list(source_ids))
    old_vectors = LanceVectorStore.open(src_vectors)
    try:
        reused_chunks = src_index.chunks_of_sources(list(source_ids))
        reused_rows = old_vectors.rows_for_chunks({chunk.chunk_id for chunk in reused_chunks})
        if len(reused_rows) != len(reused_chunks):
            raise IndexCorruptError(
                "Vector store is missing rows for copied chunks "
                f"({len(reused_rows)} of {len(reused_chunks)} present); "
                "run 'siku index --rebuild' to regenerate the index."
            )
        dst_vectors.add_rows(reused_rows)
        return len(reused_chunks)
    finally:
        old_vectors.close()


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
