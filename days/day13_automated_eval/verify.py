from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent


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

        golden = {
            "expected_source_file": "src/game_launcher.cpp",
            "expected_category": "同步阻塞或死锁",
            "expected_keywords": ["WaitForSingleObject", "INFINITE", "AntiCheat"],
        }

        good_pred = {
            "cited_files": ["src/game_launcher.cpp"],
            "category": "同步阻塞或死锁",
            "answer_text": "anticheat 握手调用 WaitForSingleObject(..., INFINITE) 卡死",
        }
        res_good = target.evaluate_prediction(good_pred, golden)
        assert res_good == {
            "hit_file": True,
            "hit_category": True,
            "keyword_recall": 1.0,
            "passed": True,
        }

        partial_pred = {
            "cited_files": ["src/game_launcher.cpp"],
            "category": "同步阻塞或死锁",
            "answer_text": "WaitForSingleObject 卡在 AntiCheat",
        }
        res_partial = target.evaluate_prediction(partial_pred, golden)
        assert abs(res_partial["keyword_recall"] - (2 / 3)) < 1e-6
        assert res_partial["passed"] is False

        wrong_file = {
            "cited_files": ["src/main.cpp"],
            "category": "同步阻塞或死锁",
            "answer_text": "WaitForSingleObject INFINITE AntiCheat",
        }
        res_wrong = target.evaluate_prediction(wrong_file, golden)
        assert res_wrong["hit_file"] is False and res_wrong["passed"] is False

        rate = target.summarize_benchmark([res_good, res_partial, res_wrong, res_good])
        assert abs(rate - 0.5) < 1e-6
        assert target.summarize_benchmark([]) == 0.0
        return "passed", "✅ Day 13 通关！你已经掌握诊断 Agent 量化回归评测逻辑。"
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
