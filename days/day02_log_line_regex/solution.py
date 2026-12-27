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


if __name__ == "__main__":
    from pathlib import Path

    log_file = Path(__file__).resolve().parent.parent.parent / "sample_logs" / "case1_access_denied.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        parsed_stream = (parse_single_line(no, line) for no, line in enumerate(f, start=1) if line.strip())
        error_records = [rec for rec in parsed_stream if rec.level == "ERROR"]

    print(f"=== Day 02 端到端流式解析 ({log_file.name}) -> 共提取 {len(error_records)} 条 ERROR 结构体 ===")
    for rec in error_records:
        print(f"  L{rec.line_no:04d} | PID={rec.pid} | tag={rec.tag} | msg={rec.message}")
