from __future__ import annotations

from dataclasses import dataclass


@dataclass
class IncidentDigest:
    has_error: bool
    is_silent_hang: bool
    anchor_line: str
    tail_lines: list[str]


def detect_incident(session_lines: list[str], tail_n: int = 4) -> IncidentDigest:
    """区分显式报错、无报错静默卡死、以及正常结束三种状态，并提取锚点日志。"""
    cleaned = [line.strip() for line in session_lines if line.strip()]
    tail_lines = cleaned[-tail_n:] if tail_n > 0 else []

    errors = [line for line in cleaned if "[ERROR]" in line]
    if errors:
        return IncidentDigest(
            has_error=True,
            is_silent_hang=False,
            anchor_line=errors[0],
            tail_lines=tail_lines,
        )

    if cleaned and "handoff finished cleanly" not in cleaned[-1]:
        return IncidentDigest(
            has_error=False,
            is_silent_hang=True,
            anchor_line=cleaned[-1],
            tail_lines=tail_lines,
        )

    return IncidentDigest(
        has_error=False,
        is_silent_hang=False,
        anchor_line="",
        tail_lines=tail_lines,
    )


if __name__ == "__main__":
    from pathlib import Path

    log_file = Path(__file__).resolve().parent.parent.parent / "sample_logs" / "case3_silent_hang.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        session_lines = f.readlines()

    digest = detect_incident(session_lines, tail_n=3)
    print(f"=== Day 04 端到端分诊 ({log_file.name}) ===")
    print(f"  has_error={digest.has_error} | is_silent_hang={digest.is_silent_hang}")
    print(f"  下游源码反查锚点 anchor_line -> {digest.anchor_line}")
