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

        bare = '{"summary": "权限拒绝", "category": "安全拦截", "source_file": "src/game_launcher.cpp", "confidence": "高"}'
        r1 = target.parse_llm_report(bare)
        assert r1.summary == "权限拒绝" and r1.source_file == "src/game_launcher.cpp" and r1.confidence == "高"

        fenced = (
            "好的，分析结果如下：\n"
            "```json\n"
            '{"summary": "IPC 死锁", "category": "同步阻塞", "source_file": "src/game_launcher.cpp"}\n'
            "```\n"
            "以上请参考。"
        )
        r2 = target.parse_llm_report(fenced)
        assert r2.summary == "IPC 死锁" and r2.confidence == "中", "缺少 confidence 时应默认填充 '中'"

        for bad_input in ["纯文本没有JSON", '{"summary": "", "source_file": "a.cpp"}']:
            raised = False
            try:
                target.parse_llm_report(bad_input)
            except ValueError:
                raised = True
            assert raised, f"非法输入应当抛出 ValueError: {bad_input}"

        return "passed", "✅ Day 08 通关！结构化输出解析器可抗 Markdown 包裹与字段缺失。"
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
