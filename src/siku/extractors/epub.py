"""EPUB Extractor。"""

import zipfile
from pathlib import Path

from siku.extractors.common import document_or_raise, parse_html
from siku.extractors.models import ExtractedBlock, ExtractedDocument


class EpubExtractor:
    """EPUB 内 XHTML 文档适配器。"""

    suffixes: tuple[str, ...] = (".epub",)

    def extract(self, source_path: Path) -> ExtractedDocument:
        blocks: list[ExtractedBlock] = []
        title = source_path.stem
        with zipfile.ZipFile(source_path) as archive:
            members = sorted(
                name
                for name in archive.namelist()
                if name.lower().endswith((".html", ".htm", ".xhtml"))
            )
            for member in members:
                heading, text = parse_html(archive.read(member).decode("utf-8"))
                if text.strip():
                    title = heading or title
                    blocks.append(ExtractedBlock(text.strip(), f"chapter:{Path(member).stem}"))
        return document_or_raise(source_path, blocks, title=title)
