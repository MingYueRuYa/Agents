from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

LOG_LINE_RE = re.compile(
    r"^\[(?P<ts>[^\]]+)\]\s+\[PID:(?P<pid>\d+)\]\s+\[(?P<level>[A-Z]+)\]\s+\[(?P<tag>[^\]]+)\]\s+(?P<msg>.*)$"
)

START_MARKER = "Launcher starting"
CLEAN_END_MARKER = "Launcher handoff finished cleanly"
ABORT_END_MARKER = "Startup aborted"

SessionStatus = Literal["OPEN", "CLOSED_CLEAN", "CLOSED_ABORTED"]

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
class LaunchSession:
    """Lifecycle state-machine bucket for a single launcher run (isolated by PID)."""

    pid: str
    records: list[LogRecord] = field(default_factory=list)
    trailing_records: list[LogRecord] = field(default_factory=list)
    status: SessionStatus = "OPEN"

    @property
    def has_error(self) -> bool:
        return any(r.level in ("ERROR", "FATAL") for r in self.records)

    @property
    def is_abnormal(self) -> bool:
        return self.status != "CLOSED_CLEAN" or self.has_error


@dataclass
class LogSummary:
    """Deterministic, token-efficient summary of the target launch session."""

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
    session_status: SessionStatus = "OPEN"
    is_silent_hang: bool = False
    trailing_ignored_lines: int = 0

    def format_for_llm(self) -> str:
        if self.has_errors:
            err_desc = f"是 ({len(self.error_records)} 条)"
        elif self.is_silent_hang:
            err_desc = "否 (0 条错误，但会话未达完结标志 —— 请重点排查最后一条正常日志是否卡死!)"
        else:
            err_desc = "否 (会话已正常完结 CLOSED_CLEAN)"

        sections: list[str] = [
            f"日志文件: {self.log_path}",
            (
                f"总行数: {self.total_lines} | 检测到启动会话数: {self.session_count} | "
                f"已过滤无关行数: {self.skipped_old_lines} | 目标会话 PID: {self.latest_pid or '未知'} | "
                f"会话终态: {self.session_status}"
            ),
            f"是否存在 ERROR/FATAL: {err_desc}",
        ]

        if self.error_contexts:
            sections.append("=== ERROR 上下文（含前后行号）===")
            sections.extend(self.error_contexts)

        sections.append("=== 目标会话去重时间线 ===")
        sections.extend(self.collapsed_timeline or ["(无记录)"])

        sections.append("=== 目标会话末尾日志 (Tail) ===")
        sections.extend(rec.format_short() for rec in self.tail_records)

        if self.is_silent_hang and self.last_normal_log:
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
        return LogRecord(line_no=line_no, raw=raw, level="RAW", message=raw.strip())
    return LogRecord(
        line_no=line_no,
        raw=raw,
        timestamp=match.group("ts"),
        pid=match.group("pid"),
        level=match.group("level").upper(),
        tag=match.group("tag"),
        message=match.group("msg"),
    )


def _apply_end_transition(session: LaunchSession, rec: LogRecord) -> None:
    if CLEAN_END_MARKER in rec.message:
        session.status = "CLOSED_CLEAN"
    elif ABORT_END_MARKER in rec.message:
        session.status = "CLOSED_ABORTED"


def extract_sessions(records: list[LogRecord]) -> list[LaunchSession]:
    """Partition log records into PID-isolated lifecycle sessions with start/end state machine."""
    if not records:
        return []

    sessions: list[LaunchSession] = []
    active_by_pid: dict[str, LaunchSession] = {}
    last_session: LaunchSession | None = None

    for rec in records:
        if START_MARKER in rec.message:
            sess = LaunchSession(pid=rec.pid, records=[rec], status="OPEN")
            _apply_end_transition(sess, rec)
            sessions.append(sess)
            if rec.pid:
                active_by_pid[rec.pid] = sess
            last_session = sess
            continue

        target: LaunchSession | None = None
        if rec.pid:
            target = active_by_pid.get(rec.pid)
            if target is None:
                # Truncated log where this PID had no start marker line
                target = LaunchSession(pid=rec.pid, records=[], status="OPEN")
                sessions.append(target)
                active_by_pid[rec.pid] = target
        else:
            # Bare RAW line without PID (e.g. native C++ crash stack):
            # prefer most recent OPEN session; fallback to last touched session
            if last_session is not None and last_session.status == "OPEN":
                target = last_session
            else:
                target = next(
                    (s for s in reversed(sessions) if s.status == "OPEN"),
                    last_session,
                )
            if target is None:
                target = LaunchSession(pid="", records=[], status="OPEN")
                sessions.append(target)

        if target.status == "OPEN":
            target.records.append(rec)
            _apply_end_transition(target, rec)
        else:
            # Session already closed by end marker:
            # promote late ERROR/FATAL or raw crash stack, seal out benign teardown noise
            is_crash_raw = rec.level == "RAW" and any(
                kw in rec.message.lower()
                for kw in ("exception", "fatal", "crash", "0xc0000")
            )
            if rec.level in ("ERROR", "FATAL") or is_crash_raw:
                target.records.append(rec)
                target.status = "CLOSED_ABORTED"
            else:
                target.trailing_records.append(rec)

        last_session = target

    return sessions


def select_target_session(sessions: list[LaunchSession]) -> LaunchSession | None:
    """Prefer the most recent abnormal session (aborted, unclosed hang/crash, or has ERROR);
    fallback to the latest clean session only when all sessions finished cleanly.
    """
    if not sessions:
        return None
    for sess in reversed(sessions):
        if sess.is_abnormal:
            return sess
    return sessions[-1]


def _slice_latest_session(
    records: list[LogRecord],
) -> tuple[list[LogRecord], int, SessionStatus, int]:
    """Extract sessions via state machine and return target session records & metadata."""
    sessions = extract_sessions(records)
    target = select_target_session(sessions)
    if target is None:
        return [], 0, "OPEN", 0
    return target.records, len(sessions), target.status, len(target.trailing_records)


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

    (
        session_records,
        session_count,
        session_status,
        trailing_ignored,
    ) = _slice_latest_session(all_records)
    skipped_old_lines = len(all_records) - len(session_records)
    latest_pid = next((r.pid for r in reversed(session_records) if r.pid), None)

    error_records, warn_records, error_contexts = _extract_error_contexts(
        session_records, context_radius=context_radius
    )
    collapsed_timeline = _collapse_repeats(session_records)
    tail_records = session_records[-tail_lines:] if session_records else []

    has_errors = bool(error_records)
    is_silent_hang = (not has_errors) and (session_status == "OPEN") and bool(session_records)

    last_normal_log: dict[str, str | int] | None = None
    if session_records and session_status != "CLOSED_CLEAN":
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
        has_errors=has_errors,
        error_records=error_records,
        warn_records=warn_records,
        error_contexts=error_contexts,
        collapsed_timeline=collapsed_timeline,
        tail_records=tail_records,
        last_normal_log=last_normal_log,
        session_status=session_status,
        is_silent_hang=is_silent_hang,
        trailing_ignored_lines=trailing_ignored,
    )
