from __future__ import annotations

import re

TOKEN_RE = re.compile(r"[A-Za-z0-9_.:=\\/-]+|[\u4e00-\u9fff]{2,}")


def retrieve_kb(
    query: str, kb_entries: list[dict], top_k: int = 2
) -> list[dict]:
    """轻量 RAG（Retrieval-Augmented Generation）之精确符号加权检索（Lexical / Keyword Retrieval）。

    相似概念辨析：
    - vs 稠密向量语义检索（Dense Vector Search）：Embedding 擅长口语同义，但易串近似错误码（如 0x887A0004 vs 0x887A0005）。
    - vs 混合检索（Hybrid Search）：工业界常将 BM25 词法与向量检索用 RRF 融合再重排（Rerank）。
    """
    # TODO:
    # 1. 提取 q_lower = query.lower() 与长度为 >= 2 的 q_tokens
    # 2. keywords 精准命中 +5.0 分；title + root_cause 命中 token +1.0 分
    # 3. 过滤 score <= 0，按 score 降序切片返回 [:top_k]
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


if __name__ == "__main__":
    # 端到端数据流：读取磁盘报错日志提取首条 ERROR + 加载磁盘 known_issues.json -> retrieve_kb 召回运维修复方案
    import json
    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent.parent
    log_file = project_root / "sample_logs" / "case4_dxgi_unsupported.log"
    kb_file = project_root / "knowledge_base" / "known_issues.json"

    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        err_query = next((ln.strip() for ln in f if "[ERROR]" in ln), "")
    with kb_file.open("r", encoding="utf-8") as f:
        kb_entries = json.load(f)

    hits = retrieve_kb(err_query, kb_entries, top_k=2)
    print(f"=== Day 11 端到端 RAG 检索 ({log_file.name} -> {kb_file.name}) ===")
    print(f"  查询日志: {err_query}")
    for h in hits:
        print(f"  -> 命中 [{h['id']}] {h['title']} | 建议: {h['resolution']}")
