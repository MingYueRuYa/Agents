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
    # TODO: 返回符合标准日志格式的多行字符串（包含 Launcher starting、Missing required runtime library 与 Startup aborted）
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def diagnose_custom_log(raw_log_content: str, tmp_log_path: Path) -> DiagnosisReport:
    """将日志写入临时文件并调用完整 DiagnosisAgent 完成根因诊断。"""
    # TODO:
    # 1. tmp_log_path.parent.mkdir(parents=True, exist_ok=True)
    # 2. tmp_log_path.write_text(raw_log_content, encoding="utf-8")
    # 3. 调用 DiagnosisAgent().run(...)（mock=True, verbose=False）并返回 report
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
