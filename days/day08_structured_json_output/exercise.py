from __future__ import annotations

import json
import re
from dataclasses import dataclass

JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


@dataclass
class SimpleReport:
    summary: str
    category: str
    source_file: str
    confidence: str = "中"


def parse_llm_report(raw_text: str) -> SimpleReport:
    """从模型原始文本中提取 JSON 并校验为 SimpleReport。解析或校验失败抛 ValueError。"""
    # TODO:
    # 1. 若匹配 JSON_FENCE_RE，取 group(1)；否则截取第一个 '{' 到最后一个 '}' 之间文本
    # 2. json.loads(...) 解析（失败抛 ValueError）
    # 3. 校验 summary 与 source_file 非空，构造 SimpleReport（confidence 默认 '中'）
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
