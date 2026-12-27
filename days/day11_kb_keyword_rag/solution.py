from __future__ import annotations

import re

TOKEN_RE = re.compile(r"[A-Za-z0-9_.:=\\/-]+|[\u4e00-\u9fff]{2,}")


def retrieve_kb(
    query: str, kb_entries: list[dict], top_k: int = 2
) -> list[dict]:
    """根据 query 对历史故障知识库打分并按相关度降序返回 top_k 条记录。"""
    q_lower = query.lower()
    q_tokens = {tok for tok in TOKEN_RE.findall(q_lower) if len(tok) >= 2}
    scored: list[tuple[float, dict]] = []

    for entry in kb_entries:
        score = 0.0
        for kw in entry.get("keywords", []):
            if str(kw).lower() in q_lower:
                score += 5.0

        text = f"{entry.get('title', '')} {entry.get('root_cause', '')}".lower()
        for tok in q_tokens:
            if tok in text:
                score += 1.0

        if score > 0:
            scored.append((score, entry))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[: max(1, top_k)]]


if __name__ == "__main__":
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
