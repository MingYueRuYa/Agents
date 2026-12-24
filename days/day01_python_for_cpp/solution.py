from __future__ import annotations

from collections.abc import Iterable, Iterator


def count_log_levels(lines: list[str]) -> dict[str, int]:
    """统计日志列表中 INFO / WARN / ERROR 三个级别的行数（Explicit for Loop）。"""
    counts = {"INFO": 0, "WARN": 0, "ERROR": 0}
    for line in lines:
        if not line.strip():
            continue
        for level in counts:
            if f"[{level}]" in line:
                counts[level] += 1
                break
    return counts


def extract_error_messages(lines: list[str]) -> list[str]:
    """提取所有包含 '[ERROR]' 的日志行并去空白（List Comprehension，eager，可反复遍历）。"""
    return [line.strip() for line in lines if "[ERROR]" in line]


def iter_error_messages(lines: Iterable[str]) -> Iterator[str]:
    """惰性产出包含 '[ERROR]' 且去空白的日志行（Generator Expression，lazy，仅可遍历一次）。"""
    return (line.strip() for line in lines if "[ERROR]" in line)
