"""索引文本构造：把文档身份与结构锚点并入检索输入，展示正文保持投影原文。"""

from __future__ import annotations


def build_index_text(title: str | None, source_name: str, anchor: str, content: str) -> str:
    """返回用于分词与 embedding 的索引文本：去重后的上下文换行连接正文。

    标题缺失时回退来源名；`content` 占位锚点没有检索语义；已在正文中逐字出现的
    上下文片段不重复拼接，避免人为抬升词频。正文原样保留在末尾。
    """
    context: list[str] = []
    for piece in (title or source_name, source_name, anchor):
        text = piece.strip()
        if not text or text == "content" or text in context or text in content:
            continue
        context.append(text)
    return "\n".join((*context, content))
