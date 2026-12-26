"""与具体业务域无关的纯文本处理助手。"""

from __future__ import annotations


def strip_code_fence(content: str) -> str:
    """剥掉部分模型附带的 Markdown 代码围栏（多行与单行形态），其余原样保留。"""
    text = content.strip()
    if text.startswith("```"):
        first_newline = text.find("\n")
        if first_newline != -1:
            text = text[first_newline + 1 :]
        else:
            # 单行形态：```json {...}``` 整行无换行，语言标签一并剥掉
            text = text[3:].lstrip()
            head, sep, rest = text.partition(" ")
            if sep and head.isalnum():
                text = rest
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()
