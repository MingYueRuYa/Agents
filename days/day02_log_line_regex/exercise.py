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
    """将单行日志解析为强类型数据类 ParsedLog（Dataclass + Named Capturing Group）。

    不匹配标准格式时采用防御性结构化解析（Defensive Structured Parsing），降级为 level='RAW' 保留原文。
    相似概念辨析：
    - vs 脆弱解析（Fragile Happy-Path Parsing）：遇脏行直接抛异常中断。
    - vs 静默丢弃（Silent Drop Parsing）：遇脏行 return None 吞掉关键崩溃栈。
    - 注意：@dataclass 的类型注解（Type Hints）在运行期不校验（强校验须用 Pydantic）。
    """
    # TODO: 使用 LOG_PATTERN.match(raw_line.rstrip("\r\n")) 解析并处理兜底分支
    # raise NotImplementedError("请打开 exercise.py 完成今日练习")
    cleaned = raw_line.rstrip("\r\n")
    match = LOG_PATTERN.match(cleaned)
    if not match:
        return ParsedLog(line_no=line_no, pid="", level="RAW", tag="", message=cleaned.strip())
    return ParsedLog(line_no=line_no, pid=match.group("pid"), level=match.group("level"), tag=match.group("tag"), message=match.group("msg"))


if __name__ == "__main__":
    # 直接运行 `python days/day02_log_line_regex/exercise.py`：体验 Day 01 流式生成器 + Day 02 结构体解析串联！
    from pathlib import Path

    log_file = Path(__file__).resolve().parent.parent.parent / "sample_logs" / "case1_access_denied.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        # 1. 圆括号 (...) 生成器：边读磁盘边按行转成 ParsedLog 结构体流（不一次性拷贝全文列表）
        parsed_stream = (parse_single_line(no, line)  for no, line in enumerate(f,start=1) if line.strip())
        # 2. 方括号 [...] 列表推导式：必须在 with 块关文件前，把少量 ERROR 结构体收集进内存列表供下游反复使用
        error_records = [rec for rec in parsed_stream if rec.level == "ERROR"]

    print(f"=== Day 02 端到端流式解析 ({log_file.name}) -> 共提取 {len(error_records)} 条 ERROR 结构体 ===")
    for rec in error_records:
        print(f"  L{rec.line_no:04d} | PID={rec.pid} | tag={rec.tag} | msg={rec.message}")
