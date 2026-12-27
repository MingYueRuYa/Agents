from __future__ import annotations

import argparse
import importlib.util
import json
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

        schema = target.build_read_code_tool_schema()
        preview_lines.append(
            "[1] build_read_code_tool_schema 生成的工具声明:\n"
            + json.dumps(schema, ensure_ascii=False, indent=2)
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert schema["type"] == "function"
        fn = schema["function"]
        assert fn["name"] == "read_code"
        params = fn["parameters"]
        assert set(params["required"]) == {"file_path", "start_line", "end_line"}
        assert params["properties"]["start_line"]["type"] == "integer"

        def add_tool(a: int, b: int) -> dict:
            return {"sum": a + b}

        def fail_tool() -> str:
            raise ValueError("越界路径")

        registry = {"add": add_tool, "fail": fail_tool}

        ok_out = target.dispatch_tool("add", '{"a": 3, "b": 4}', registry)
        unknown_out = target.dispatch_tool("non_exist", "{}", registry)
        bad_json_out = target.dispatch_tool("add", "{bad json", registry)
        err_out = target.dispatch_tool("fail", "{}", registry)

        preview_lines.append(
            "[2] dispatch_tool 四类调用实际返回文本:\n"
            f"    - 正常调用 add(3, 4)   -> {ok_out}\n"
            f"    - 未知工具 non_exist   -> {unknown_out}\n"
            f"    - 损坏 JSON '{{bad json' -> {bad_json_out}\n"
            f"    - 业务异常 fail_tool   -> {err_out}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)

        assert json.loads(ok_out) == {"sum": 7}
        assert "error" in json.loads(unknown_out)
        assert "error" in json.loads(bad_json_out)
        assert "越界路径" in json.loads(err_out)["error"]
        return "passed", "✅ Day 09 通关！工具 Schema 与安全分发器已可防呆防崩。"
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
