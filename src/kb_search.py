from __future__ import annotations

import json
import re
from pathlib import Path

TOKEN_RE = re.compile(r"[A-Za-z0-9_.:=\\/-]+|[\u4e00-\u9fff]{2,}")


class KnowledgeBase:
    """Lightweight searchable repository of historical environment & runtime issues."""

    def __init__(self, kb_path: str | Path) -> None:
        self.kb_path = Path(kb_path)
        if not self.kb_path.is_file():
            raise FileNotFoundError(f"知识库文件不存在: {self.kb_path}")
        self.entries: list[dict] = json.loads(
            self.kb_path.read_text(encoding="utf-8", errors="replace")
        )

    def search_known_issues(self, query: str, top_k: int = 3) -> list[dict]:
        """Rank KB entries using keyword overlap and substring matching."""
        if not query or not query.strip():
            return []

        q_lower = query.lower()
        q_tokens = {tok.lower() for tok in TOKEN_RE.findall(query) if len(tok) >= 2}
        scored: list[tuple[float, dict]] = []

        for entry in self.entries:
            score = 0.0
            keywords = [str(k).lower() for k in entry.get("keywords", [])]
            for kw in keywords:
                if kw in q_lower:
                    score += 5.0
                elif any(tok in kw or kw in tok for tok in q_tokens):
                    score += 2.5

            haystack = " ".join(
                [
                    str(entry.get("title", "")),
                    " ".join(entry.get("symptoms", [])),
                    str(entry.get("root_cause", "")),
                    str(entry.get("resolution", "")),
                ]
            ).lower()

            for tok in q_tokens:
                if tok in haystack:
                    score += 1.0

            if score > 0:
                scored.append((score, {**entry, "score": round(score, 2)}))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[: max(1, top_k)]]
