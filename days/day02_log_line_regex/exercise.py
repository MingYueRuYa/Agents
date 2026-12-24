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
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
