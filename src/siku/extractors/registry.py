"""格式适配器注册表。"""

from siku.extractors.epub import EpubExtractor
from siku.extractors.excel import ExcelExtractor
from siku.extractors.html import HtmlExtractor
from siku.extractors.markdown import MarkdownExtractor
from siku.extractors.models import Extractor
from siku.extractors.pdf import PdfExtractor
from siku.extractors.powerpoint import PowerPointExtractor
from siku.extractors.word import WordExtractor

# 旧二进制 Office 格式 → 对应现代格式的转换指引（ADR-0013：不再宣称可直接抽取）
_LEGACY_OFFICE_TARGETS: dict[str, str] = {
    ".doc": ".docx",
    ".ppt": ".pptx",
    ".xls": ".xlsx",
}


def legacy_office_target(suffix: str) -> str | None:
    """旧二进制 Office 后缀对应的现代格式；非旧格式返回 None。"""
    return _LEGACY_OFFICE_TARGETS.get(suffix.lower())


def extractor_suffixes() -> tuple[tuple[str, Extractor], ...]:
    """全部格式适配器的 (后缀, 适配器) 展开；注册表与白名单共用同一事实源。"""
    extractors: tuple[Extractor, ...] = (
        MarkdownExtractor(),
        HtmlExtractor(),
        EpubExtractor(),
        PdfExtractor(),
        WordExtractor(),
        PowerPointExtractor(),
        ExcelExtractor(),
    )
    return tuple((suffix, extractor) for extractor in extractors for suffix in extractor.suffixes)


def extractor_registry() -> dict[str, Extractor]:
    """返回扩展名到格式适配器的注册表。"""
    return dict(extractor_suffixes())


def suffix_whitelist() -> set[str]:
    """全部格式适配器支持的后缀集合；扫描/摄取入口的 whitelist 单点来源。"""
    return {suffix for suffix, _extractor in extractor_suffixes()}
