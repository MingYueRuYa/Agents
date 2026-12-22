from pathlib import Path
import pytest

from src.code_tools import CodeToolbox

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CPP_ROOT = PROJECT_ROOT / "sample_cpp_project"


def test_match_log_to_source_across_all_four_cases() -> None:
    toolbox = CodeToolbox(CPP_ROOT, PROJECT_ROOT / "sample_logs" / "case1_access_denied.log")
    entries = toolbox.build_log_template_index()
    assert len(entries) >= 10

    cases = [
        (
            r"[ERROR] [Launcher] CreateProcessW failed for C:\Program Files\StarGame\Binaries\Win64\StarGameClient.exe, win32_err=5",
            "src/game_launcher.cpp",
        ),
        (
            r"[ERROR] [Config] Failed to parse config key 'render_backend' in C:\Users\Player\AppData\Local\StarGame\launcher.json, raw_value='dx9_legacy', err_code=2003",
            "src/config_manager.cpp",
        ),
        (
            r"[INFO] [Launcher] Waiting for AntiCheat IPC handshake ready signal...",
            "src/game_launcher.cpp",
        ),
        (
            r"[ERROR] [Render] D3D11CreateDevice failed on adapter 'Intel(R) HD Graphics 4000', hr=0x887A0004",
            "src/render_init.cpp",
        ),
    ]

    for log_line, expected_file in cases:
        hits = toolbox.match_log_to_source(log_line)
        assert hits, f"Expected match for: {log_line}"
        assert hits[0]["file"] == expected_file


def test_grep_code_and_read_code_bounds() -> None:
    toolbox = CodeToolbox(CPP_ROOT)
    grep_hits = toolbox.grep_code("WaitForSingleObject")
    assert any(h["file"] == "src/game_launcher.cpp" for h in grep_hits)

    snippet = toolbox.read_code("src/main.cpp", start_line=1, end_line=200)
    # 1 header line + at most 120 code lines (main.cpp is shorter anyway)
    assert "L0001 |" in snippet
    assert len(snippet.splitlines()) <= 121


def test_read_code_rejects_path_traversal() -> None:
    toolbox = CodeToolbox(CPP_ROOT)
    with pytest.raises(ValueError, match="越界路径"):
        toolbox.read_code("../README.md", start_line=1, end_line=10)
