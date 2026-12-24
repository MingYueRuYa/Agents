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
    """结构化输出解析（Contract-Complete Structured Parsing）：从模型文本提取 JSON 并校验为 SimpleReport，失败抛 ValueError。

    相似概念辨析：
    - vs 仅语法校验（Syntax-Only Parsing）：放行空字符串字段或顶层 list；本函数要求顶层 dict 且必填字段非空。
    - vs 受限解码（Constrained Decoding）：推理引擎侧用 FSM 限制合法 Token；本函数为应用层兜底校验。
    """
    # TODO:
    # 1. 若匹配 JSON_FENCE_RE，取 group(1)；否则截取第一个 '{' 到最后一个 '}' 之间文本
    # 2. json.loads(...) 解析（失败抛 ValueError）
    # 3. 校验 summary 与 source_file 非空，构造 SimpleReport（confidence 默认 '中'）
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
