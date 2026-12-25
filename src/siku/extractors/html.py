"""HTML Extractor。"""

from pathlib import Path

from siku.extractors.common import document_or_raise, parse_html
from siku.extractors.models import ExtractedBlock, ExtractedDocument


class HtmlExtractor:
    """HTML 可见文本适配器。"""

    suffixes: tuple[str, ...] = (".html", ".htm")

    def extract(self, source_path: Path) -> ExtractedDocument:
        heading, text = parse_html(source_path.read_text(encoding="utf-8"))
        return document_or_raise(
            source_path, (ExtractedBlock(text.strip()),), title=heading or source_path.stem
        )
