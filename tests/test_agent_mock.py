from pathlib import Path

import pytest

from src.agent import DiagnosisAgent

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize(
    ("log_rel", "symptom", "expected_file", "expected_kb", "expected_token"),
    [
        (
            "sample_logs/case1_access_denied.log",
            "游戏一直起不来",
            "src/game_launcher.cpp",
            "KB-001",
            "win32_err=5",
        ),
        (
            "sample_logs/case2_config_corrupt.log",
            "更新后游戏起不来",
            "src/config_manager.cpp",
            "KB-002",
            "dx9_legacy",
        ),
        (
            "sample_logs/case3_silent_hang.log",
            "游戏一直起不来，卡住没反应",
            "src/game_launcher.cpp",
            "KB-003",
            "WaitForSingleObject",
        ),
        (
            "sample_logs/case4_dxgi_unsupported.log",
            "启动器闪退",
            "src/render_init.cpp",
            "KB-004",
            "0x887A0004",
        ),
    ],
)
def test_agent_mock_end_to_end(
    log_rel: str,
    symptom: str,
    expected_file: str,
    expected_kb: str,
    expected_token: str,
) -> None:
    agent = DiagnosisAgent()
    report, trace = agent.run(
        symptom=symptom,
        log_path=PROJECT_ROOT / log_rel,
        source_root=PROJECT_ROOT / "sample_cpp_project",
        kb_path=PROJECT_ROOT / "knowledge_base" / "known_issues.json",
        mock=True,
        verbose=False,
    )

    assert len(trace) >= 3
    assert report.evidence_chain
    assert any(ev.source_file == expected_file for ev in report.evidence_chain)
    assert expected_kb in report.matched_kb_ids
    full_text = report.summary + report.root_cause + "".join(
        ev.analysis + ev.log_excerpt for ev in report.evidence_chain
    )
    assert expected_token in full_text
