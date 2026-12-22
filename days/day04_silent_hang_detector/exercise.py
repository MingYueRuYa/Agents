from __future__ import annotations

from dataclasses import dataclass


@dataclass
class IncidentDigest:
    has_error: bool
    is_silent_hang: bool
    anchor_line: str
    tail_lines: list[str]


def detect_incident(session_lines: list[str], tail_n: int = 4) -> IncidentDigest:
    """区分显式报错、无报错静默卡死、以及正常结束三种状态，并提取锚点日志。"""
    # TODO: 过滤空行，处理 ERROR 优先分支与无 ERROR 静默卡死分支
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
