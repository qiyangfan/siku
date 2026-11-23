"""索引文本构造的行为测试：上下文拼接、去重、占位锚点与正文保真。"""

import pytest

from siku.retrieve.index_text import build_index_text


@pytest.mark.parametrize(
    ("title", "source_name", "anchor", "content", "expected"),
    [
        (
            "季度报告",
            "report.pdf",
            "page:1",
            "正文内容",
            "季度报告\nreport.pdf\npage:1\n正文内容",
        ),
        ("", "report.pdf", "page:1", "正文内容", "report.pdf\npage:1\n正文内容"),
        ("   ", "report.pdf", "page:1", "正文内容", "report.pdf\npage:1\n正文内容"),
        (None, "report.pdf", "page:1", "正文内容", "report.pdf\npage:1\n正文内容"),
        ("report.pdf", "report.pdf", "page:1", "正文内容", "report.pdf\npage:1\n正文内容"),
        ("季度报告", "report.pdf", "content", "正文内容", "季度报告\nreport.pdf\n正文内容"),
        ("季度报告", "report.pdf", "", "正文内容", "季度报告\nreport.pdf\n正文内容"),
        (
            "季度报告",
            "report.pdf",
            "page:1",
            "季度报告 的正文",
            "report.pdf\npage:1\n季度报告 的正文",
        ),
        (
            "季度报告",
            "report.pdf",
            "page:1",
            "第 page:1 页正文",
            "季度报告\nreport.pdf\n第 page:1 页正文",
        ),
        (
            "季度报告",
            "report.pdf",
            "page:1",
            "report.pdf 的正文",
            "季度报告\npage:1\nreport.pdf 的正文",
        ),
    ],
)
def test_build_index_text_table(
    title: str | None,
    source_name: str,
    anchor: str,
    content: str,
    expected: str,
) -> None:
    result = build_index_text(title, source_name, anchor, content)
    assert result == expected
    assert result.endswith(content)


def test_content_kept_verbatim_when_no_context_survives() -> None:
    content = "  多空格   与制表\t保持原样  "
    assert build_index_text(None, "", "content", content) == content
