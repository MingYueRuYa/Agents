from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field

JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


@dataclass
class EvidenceItem:
    """Single link in the log -> C++ source evidence chain."""

    log_line: int | None
    log_excerpt: str
    source_file: str
    source_line: int | None
    analysis: str


@dataclass
class DiagnosisReport:
    """Structured root-cause diagnosis output."""

    summary: str
    root_cause: str
    category: str
    confidence: str
    evidence_chain: list[EvidenceItem] = field(default_factory=list)
    suggested_fixes: list[str] = field(default_factory=list)
    follow_up_questions: list[str] = field(default_factory=list)
    matched_kb_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _extract_json_object(raw_text: str) -> dict:
    text = raw_text.strip()
    fence = JSON_FENCE_RE.search(text)
    if fence:
        text = fence.group(1).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    raise ValueError("无法从模型输出中解析出合法的 DiagnosisReport JSON 对象。")


def parse_report_json(raw_text: str) -> DiagnosisReport:
    """Parse and validate LLM output into a DiagnosisReport."""
    try:
        data = _extract_json_object(raw_text)
    except ValueError:
        return DiagnosisReport(
            summary="模型未返回标准 JSON，以下为原始诊断内容。",
            root_cause=raw_text.strip() or "未知原因",
            category="未知",
            confidence="低",
            suggested_fixes=["请检查模型提示词或启用支持 JSON/Function Calling 的模型。"],
        )

    evidence_items: list[EvidenceItem] = []
    for item in data.get("evidence_chain", []) or []:
        if not isinstance(item, dict):
            continue
        raw_log_line = item.get("log_line")
        raw_src_line = item.get("source_line")
        evidence_items.append(
            EvidenceItem(
                log_line=int(raw_log_line) if isinstance(raw_log_line, int) else None,
                log_excerpt=str(item.get("log_excerpt", "")),
                source_file=str(item.get("source_file", "")),
                source_line=int(raw_src_line) if isinstance(raw_src_line, int) else None,
                analysis=str(item.get("analysis", "")),
            )
        )

    return DiagnosisReport(
        summary=str(data.get("summary", "未提供诊断摘要")),
        root_cause=str(data.get("root_cause", "未明确根因")),
        category=str(data.get("category", "程序逻辑/环境异常")),
        confidence=str(data.get("confidence", "中")),
        evidence_chain=evidence_items,
        suggested_fixes=[str(x) for x in (data.get("suggested_fixes") or [])],
        follow_up_questions=[str(x) for x in (data.get("follow_up_questions") or [])],
        matched_kb_ids=[str(x) for x in (data.get("matched_kb_ids") or [])],
    )


def render_report_markdown(
    report: DiagnosisReport, trace: list[dict] | None = None
) -> str:
    """Format DiagnosisReport into readable Markdown for terminal or file output."""
    lines: list[str] = [
        "# 故障根因诊断报告",
        "",
        f"- **一句话结论**: {report.summary}",
        f"- **归因分类**: {report.category}",
        f"- **置信度**: {report.confidence}",
        f"- **命中知识库**: {', '.join(report.matched_kb_ids) if report.matched_kb_ids else '无'}",
        "",
        "## 详细根因分析",
        report.root_cause,
        "",
        "## 证据链（日志 -> C++ 源码）",
    ]

    if report.evidence_chain:
        for idx, ev in enumerate(report.evidence_chain, start=1):
            log_loc = f"L{ev.log_line}" if ev.log_line is not None else "未知行"
            src_loc = (
                f"{ev.source_file}:{ev.source_line}"
                if ev.source_line is not None
                else (ev.source_file or "未定位源码")
            )
            lines.append(f"{idx}. **日志 {log_loc}** -> **源码 `{src_loc}`**")
            if ev.log_excerpt:
                lines.append(f"   - 日志内容: `{ev.log_excerpt}`")
            if ev.analysis:
                lines.append(f"   - 代码分析: {ev.analysis}")
    else:
        lines.append("1. 暂无具体源码行证据。")

    lines.append("")
    lines.append("## 修复与排查建议")
    if report.suggested_fixes:
        for idx, fix in enumerate(report.suggested_fixes, start=1):
            lines.append(f"{idx}. {fix}")
    else:
        lines.append("1. 暂无具体修复建议。")

    if report.follow_up_questions:
        lines.append("")
        lines.append("## 需向用户补充确认的问题")
        for idx, q in enumerate(report.follow_up_questions, start=1):
            lines.append(f"{idx}. {q}")

    if trace:
        lines.append("")
        lines.append("## Agent 工具调用轨迹")
        for step in trace:
            lines.append(
                f"- Step {step.get('step')}: `{step.get('tool')}`"
                f"({step.get('args_preview', '')}) -> {step.get('result_summary', '')}"
            )

    return "\n".join(lines)
