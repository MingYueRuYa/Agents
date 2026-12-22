from __future__ import annotations

import re

TIMESTAMP_PREFIX_RE = re.compile(r"^\[[^\]]+\]\s+")


def _strip_timestamp(line: str) -> str:
    return TIMESTAMP_PREFIX_RE.sub("", line.strip(), count=1)


def slice_latest_launch(lines: list[str], marker: str = "Launcher starting") -> list[str]:
    """只保留最后一次启动标记（含该行）之后的日志。"""
    # TODO: 倒序查找包含 marker 的行索引并返回切片；找不到则返回 list(lines)
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def collapse_repeats(lines: list[str]) -> list[str]:
    """合并去掉时间戳后连续相同的日志行，重复超过 1 次时追加 ' (xN)'。"""
    # TODO: 用 _strip_timestamp(line) 对比相邻行，将连续重复行折叠为 f"{first_line} (x{count})"
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
