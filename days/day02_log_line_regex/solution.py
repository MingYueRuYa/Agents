from __future__ import annotations

import re
from dataclasses import dataclass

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
    cleaned = raw_line.rstrip("\r\n")
    match = LOG_PATTERN.match(cleaned)
    if not match:
        return ParsedLog(
            line_no=line_no,
            pid="",
            level="RAW",
            tag="",
            message=cleaned.strip(),
        )
    return ParsedLog(
        line_no=line_no,
        pid=match.group("pid"),
        level=match.group("level"),
        tag=match.group("tag"),
        message=match.group("msg"),
    )
