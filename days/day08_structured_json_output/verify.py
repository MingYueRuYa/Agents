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

        bare = '{"summary": "权限拒绝", "category": "安全拦截", "source_file": "src/game_launcher.cpp", "confidence": "高"}'
        r1 = target.parse_llm_report(bare)
        preview_lines.append(f"[1] 裸 JSON 解析结果:\n    输入: {bare}\n    输出: {r1}")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert r1.summary == "权限拒绝" and r1.source_file == "src/game_launcher.cpp" and r1.confidence == "高"

        fenced = (
            "好的，分析结果如下：\n"
            "```json\n"
            '{"summary": "IPC 死锁", "category": "同步阻塞", "source_file": "src/game_launcher.cpp"}\n'
            "```\n"
            "以上请参考。"
        )
        r2 = target.parse_llm_report(fenced)
        preview_lines.append(
            f"[2] 含前后废话与 ```json 围栏文本解析结果 (自动补默认 confidence='中'):\n"
            f"    输出: {r2}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert r2.summary == "IPC 死锁" and r2.confidence == "中", "缺少 confidence 时应默认填充 '中'"

        for bad_input in ["纯文本没有JSON", '{"summary": "", "source_file": "a.cpp"}']:
            err_msg = ""
            try:
                target.parse_llm_report(bad_input)
            except ValueError as exc:
                err_msg = str(exc)
            preview_lines.append(
                f"[3] 非法输入拦截测试 ({bad_input!r}): "
                f"{'已抛 ValueError -> ' + err_msg if err_msg else '❌ 未拦截'}"
            )
            LAST_PREVIEW = "\n".join(preview_lines)
            assert bool(err_msg), f"非法输入应当抛出 ValueError: {bad_input}"

        return "passed", "✅ Day 08 通关！结构化输出解析器可抗 Markdown 包裹与字段缺失。"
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
