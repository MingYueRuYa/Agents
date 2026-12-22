from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = DAY_DIR.parent.parent
CPP_ROOT = PROJECT_ROOT / "sample_cpp_project"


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

        snippet = target.safe_read_cpp(CPP_ROOT, "src/game_launcher.cpp", 1, 200, max_span=15)
        lines = snippet.splitlines()
        assert len(lines) == 15, f"max_span=15 时应最多返回 15 行，实际返回 {len(lines)} 行"
        assert lines[0].startswith("L0001 | "), f"第一行格式应为 'L0001 | ...'，实际: {lines[0]}"

        rejected = False
        try:
            target.safe_read_cpp(CPP_ROOT, "../README.md", 1, 10)
        except ValueError:
            rejected = True
        assert rejected, "访问 '../README.md' 必须抛出 ValueError 拦截越界"

        hits = target.search_cpp_keyword(CPP_ROOT, "WaitForSingleObject")
        assert hits, "应该能在 C++ 源码中搜到 WaitForSingleObject"
        assert any(h[0] == "src/game_launcher.cpp" for h in hits), f"命中结果异常: {hits}"
        return "passed", "✅ Day 05 通关！已掌握安全源码读取工具的防越界与限幅实现。"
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
