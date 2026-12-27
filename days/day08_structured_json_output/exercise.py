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


if __name__ == "__main__":
    # 端到端数据流：读取磁盘报错日志 -> 模拟大模型输出带 CoT 前言与 ```json 围栏的回复 -> parse_llm_report 提取强类型结构体
    from pathlib import Path

    log_file = Path(__file__).resolve().parent.parent.parent / "sample_logs" / "case1_access_denied.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        first_err = next((ln.strip() for ln in f if "[ERROR]" in ln), "")

    simulated_llm_output = (
        f"根据日志报错 `{first_err}`，先做如下推理：\n"
        "```json\n"
        '{"summary": "CreateProcessW 权限拒绝 (win32_err=5)", "category": "权限或安全软件拦截", "source_file": "src/game_launcher.cpp"}\n'
        "```\n"
        "请提示玩家检查杀软隔离区。"
    )
    report = parse_llm_report(simulated_llm_output)
    print(f"=== Day 08 端到端结构化提取 ({log_file.name}) ===")
    print("  解析得到的强类型报告:", report)
