from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = DAY_DIR.parent.parent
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

        case3_lines = (
            PROJECT_ROOT / "sample_logs" / "case3_silent_hang.log"
        ).read_text(encoding="utf-8", errors="replace").splitlines()
        hang_digest = target.detect_incident(case3_lines, tail_n=3)
        preview_lines.append(
            f"[1] case3_silent_hang.log 分诊结果:\n"
            f"    has_error={hang_digest.has_error} | is_silent_hang={hang_digest.is_silent_hang}\n"
            f"    anchor_line: {hang_digest.anchor_line}\n"
            f"    tail_lines ({len(hang_digest.tail_lines)} 行):"
        )
        for ln in hang_digest.tail_lines:
            preview_lines.append(f"      - {ln}")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert hang_digest.has_error is False, "case3 不应有 ERROR"
        assert hang_digest.is_silent_hang is True, "case3 应被判定为静默卡死"
        assert "Waiting for AntiCheat IPC" in hang_digest.anchor_line
        assert len(hang_digest.tail_lines) == 3

        case2_lines = (
            PROJECT_ROOT / "sample_logs" / "case2_config_corrupt.log"
        ).read_text(encoding="utf-8", errors="replace").splitlines()
        err_digest = target.detect_incident(case2_lines)
        preview_lines.append(
            f"[2] case2_config_corrupt.log 分诊结果:\n"
            f"    has_error={err_digest.has_error} | is_silent_hang={err_digest.is_silent_hang}\n"
            f"    anchor_line: {err_digest.anchor_line}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert err_digest.has_error is True and err_digest.is_silent_hang is False
        assert "err_code=2003" in err_digest.anchor_line

        clean_digest = target.detect_incident(
            [
                "[INFO] [Main] Launcher starting, version=2.4.1",
                "[INFO] [Main] Launcher handoff finished cleanly",
            ]
        )
        preview_lines.append(
            f"[3] 正常完结日志分诊结果: has_error={clean_digest.has_error} | "
            f"is_silent_hang={clean_digest.is_silent_hang} | anchor_line={clean_digest.anchor_line!r}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert clean_digest.has_error is False and clean_digest.is_silent_hang is False
        return "passed", "✅ Day 04 通关！已具备捕获静默卡死锚点的能力。"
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
