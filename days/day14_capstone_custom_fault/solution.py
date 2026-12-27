from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agent import DiagnosisAgent  # noqa: E402
from src.report_schema import DiagnosisReport  # noqa: E402


def build_missing_dll_log() -> str:
    """构造一份触发 src/patch_verifier.cpp (vcruntime140.dll 缺失, err_code=3001) 的仿真日志。"""
    return "\n".join(
        [
            r"[2026-12-12 18:00:01.010] [PID:9001] [INFO] [Main] Launcher starting, version=2.4.1",
            r"[2026-12-12 18:00:01.020] [PID:9001] [INFO] [Config] Loading config file: C:\Users\Player\AppData\Local\StarGame\launcher.json",
            r"[2026-12-12 18:00:01.025] [PID:9001] [INFO] [Config] Config loaded successfully, render_backend=dx11",
            r"[2026-12-12 18:00:01.040] [PID:9001] [INFO] [Patch] Verifying runtime dependencies and pak manifest...",
            r"[2026-12-12 18:00:01.055] [PID:9001] [ERROR] [Patch] Missing required runtime library: vcruntime140.dll, err_code=3001",
            r"[2026-12-12 18:00:01.057] [PID:9001] [ERROR] [Main] Startup aborted at stage=PATCH_VERIFY, exit_code=104",
        ]
    )


def diagnose_custom_log(raw_log_content: str, tmp_log_path: Path) -> DiagnosisReport:
    """将日志写入临时文件并调用完整 DiagnosisAgent 完成根因诊断。"""
    tmp_log_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_log_path.write_text(raw_log_content, encoding="utf-8")

    agent = DiagnosisAgent()
    report, _trace = agent.run(
        symptom="双击启动提示缺组件，游戏起不来",
        log_path=tmp_log_path,
        source_root=PROJECT_ROOT / "sample_cpp_project",
        kb_path=PROJECT_ROOT / "knowledge_base" / "known_issues.json",
        mock=True,
        verbose=False,
    )
    return report


if __name__ == "__main__":
    import tempfile

    raw_log = build_missing_dll_log()
    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = Path(tmpdir) / "case5_missing_dll.log"
        final_report = diagnose_custom_log(raw_log, log_path)

    from src.report_schema import render_report_markdown

    print("=== Day 14 毕业端到端破案报告 ===")
    print(render_report_markdown(final_report))
