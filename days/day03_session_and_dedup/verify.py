from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = DAY_DIR.parent.parent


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
        log_path = PROJECT_ROOT / "sample_logs" / "case1_access_denied.log"
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()

        latest = target.slice_latest_launch(lines)
        assert not any("PID:3102" in line for line in latest), "旧会话 PID:3102 应被切掉"
        assert latest and "PID:4812" in latest[0], "最新会话第一行应属于 PID:4812"

        collapsed = target.collapse_repeats(latest)
        cdn_lines = [line for line in collapsed if "CDN mirror heartbeat timeout" in line]
        assert len(cdn_lines) == 1, f"25 行刷屏应折叠成 1 行，实际得到 {len(cdn_lines)} 行"
        assert "(x25)" in cdn_lines[0], f"折叠行应包含 (x25)，实际: {cdn_lines[0]}"

        fallback = target.slice_latest_launch(["no marker line"], marker="NOT_FOUND")
        assert fallback == ["no marker line"], "未找到启动标记时应保留原列表"
        return "passed", "✅ Day 03 通关！52 行含噪音日志成功降噪为 15 行高信噪比摘要。"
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
