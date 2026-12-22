from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = DAY_DIR.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.code_tools import CodeToolbox  # noqa: E402


def _load_target(use_solution: bool):
    file_path = DAY_DIR / ("solution.py" if use_solution else "exercise.py")
    mod_name = f"{DAY_DIR.name}_{'solution' if use_solution else 'exercise'}"
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def run_verification(use_solution: bool = False) -> tuple[str, str]:
    try:
        target = _load_target(use_solution)
        toolbox = CodeToolbox(PROJECT_ROOT / "sample_cpp_project")
        templates = [
            (entry.file, entry.line, entry.template)
            for entry in toolbox.build_log_template_index()
        ]

        test_cases = [
            (
                r"CreateProcessW failed for C:\Program Files\StarGame\Binaries\Win64\StarGameClient.exe, win32_err=5",
                "src/game_launcher.cpp",
            ),
            (
                r"Failed to parse config key 'render_backend' in C:\Users\Player\AppData\Local\StarGame\launcher.json, raw_value='dx9_legacy', err_code=2003",
                "src/config_manager.cpp",
            ),
            (
                r"Waiting for AntiCheat IPC handshake ready signal...",
                "src/game_launcher.cpp",
            ),
            (
                r"D3D11CreateDevice failed on adapter 'Intel(R) HD Graphics 4000', hr=0x887A0004",
                "src/render_init.cpp",
            ),
        ]

        for log_msg, expected_file in test_cases:
            matched = target.find_matching_macro(log_msg, templates)
            assert matched is not None, f"未能反查匹配到日志: {log_msg}"
            assert matched[0] == expected_file, (
                f"期望匹配 {expected_file}，实际得到 {matched} (日志: {log_msg})"
            )

        assert target.find_matching_macro("Completely unknown log message", templates) is None
        return "passed", "✅ Day 06 通关！4 类真实格式化日志均已毫秒级精准反查到 C++ 源码行。"
    except NotImplementedError as exc:
        return "todo", f"⏳ 尚未完成：{exc}"
    except AssertionError as exc:
        return "failed", f"❌ 验收未通过：{exc}"
    except Exception as exc:
        return "failed", f"❌ 运行出错 ({type(exc).__name__})：{exc}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", action="store_true")
    args = parser.parse_args()
    status, msg = run_verification(use_solution=args.solution)
    print(msg)
    raise SystemExit(0 if status == "passed" else (2 if status == "todo" else 1))
