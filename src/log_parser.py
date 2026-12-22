from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

LOG_LINE_RE = re.compile(
    r"^\[(?P<ts>[^\]]+)\]\s+\[PID:(?P<pid>\d+)\]\s+\[(?P<level>[A-Z]+)\]\s+\[(?P<tag>[^\]]+)\]\s+(?P<msg>.*)$"
)

MILESTONE_KEYWORDS = (
    "Launcher starting",
    "Config loaded",
    "Patch verification",
    "Probing DX11",
    "DX11 render probe",
    "AntiCheat",
    "Launching game",
    "Startup aborted",
    "handoff finished",
)


@dataclass(frozen=True)
class LogRecord:
    """Single parsed line from a runtime log file."""

    line_no: int
    raw: str
    timestamp: str = ""
    pid: str = ""
    level: str = "INFO"
    tag: str = ""
    message: str = ""

    @property
    def dedup_key(self) -> tuple[str, str, str]:
        return (self.level, self.tag, self.message or self.raw)

    def format_short(self) -> str:
        if self.tag:
            return f"L{self.line_no:04d} [{self.level}] [{self.tag}] {self.message}"
        return f"L{self.line_no:04d} {self.raw}"


@dataclass
class LogSummary:
    """Deterministic, token-efficient summary of the latest launch session."""

    log_path: str
    total_lines: int
    session_count: int
    skipped_old_lines: int
    latest_pid: str | None
    has_errors: bool
    error_records: list[LogRecord] = field(default_factory=list)
    warn_records: list[LogRecord] = field(default_factory=list)
    error_contexts: list[str] = field(default_factory=list)
    collapsed_timeline: list[str] = field(default_factory=list)
    tail_records: list[LogRecord] = field(default_factory=list)
    last_normal_log: dict[str, str | int] | None = None

    def format_for_llm(self) -> str:
        sections: list[str] = [
            f"日志文件: {self.log_path}",
            (
                f"总行数: {self.total_lines} | 检测到启动会话数: {self.session_count} | "
                f"已过滤旧会话行数: {self.skipped_old_lines} | 最近一次启动 PID: {self.latest_pid or '未知'}"
            ),
            f"是否存在 ERROR/FATAL: {'是 (' + str(len(self.error_records)) + ' 条)' if self.has_errors else '否 (0 条错误 —— 请重点排查最后一条正常日志是否卡死!)'}",
        ]

        if self.error_contexts:
            sections.append("=== ERROR 上下文（含前后行号）===")
            sections.extend(self.error_contexts)

        sections.append("=== 最近一次启动去重时间线 ===")
        sections.extend(self.collapsed_timeline or ["(无记录)"])

        sections.append("=== 最近一次启动末尾日志 (Tail) ===")
        sections.extend(rec.format_short() for rec in self.tail_records)

        if not self.has_errors and self.last_normal_log:
            sections.append(
                "=== 静默卡死提示 ===\n"
                f"最后一条日志停在 L{self.last_normal_log['line_no']:04d}: "
                f"[{self.last_normal_log['tag']}] {self.last_normal_log['message']}"
            )

        return "\n".join(sections)


def _parse_line(line_no: int, raw_line: str) -> LogRecord:
    raw = raw_line.rstrip("\r\n")
    match = LOG_LINE_RE.match(raw)
    if not match:
        return LogRecord(line_no=line_no, raw=raw, message=raw)
    return LogRecord(
        line_no=line_no,
        raw=raw,
        timestamp=match.group("ts"),
        pid=match.group("pid"),
        level=match.group("level").upper(),
        tag=match.group("tag"),
        message=match.group("msg"),
    )


