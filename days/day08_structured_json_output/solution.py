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
    text = raw_text.strip()
    fence = JSON_FENCE_RE.search(text)
    if fence:
        candidate = fence.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("回复中未包含 JSON 对象")
        candidate = text[start : end + 1]

    try:
        data = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON 格式非法: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("JSON 顶层必须是对象")

    summary = str(data.get("summary", "")).strip()
    source_file = str(data.get("source_file", "")).strip()
    if not summary or not source_file:
        raise ValueError("缺少必需字段 summary 或 source_file")

    category = str(data.get("category") or "未知").strip()
    confidence = str(data.get("confidence") or "中").strip()
    return SimpleReport(
        summary=summary,
        category=category,
        source_file=source_file,
        confidence=confidence,
    )


if __name__ == "__main__":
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
