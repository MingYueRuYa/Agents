from __future__ import annotations

import re

TIMESTAMP_PREFIX_RE = re.compile(r"^\[[^\]]+\]\s+")


def _strip_timestamp(line: str) -> str:
    return TIMESTAMP_PREFIX_RE.sub("", line.strip(), count=1)


def slice_latest_launch(lines: list[str], marker: str = "Launcher starting") -> list[str]:
    """只保留最后一次启动标记（含该行）之后的日志。"""
    for idx in range(len(lines) - 1, -1, -1):
        if marker in lines[idx]:
            return list(lines[idx:])
    return list(lines)


def collapse_repeats(lines: list[str]) -> list[str]:
    """合并去掉时间戳后连续相同的日志行，重复超过 1 次时追加 ' (xN)'。"""
    non_empty = [line.strip() for line in lines if line.strip()]
    if not non_empty:
        return []

    collapsed: list[str] = []
    idx = 0
    total = len(non_empty)
    while idx < total:
        first_line = non_empty[idx]
        key = _strip_timestamp(first_line)
        end = idx + 1
        while end < total and _strip_timestamp(non_empty[end]) == key:
            end += 1
        count = end - idx
        if count > 1:
            collapsed.append(f"{first_line} (x{count})")
        else:
            collapsed.append(first_line)
        idx = end
    return collapsed
