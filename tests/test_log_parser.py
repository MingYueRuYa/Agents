from pathlib import Path

from src.log_parser import analyze_log_file

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_case1_session_slicing_and_spam_collapsing() -> None:
    summary = analyze_log_file(PROJECT_ROOT / "sample_logs" / "case1_access_denied.log")

    assert summary.session_count == 2
    assert summary.latest_pid == "4812"
    assert summary.session_status == "CLOSED_ABORTED"
    assert summary.skipped_old_lines == 13
    assert summary.has_errors is True
    assert summary.is_silent_hang is False
    assert len(summary.error_records) == 2
    assert any("win32_err=5" in rec.message for rec in summary.error_records)

    collapsed_text = "\n".join(summary.collapsed_timeline)
    assert "连续重复 25 次" in collapsed_text
    assert "PID:3102" not in collapsed_text


def test_case3_silent_hang_detection() -> None:
    summary = analyze_log_file(PROJECT_ROOT / "sample_logs" / "case3_silent_hang.log")

    assert summary.session_count == 1
    assert summary.latest_pid == "7744"
    assert summary.session_status == "OPEN"
    assert summary.has_errors is False
    assert summary.is_silent_hang is True
    assert len(summary.error_records) == 0
    assert summary.last_normal_log is not None
    assert "Waiting for AntiCheat IPC handshake ready signal..." in str(
        summary.last_normal_log["message"]
    )
    rendered = summary.format_for_llm()
    assert "静默卡死提示" in rendered


def test_post_failure_healthy_restart_does_not_overwrite_fault(tmp_path: Path) -> None:
    """漏洞 1 验证：崩溃/失败后玩家重开并正常完结 (CLOSED_CLEAN)，必须回溯锁定前一次异常会话。"""
    log_file = tmp_path / "restart_after_crash.log"
    log_file.write_text(
        "\n".join(
            [
                "[2026-12-12 14:20:10.005] [PID:4812] [INFO] [Main] Launcher starting, version=2.4.1",
                "[2026-12-12 14:20:12.768] [PID:4812] [ERROR] [Launcher] CreateProcessW failed, win32_err=5",
                "[2026-12-12 14:20:12.771] [PID:4812] [ERROR] [Main] Startup aborted at stage=LAUNCH_GAME, exit_code=109",
                "[2026-12-12 14:21:00.010] [PID:5100] [INFO] [Main] Launcher starting, version=2.4.1",
                "[2026-12-12 14:21:00.400] [PID:5100] [INFO] [Launcher] Game process started successfully",
                "[2026-12-12 14:21:00.410] [PID:5100] [INFO] [Main] Launcher handoff finished cleanly",
            ]
        ),
        encoding="utf-8",
    )
    summary = analyze_log_file(log_file)

    assert summary.session_count == 2
    assert summary.latest_pid == "4812"
    assert summary.session_status == "CLOSED_ABORTED"
    assert summary.has_errors is True
    assert any("win32_err=5" in r.message for r in summary.error_records)


def test_post_clean_end_teardown_noise_not_misclassified_as_hang(tmp_path: Path) -> None:
    """漏洞 2 验证：正常完结标志之后紧跟同进程析构尾日志，不应破坏 CLOSED_CLEAN 或误判静默卡死。"""
    log_file = tmp_path / "clean_with_teardown.log"
    log_file.write_text(
        "\n".join(
            [
                "[2026-12-12 15:00:01.001] [PID:6600] [INFO] [Main] Launcher starting, version=2.4.1",
                "[2026-12-12 15:00:01.500] [PID:6600] [INFO] [Main] Launcher handoff finished cleanly",
                "[2026-12-12 15:00:01.520] [PID:6600] [INFO] [Telemetry] Background flush thread exiting",
            ]
        ),
        encoding="utf-8",
    )
    summary = analyze_log_file(log_file)

    assert summary.session_count == 1
    assert summary.session_status == "CLOSED_CLEAN"
    assert summary.trailing_ignored_lines == 1
    assert summary.has_errors is False
    assert summary.is_silent_hang is False
    assert summary.last_normal_log is None
    assert "静默卡死提示" not in summary.format_for_llm()


def test_concurrent_pid_interleaving_isolated_cleanly(tmp_path: Path) -> None:
    """漏洞 3 验证：旧进程 PID:3102 静默卡死未退完，期间新进程 PID:5100 并发启动并正常完结，按 PID 解交错并锁定卡死的 PID:3102。"""
    log_file = tmp_path / "concurrent_pids.log"
    log_file.write_text(
        "\n".join(
            [
                "[2026-12-12 16:00:01.000] [PID:3102] [INFO] [Main] Launcher starting, version=2.4.1",
                "[2026-12-12 16:00:01.200] [PID:3102] [INFO] [Launcher] Waiting for AntiCheat IPC handshake ready signal...",
                "[2026-12-12 16:00:05.000] [PID:5100] [INFO] [Main] Launcher starting, version=2.4.1",
                "[2026-12-12 16:00:05.100] [PID:3102] [WARN] [Launcher] IPC pipe still busy...",
                "[2026-12-12 16:00:05.400] [PID:5100] [INFO] [Main] Launcher handoff finished cleanly",
            ]
        ),
        encoding="utf-8",
    )
    summary = analyze_log_file(log_file)

    assert summary.session_count == 2
    assert summary.latest_pid == "3102"
    assert summary.session_status == "OPEN"
    assert summary.is_silent_hang is True
    assert all(r.pid == "3102" for r in summary.tail_records)
    assert summary.last_normal_log is not None
    assert "IPC pipe still busy" in str(summary.last_normal_log["message"])


def test_bare_crash_line_without_pid_attached_to_open_session(tmp_path: Path) -> None:
    """无 PID 裸崩溃栈行应自动归入当前 OPEN 会话，不丢失关键线索。"""
    log_file = tmp_path / "bare_crash.log"
    log_file.write_text(
        "\n".join(
            [
                "[2026-12-12 17:00:01.000] [PID:8800] [INFO] [Main] Launcher starting, version=2.4.1",
                "[2026-12-12 17:00:01.100] [PID:8800] [INFO] [Render] Probing DX11 adapter...",
                "  Unhandled C++ exception 0xC0000005 at render_init.cpp:42  ",
            ]
        ),
        encoding="utf-8",
    )
    summary = analyze_log_file(log_file)

    assert summary.session_count == 1
    assert summary.latest_pid == "8800"
    assert summary.session_status == "OPEN"
    assert summary.is_silent_hang is True
    assert any("0xC0000005" in line for line in summary.collapsed_timeline)
