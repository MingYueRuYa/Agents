from __future__ import annotations

import argparse
import importlib.util
import sys
import types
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

        counts = target.count_log_levels(lines)
        assert isinstance(counts, dict), "count_log_levels 必须返回 dict"
        assert counts == {"INFO": 24, "WARN": 26, "ERROR": 2}, (
            f"期望统计结果 {{'INFO': 24, 'WARN': 26, 'ERROR': 2}}，实际得到 {counts}"
        )

        errors = target.extract_error_messages(lines)
        assert len(errors) == 2, f"期望提取 2 条 ERROR，实际得到 {len(errors)} 条"
        assert "win32_err=5" in errors[0], f"第一条 ERROR 应包含 win32_err=5: {errors[0]}"
        assert "exit_code=109" in errors[1], f"第二条 ERROR 应包含 exit_code=109: {errors[1]}"

        empty_counts = target.count_log_levels(["", "   "])
        assert empty_counts == {"INFO": 0, "WARN": 0, "ERROR": 0}, "空行应被跳过"

        gen = target.iter_error_messages(lines)
        assert isinstance(gen, types.GeneratorType), (
            "iter_error_messages 必须返回生成器对象 (Generator Expression，用圆括号 `(...)` 而非 `[...]`)"
        )
        first_pass = list(gen)
        assert first_pass == errors, (
            f"生成器首次遍历结果应与 extract_error_messages 一致，实际得到 {first_pass}"
        )
        second_pass = list(gen)
        assert second_pass == [], (
            f"生成器 (Generator) 只能遍历一次，第二次应为空 []，实际得到 {second_pass}"
        )

        return "passed", "✅ Day 01 通关！已掌握显式循环、列表推导式 (List Comprehension) 与生成器表达式 (Generator Expression)。"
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
