from __future__ import annotations

import re

TIMESTAMP_PREFIX_RE = re.compile(r"^\[[^\]]+\]\s+")


def _strip_timestamp(line: str) -> str:
    return TIMESTAMP_PREFIX_RE.sub("", line.strip(), count=1)


def slice_latest_launch(lines: list[str], marker: str = "Launcher starting") -> list[str]:
    """会话切分（Session Slicing）：只保留最后一次启动标记（含该行）之后的日志。

    相似概念辨析：
    - vs 固定末尾截断（Tail Truncation, 如 lines[-5:]）：会砍掉本次启动初的配置与渲染参数。
    """
    # TODO: 倒序查找包含 marker 的行索引并返回切片；找不到则返回 list(lines)
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def collapse_repeats(lines: list[str]) -> list[str]:
    """保因果序去重（Order-Preserving Deduplication）：合并去掉时间戳后连续紧邻相同的日志行，重复超过 1 次时追加 ' (xN)'。

    相似概念辨析：
    - vs 全局无序去重（Global Deduplication, 如 set()）：会打乱顺序并合并跨阶段重复，破坏因果序。
    - vs 无损游程编码（Lossless RLE）：本函数剥离了中间时间戳，属有损时间摘要（Lossy Summary）。
    """
    # TODO: 用 _strip_timestamp(line) 对比相邻行，将连续重复行折叠为 f"{first_line} (x{count})"
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
