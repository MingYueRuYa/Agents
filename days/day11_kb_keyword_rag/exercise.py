from __future__ import annotations

import re

TOKEN_RE = re.compile(r"[A-Za-z0-9_.:=\\/-]+|[\u4e00-\u9fff]{2,}")


def retrieve_kb(
    query: str, kb_entries: list[dict], top_k: int = 2
) -> list[dict]:
    """根据 query 对历史故障知识库打分并按相关度降序返回 top_k 条记录。"""
    # TODO:
    # 1. 提取 q_lower = query.lower() 与长度为 >= 2 的 q_tokens
    # 2. keywords 精准命中 +5.0 分；title + root_cause 命中 token +1.0 分
    # 3. 过滤 score <= 0，按 score 降序切片返回 [:top_k]
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
