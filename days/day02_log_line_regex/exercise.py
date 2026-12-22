from __future__ import annotations

import re
from dataclasses import dataclass

# 提示：可使用这个正则，也可以自己完善
LOG_PATTERN = re.compile(
    r"^\[(?P<ts>[^\]]+)\]\s+\[PID:(?P<pid>\d+)\]\s+\[(?P<level>[A-Z]+)\]\s+\[(?P<tag>[^\]]+)\]\s+(?P<msg>.*)$"
)


@dataclass
class ParsedLog:
    line_no: int
    pid: str
    level: str
    tag: str
    message: str


def parse_single_line(line_no: int, raw_line: str) -> ParsedLog:
    """将单行日志解析为 ParsedLog；不匹配标准格式时返回 level='RAW' 的兜底对象。"""
    # TODO: 使用 LOG_PATTERN.match(raw_line.rstrip("\r\n")) 解析并处理兜底分支
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