def _slice_latest_session(records: list[LogRecord]) -> tuple[list[LogRecord], int]:
    """Slice to the most recent launch session using startup marker or PID changes."""
    if not records:
        return [], 0

    start_indices = [
        idx for idx, rec in enumerate(records) if "Launcher starting" in rec.message
    ]
    if start_indices:
        return records[start_indices[-1] :], len(start_indices)

    pid_changes = 1
    last_start_idx = 0
    prev_pid = records[0].pid
    for idx, rec in enumerate(records[1:], start=1):
        if rec.pid and prev_pid and rec.pid != prev_pid:
            pid_changes += 1
            last_start_idx = idx
            prev_pid = rec.pid
        elif rec.pid and not prev_pid:
            prev_pid = rec.pid

    return records[last_start_idx:], pid_changes


def _collapse_repeats(records: list[LogRecord]) -> list[str]:
    """Collapse consecutive identical log messages (ignoring timestamps)."""
    collapsed: list[str] = []
    idx = 0
    total = len(records)
    while idx < total:
        cur = records[idx]
        end = idx + 1
        while end < total and records[end].dedup_key == cur.dedup_key:
            end += 1
        repeat_count = end - idx
        if repeat_count > 1:
            last_rec = records[end - 1]
            collapsed.append(
                f"{cur.format_short()} ... (连续重复 {repeat_count} 次, "
                f"行范围 L{cur.line_no:04d}-L{last_rec.line_no:04d})"
            )
        else:
            collapsed.append(cur.format_short())
        idx = end
    return collapsed


def _extract_error_contexts(
    session_records: list[LogRecord], context_radius: int
) -> tuple[list[LogRecord], list[LogRecord], list[str]]:
    error_records: list[LogRecord] = []
    warn_records: list[LogRecord] = []
    contexts: list[str] = []
    seen_warn_keys: set[tuple[str, str, str]] = set()
    included_indices: set[int] = set()

    for idx, rec in enumerate(session_records):
        if rec.level in ("ERROR", "FATAL"):
            error_records.append(rec)
            start = max(0, idx - context_radius)
            end = min(len(session_records), idx + context_radius + 1)
            block_lines: list[str] = []
            for ctx_idx in range(start, end):
                if ctx_idx in included_indices:
                    continue
                included_indices.add(ctx_idx)
                marker = ">> " if ctx_idx == idx else "   "
                block_lines.append(f"{marker}{session_records[ctx_idx].format_short()}")
            if block_lines:
                contexts.append("\n".join(block_lines))
        elif rec.level == "WARN":
            if rec.dedup_key not in seen_warn_keys:
                seen_warn_keys.add(rec.dedup_key)
                warn_records.append(rec)

    return error_records, warn_records, contexts


def analyze_log_file(
    log_path: str | Path, tail_lines: int = 40, context_radius: int = 2
) -> LogSummary:
    """Parse and summarize a log file deterministically with zero LLM token usage."""
    path = Path(log_path)
    if not path.is_file():
        raise FileNotFoundError(f"日志文件不存在: {path}")

    raw_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    all_records = [
        _parse_line(idx, line)
        for idx, line in enumerate(raw_lines, start=1)
        if line.strip()
    ]

    session_records, session_count = _slice_latest_session(all_records)
    skipped_old_lines = len(all_records) - len(session_records)
    latest_pid = next((r.pid for r in reversed(session_records) if r.pid), None)

    error_records, warn_records, error_contexts = _extract_error_contexts(
        session_records, context_radius=context_radius
    )
    collapsed_timeline = _collapse_repeats(session_records)
    tail_records = session_records[-tail_lines:] if session_records else []

    last_normal_log: dict[str, str | int] | None = None
    if session_records:
        last_rec = session_records[-1]
        last_normal_log = {
            "line_no": last_rec.line_no,
            "level": last_rec.level,
            "tag": last_rec.tag,
            "message": last_rec.message,
            "raw": last_rec.raw,
        }

    return LogSummary(
        log_path=str(path),
        total_lines=len(raw_lines),
        session_count=session_count,
        skipped_old_lines=skipped_old_lines,
        latest_pid=latest_pid,
        has_errors=bool(error_records),
        error_records=error_records,
        warn_records=warn_records,
        error_contexts=error_contexts,
        collapsed_timeline=collapsed_timeline,
        tail_records=tail_records,
        last_normal_log=last_normal_log,
    )
