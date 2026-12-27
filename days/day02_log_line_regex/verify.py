from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent
LAST_PREVIEW = ""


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
    global LAST_PREVIEW
    preview_lines: list[str] = []
    LAST_PREVIEW = ""
    try:
        target = _load_target(use_solution)

        line1 = (
            r"[2026-12-12 14:20:12.768] [PID:4812] [ERROR] [Launcher] "
            r"CreateProcessW failed for C:\Program Files\StarGame\StarGameClient.exe, win32_err=5"
        )
        p1 = target.parse_single_line(50, line1)
        preview_lines.append(f"[1] 标准 ERROR 行:\n    输入: {line1}\n    输出: {p1}")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert p1.line_no == 50
        assert p1.pid == "4812", f"期望 pid='4812'，实际 '{p1.pid}'"
        assert p1.level == "ERROR"
        assert p1.tag == "Launcher"
        assert "win32_err=5" in p1.message

        line2 = r"[2026-12-12 14:30:15.320] [PID:7744] [INFO] [Launcher] AntiCheat service ping OK, opening IPC pipe \\.\pipe\StarGame_AC_IPC"
        p2 = target.parse_single_line(8, line2)
        preview_lines.append(f"[2] 含 Windows 管道反斜杠行:\n    输入: {line2}\n    输出: {p2}")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert p2.pid == "7744" and p2.level == "INFO" and "\\\\.\\pipe\\" in p2.message

        raw_in = "  Unhandled C++ exception 0xC0000005  "
        raw_fallback = target.parse_single_line(99, raw_in)
        preview_lines.append(f"[3] 异构裸崩溃行 (防御性降级):\n    输入: {raw_in!r}\n    输出: {raw_fallback}")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert raw_fallback.level == "RAW", f"非标准行应降级为 level='RAW'，实际 '{raw_fallback.level}'"
        assert raw_fallback.pid == ""
        assert raw_fallback.message == "Unhandled C++ exception 0xC0000005"
        return "passed", "✅ Day 02 通关！日志行已准确映射为强类型 ParsedLog 结构。"
    except NotImplementedError as exc:
        LAST_PREVIEW = "\n".join(preview_lines)
        return "todo", f"⏳ 尚未完成：{exc}"
    except AssertionError as exc:
        LAST_PREVIEW = "\n".join(preview_lines)
        return "failed", f"❌ 验收未通过：{exc}"
    except Exception as exc:
        LAST_PREVIEW = "\n".join(preview_lines)
        return "failed", f"❌ 运行出错 ({type(exc).__name__})：{exc}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", action="store_true")
    args = parser.parse_args()
    status, msg = run_verification(use_solution=args.solution)
    if LAST_PREVIEW:
        print("--- 实际运行输出效果 ---")
        print(LAST_PREVIEW)
        print("------------------------")
    print(msg)
    raise SystemExit(0 if status == "passed" else (2 if status == "todo" else 1))
