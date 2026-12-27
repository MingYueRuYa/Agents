from __future__ import annotations

import re
from dataclasses import dataclass, field

TIMESTAMP_PREFIX_RE = re.compile(r"^\[[^\]]+\]\s+")


def _strip_timestamp(line: str) -> str:
    return TIMESTAMP_PREFIX_RE.sub("", line.strip(), count=1)


def _is_error_line(line: str) -> bool:
    low = line.lower()
    return "[error]" in low or "[fatal]" in low


@dataclass
class _SessionBucket:
    lines: list[str] = field(default_factory=list)
    status: str = "OPEN"  # OPEN | CLOSED_CLEAN | CLOSED_ABORTED
    has_error: bool = False


def _update_flags(
    bucket: _SessionBucket,
    line: str,
    clean_end_marker: str,
    abort_end_marker: str,
) -> None:
    if _is_error_line(line):
        bucket.has_error = True
    if clean_end_marker and clean_end_marker in line:
        bucket.status = "CLOSED_CLEAN"
    elif abort_end_marker and abort_end_marker in line:
        bucket.status = "CLOSED_ABORTED"


def slice_latest_launch(
    lines: list[str],
    marker: str = "Launcher starting",
    clean_end_marker: str = "Launcher handoff finished cleanly",
    abort_end_marker: str = "Startup aborted",
) -> list[str]:
    """按特殊起止标志（如 enter main / leave main）顺序分桶切分会话，优先返回最近一次非正常完结会话。"""
    sessions: list[_SessionBucket] = []
    current: _SessionBucket | None = None

    for raw in lines:
        if not raw.strip():
            continue

        if marker in raw:
            bucket = _SessionBucket(lines=[raw])
            _update_flags(bucket, raw, clean_end_marker, abort_end_marker)
            sessions.append(bucket)
            current = bucket
            continue

        if current is None:
            current = _SessionBucket()
            sessions.append(current)

        if current.status == "OPEN":
            current.lines.append(raw)
            _update_flags(current, raw, clean_end_marker, abort_end_marker)
        elif _is_error_line(raw):
            current.lines.append(raw)
            current.has_error = True
            current.status = "CLOSED_ABORTED"

    if not sessions:
        return []

    for sess in reversed(sessions):
        if sess.status != "CLOSED_CLEAN" or sess.has_error:
            return list(sess.lines)
    return list(sessions[-1].lines)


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


if __name__ == "__main__":
    from pathlib import Path

    log_file = Path(__file__).resolve().parent.parent.parent / "sample_logs" / "games.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        raw_lines = f.readlines()

    session_lines = slice_latest_launch(
        raw_lines,
        marker="enter main",
        clean_end_marker="leave main",
    )
    digest_lines = collapse_repeats(session_lines)
    print(f"=== Day 03 端到端流水线 ({log_file.name}): {len(raw_lines)} 行 -> 切分 {len(session_lines)} 行 -> 折叠 {len(digest_lines)} 行 ===")
    for idx, ln in enumerate(digest_lines, 1):
        print(f"  {idx:02d} | {ln}")
