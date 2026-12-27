from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

TIMESTAMP_PREFIX_RE = re.compile(r"^\[[^\]]+\]\s+")
PID_RE = re.compile(r"\[thread\s+(\d+)\]")


def _strip_timestamp(line: str) -> str:
    return TIMESTAMP_PREFIX_RE.sub("", line.strip(), count=1)


def _extract_pid(line: str) -> str:
    match = PID_RE.search(line)
    return match.group(1) if match else ""


@dataclass
class _SessionBucket:
    """单次启动会话的状态机分桶（Session Lifecycle State Machine Bucket）。"""

    lines: list[str] = field(default_factory=list)
    status: str = "OPEN"  # OPEN | CLOSED_CLEAN | CLOSED_ABORTED
    has_error: bool = False

def _update_flags(
    bucket: _SessionBucket,
    line: str,
    clean_end_marker: str,
    abort_end_marker: str,
) -> None:
    if "[ERROR]" in line or "[FATAL]" in line:
        bucket.has_error = True

    if clean_end_marker and clean_end_marker in line:
        bucket.status = "CLOSED_CLEAN"

    if abort_end_marker and abort_end_marker in line:
        bucket.status = "CLOSED_ABORTED"

def _is_error_line(line: str) -> bool:
    low = line.lower()
    return "[error]" in low or "[fatal]" in low


def slice_latest_launch(
    lines: Iterable[str],
    marker: str = "enter main",
    clean_end_marker: str = "leave main nRet:",
    abort_end_marker: str = "Startup aborted",
) -> list[str]:
    # 声明变量
    sessions: list[_SessionBucket] = []
    current: _SessionBucket | None = None
    # 循环数据
    # 根据PID找到session，在session中填充数据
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
            return list[sess.lines]
    return list[sessions[:-1].lines]

def collapse_repeats(lines: list[str]) -> list[str]:
    """保因果序去重（Order-Preserving Deduplication）：合并去掉时间戳后连续紧邻相同的日志行，重复超过 1 次时追加 ' (xN)'。

    相似概念辨析：
    - vs 全局无序去重（Global Deduplication, 如 set()）：会打乱顺序并合并跨阶段重复，破坏因果序。
    - vs 无损游程编码（Lossless RLE）：本函数剥离了中间时间戳，属有损时间摘要（Lossy Summary）。
    """
    # TODO: 用 _strip_timestamp(line) 对比相邻行，将连续重复行折叠为 f"{first_line} (x{count})"
    non_empty = [ line.strip() for line in lines if line.strip()]
    if not non_empty:
        return []
    collapsed: list[str] = []

    idx = 0
    total = len(non_empty)
    while idx < total:
        first_line = non_empty[idx]
        key = _strip_timestamp(first_line)
        end = idx+1
        while end < total and _strip_timestamp(non_empty[end]) == key:
            end += 1
        count = end-idx
        if count > 1:
            collapsed.append(f"{first_line} (x{count})")
        else:
            collapsed.append(first_line)
        idx = end
    return collapsed

if __name__ == "__main__":
    # 端到端数据流：磁盘文件 -> slice_latest_launch (切出目标会话) -> collapse_repeats (折叠刷屏)
    from pathlib import Path

    log_file = Path(__file__).resolve().parent.parent.parent / "sample_logs" / "games.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        raw_lines = (line for line in f)  # () 生成器表达式：按行惰性迭代，必须在 with 关闭文件前消费
        session_lines = slice_latest_launch(raw_lines)

    digest_lines = collapse_repeats(session_lines)
    print(f"=== Day 03 端到端流水线 ({log_file.name}): 流式迭代 -> 切分 {len(session_lines)} 行 -> 折叠 {len(digest_lines)} 行 ===")
    for idx, ln in enumerate(digest_lines, 1):
        print(f"  {idx:02d} | {ln}")
