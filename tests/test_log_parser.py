from pathlib import Path

from src.log_parser import analyze_log_file

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_case1_session_slicing_and_spam_collapsing() -> None:
    summary = analyze_log_file(PROJECT_ROOT / "sample_logs" / "case1_access_denied.log")

    assert summary.session_count == 2
    assert summary.latest_pid == "4812"
    assert summary.skipped_old_lines == 13
    assert summary.has_errors is True
    assert len(summary.error_records) == 2
    assert any("win32_err=5" in rec.message for rec in summary.error_records)

    collapsed_text = "\n".join(summary.collapsed_timeline)
    assert "连续重复 25 次" in collapsed_text
    assert "PID:3102" not in collapsed_text


def test_case3_silent_hang_detection() -> None:
    summary = analyze_log_file(PROJECT_ROOT / "sample_logs" / "case3_silent_hang.log")

    assert summary.session_count == 1
    assert summary.latest_pid == "7744"
    assert summary.has_errors is False
    assert len(summary.error_records) == 0
    assert summary.last_normal_log is not None
    assert "Waiting for AntiCheat IPC handshake ready signal..." in str(
        summary.last_normal_log["message"]
    )
    rendered = summary.format_for_llm()
    assert "静默卡死提示" in rendered
