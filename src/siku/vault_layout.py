"""vault 目录布局与 ``--<id>`` 命名约定的唯一解释点。

约定（由摄取管线 ``_artifact_stem`` 写入、本模块读取）：

- 受管文档在 vault 内以「原件 + Markdown 投影」成对存在，文件名为
  ``<原始名>--<source_id>.<后缀>``，投影固定为 ``<原始名>--<source_id>.md``；
- 原件放 ``attachments/``，投影放 ``notes/``；被超替/移除的旧版本移入
  ``superseded/`` 检疫目录，其下保持 ``attachments/``、``notes/`` 同构布局；
- ``source_id`` 为十六进制串，跨长度兼容（8~64 位）。

子目录名常量以本模块为唯一来源，消费方一律引用常量，不得散落字面量。
本模块落位 ``siku`` 根层（不依赖任何其他内核模块）：ingest/retrieve 的
import-linter 契约禁止它们依赖 ``siku.sync``，布局常量必须放在所有内核模块
都可引用的底层位置，否则「唯一来源」会被迫生出字面量副本。
"""

from __future__ import annotations

import re
from pathlib import Path

# vault 下的固定子目录名
ATTACHMENTS_DIR_NAME = "attachments"
NOTES_DIR_NAME = "notes"
# superseded 文档移入此目录后不再进入索引。
QUARANTINE_DIR_NAME = "superseded"

# source_id 短哈希长度：文档路径哈希与暂存/上传路径共用的截断位数。
SOURCE_ID_SHORT_LEN = 12
_SOURCE_ID_BODY_PATTERN = r"[0-9a-f]{8,64}"
SOURCE_ID_PATTERN = rf"^{_SOURCE_ID_BODY_PATTERN}$"

# 附件/投影文件名中嵌入的 source_id 后缀（ingest pipeline _artifact_stem 约定）
_SOURCE_ID_SUFFIX = re.compile(rf"--({_SOURCE_ID_BODY_PATTERN})$")
_SOURCE_ID = re.compile(SOURCE_ID_PATTERN)


def is_source_id(value: str) -> bool:
    """验证管线生成的来源 ID 格式。"""
    return _SOURCE_ID.fullmatch(value) is not None


def source_id_of_artifact(artifact_path: Path) -> str | None:
    """从附件/投影文件名解析嵌入的 source_id；非管线命名返回 None。"""
    match = _SOURCE_ID_SUFFIX.search(artifact_path.stem)
    return match.group(1) if match else None


def artifact_basename(artifact_path: Path) -> str:
    """附件/投影文件名剥离 source_id 后缀后的原始文件名。"""
    return _SOURCE_ID_SUFFIX.sub("", artifact_path.stem) + artifact_path.suffix


def doc_files(vault: Path, doc_source_id: str) -> list[Path]:
    """文档在 attachments/ 与 notes/ 原位的文件（missing 与对账路径使用）。"""
    if not is_source_id(doc_source_id):
        return []
    attachments = vault / ATTACHMENTS_DIR_NAME
    notes = vault / NOTES_DIR_NAME
    paths: list[Path] = []
    if attachments.is_dir():
        paths.extend(attachments.glob(f"*--{doc_source_id}.*"))
    if notes.is_dir():
        paths.extend(notes.glob(f"*--{doc_source_id}.md"))
    return [path for path in paths if not path.is_symlink()]


def quarantine_files(vault: Path, doc_source_id: str) -> list[Path]:
    """文档在检疫目录（attachments/ 与 notes/ 同构布局）中的副本。"""
    if not is_source_id(doc_source_id):
        return []
    quarantine = vault / QUARANTINE_DIR_NAME
    if not quarantine.is_dir():
        return []
    # `*--<id>.*` 已同时覆盖原件与 .md 投影（管线命名一致）
    paths: list[Path] = []
    for role in (ATTACHMENTS_DIR_NAME, NOTES_DIR_NAME):
        role_dir = quarantine / role
        if role_dir.is_dir():
            paths.extend(role_dir.glob(f"*--{doc_source_id}.*"))
    return sorted(paths)
