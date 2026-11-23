#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "fpdf2>=2.7",
#   "python-pptx>=1.0",
#   "openpyxl>=3.1",
# ]
# ///
"""生成 benchmarks/corpus 下的最小真实语料（PDF/DOCX/PPTX/XLSX 各一）。

内容刻意覆盖 golden set v0 的六类场景：中文术语、英文/数字型号、跨结构块、
同义表达、空结果反例与多来源混合召回。只在重生成语料时手动运行：

    uv run benchmarks/corpus/create_corpus.py

依赖：脚本头内联声明 fpdf2/python-pptx/openpyxl（uv 自动装入隔离环境），
DOCX 由外部 pandoc 进程生成。PDF 用 fpdf2 生成规范单字节字体文档——
手工裸写 PDF 会被 docling 的版面模型宽容降级，页边界不可靠。
"""

from __future__ import annotations

from pathlib import Path

CORPUS_DIR = Path(__file__).resolve().parent


def build_pdf(path: Path) -> None:
    """两页真实 PDF：页 1 讲 RAG/bge-m3，页 2 讲 RTX-4090 选型。"""
    from fpdf import FPDF

    pages = [
        "Quarterly Technology Report. Retrieval-Augmented Generation, RAG, "
        "architecture overview. The hybrid retrieval pipeline combines BM25 "
        "keyword search with dense vector embeddings from BAAI/bge-m3.",
        "Model selection. The team standardised on NVIDIA RTX-4090 GPUs with "
        "128GB memory for local inference benchmarks.",
    ]
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=16)
    for text in pages:
        pdf.add_page()
        pdf.set_font("Helvetica", size=12)
        pdf.multi_cell(0, 8, text)
    pdf.output(str(path))


def build_pptx(path: Path) -> None:
    from pptx import Presentation
    from pptx.util import Inches

    slides = [
        ("四库产品规划", "本地优先的个人知识库，覆盖万能摄取、检索与自然语言问答。"),
        ("混合召回策略", "BM25 全文检索与向量召回双路融合，bge-reranker 重排提升精度。"),
        ("上线节奏", "Phase 2 检索纵切面交付 golden set 基线，随后进入图谱阶段。"),
    ]
    presentation = Presentation()
    blank = presentation.slide_layouts[6]
    for title, body in slides:
        slide = presentation.slides.add_slide(blank)
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(8.0), Inches(1.2))
        title_box.text_frame.text = title
        body_box = slide.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(8.0), Inches(3.0))
        body_box.text_frame.text = body
    presentation.save(str(path))


def build_xlsx(path: Path) -> None:
    from openpyxl import Workbook

    workbook = Workbook()
    budget = workbook.active
    budget.title = "预算"
    budget.append(["项目", "型号", "数量", "金额"])
    budget.append(["显卡", "RTX-4090", 2, 31984])
    budget.append(["内存", "128GB DDR5", 4, 8192])
    budget.append(["存储", "NVMe 4TB", 2, 3596])
    staffing = workbook.create_sheet("人力")
    staffing.append(["角色", "人数", "周期"])
    staffing.append(["算法工程师", 2, "6个月"])
    staffing.append(["数据标注", 3, "2个月"])
    workbook.save(str(path))


def _write_docx_from_markdown(markdown: str, path: Path) -> None:
    import subprocess
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as handle:
        handle.write(markdown)
        temp_name = handle.name
    try:
        # pandoc 为固定命令，参数是本脚本生成的临时文件；不启用 shell。
        subprocess.run(  # noqa: S603
            ["pandoc", temp_name, "-o", str(path)],  # noqa: S607
            check=True,
            capture_output=True,
            encoding="utf-8",
        )
    finally:
        Path(temp_name).unlink(missing_ok=True)


def build_docx(path: Path) -> None:
    markdown = (
        "# 知识库工程笔记\n\n"
        "## 知识图谱构建方法\n\n"
        "实体抽取与关系抽取完成后进行社区发现，图谱数据落盘为 parquet，"
        "支持按 source_hash 全量重建。\n\n"
        "## 问答系统评测\n\n"
        "检索质量使用 Recall@5 与 MRR@10 指标衡量，golden set 回归是合入门禁。\n"
    )
    _write_docx_from_markdown(markdown, path)


def build_context_probe_xlsx(path: Path) -> None:
    """索引文本判别语料：文件名与工作表名都不在单元格正文中出现。"""
    from openpyxl import Workbook

    workbook = Workbook()
    first = workbook.active
    first.title = "H4"
    first.append(["设备", "工位", "温度", "状态"])
    first.append(["冷却泵", "东区", "42摄氏度", "正常"])
    first.append(["换热器", "西区", "48摄氏度", "检修"])
    second = workbook.create_sheet("W9")
    second.append(["部件", "库存", "补货周期"])
    second.append(["轴承", "36", "4周"])
    second.append(["密封圈", "120", "8周"])
    workbook.save(str(path))


def build_context_probe_docx(path: Path) -> None:
    """索引文本判别语料：标题与章节锚点都不在正文块中复述。"""
    markdown = (
        "# MX-77\n\n"
        "## Q-31b\n\n"
        "首批样机通过环境测试后进入小批量试用，问题闭环由质量小组跟踪。\n\n"
        "## R-8c\n\n"
        "外箱标注批次号，随附纸质清单。\n"
    )
    _write_docx_from_markdown(markdown, path)


def build_inspection_log_docx(path: Path) -> None:
    """判别题的干扰语料：各区块复述同一运维术语，正文不出现判别代号。"""
    sections = [
        ("一车间", "一号线的泵组本月巡检记录共 18 次，异常 2 项，均已闭环。"),
        ("二车间", "二号线的阀门巡检记录由班组签字确认，缺项须在三个工作日内补录。"),
        ("三车间", "三号线的管道巡检记录拍照留档，照片编号与台账逐条对应。"),
        ("四车间", "四号线的风机巡检记录按月汇总，振动超标条目单独标注。"),
        ("五车间", "五号线的配电柜巡检记录显示温升平稳，无越限告警。"),
        ("六车间", "六号线的传送带巡检记录包含张紧度与跑偏量两项测量。"),
        ("七车间", "七号线的液压站巡检记录发现一处渗漏，已更换密封件。"),
        ("八车间", "八号线的空压机巡检记录每班填写，压力波动在允许范围内。"),
        ("九车间", "九号线的除尘器巡检记录与环保台账同步更新。"),
        ("十车间", "十号线的冷却塔巡检记录含补水率与水质两项指标。"),
    ]
    lines = ["# 巡检记录汇编", ""]
    for heading, body in sections:
        lines.extend([f"## {heading}", "", body, ""])
    _write_docx_from_markdown("\n".join(lines), path)


def main() -> None:
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    build_pdf(CORPUS_DIR / "demo-report.pdf")
    build_pptx(CORPUS_DIR / "demo-slides.pptx")
    build_xlsx(CORPUS_DIR / "demo-budget.xlsx")
    build_docx(CORPUS_DIR / "demo-notes.docx")
    build_context_probe_xlsx(CORPUS_DIR / "qx7r-k3.xlsx")
    build_context_probe_docx(CORPUS_DIR / "memo-9k.docx")
    build_inspection_log_docx(CORPUS_DIR / "ops-log.docx")
    for item in sorted(CORPUS_DIR.iterdir()):
        print(item.name)


if __name__ == "__main__":
    main()
