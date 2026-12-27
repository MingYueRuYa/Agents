from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agent import DiagnosisAgent  # noqa: E402
from src.report_schema import DiagnosisReport  # noqa: E402


def build_missing_dll_log() -> str:
    """构造触发 src/patch_verifier.cpp（vcruntime140.dll 缺失, err_code=3001）的新故障日志，验证零代码泛化（Zero-Code-Change Generalization）。"""
    # TODO: 返回符合标准日志格式的多行字符串（包含 Launcher starting、Missing required runtime library 与 Startup aborted）
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def diagnose_custom_log(raw_log_content: str, tmp_log_path: Path) -> DiagnosisReport:
    """将日志写入临时文件并调用完整 DiagnosisAgent 完成数据驱动（Data-Driven）归因。

    相似概念辨析：
    - vs 硬编码特判脚本（Hardcoded Special-Case Script）：每加一类故障都要加 elif。
    - vs 超出工具边界（Out-of-Tool-Boundary）：如纯二进制 .dmp 崩溃需新增 DbgHelp/cdb 工具（MCP Server）。
    """
    # TODO:
    # 1. tmp_log_path.parent.mkdir(parents=True, exist_ok=True)
    # 2. tmp_log_path.write_text(raw_log_content, encoding="utf-8")
    # 3. 调用 DiagnosisAgent().run(...)（mock=True, verbose=False）并返回 report
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


if __name__ == "__main__":
    # 第 2 周毕业大合龙：生成全新第 5 号故障日志写盘 -> 完整 DiagnosisAgent 零改源码自主取证破案 -> 输出完整 Markdown 诊断报告
    import tempfile

    raw_log = build_missing_dll_log()
    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = Path(tmpdir) / "case5_missing_dll.log"
        final_report = diagnose_custom_log(raw_log, log_path)

    from src.report_schema import render_report_markdown

    print("=== Day 14 毕业端到端破案报告 ===")
    print(render_report_markdown(final_report))
