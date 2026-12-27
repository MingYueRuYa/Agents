from __future__ import annotations

import json
from typing import Callable


def build_read_code_tool_schema() -> dict:
    """构造 read_code 工具的 OpenAI Function Calling JSON Schema。"""
    return {
        "type": "function",
        "function": {
            "name": "read_code",
            "description": "按行号范围读取 C++ 源码文件片段",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "相对源码根目录的路径",
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "起始行号（从 1 开始）",
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "结束行号",
                    },
                },
                "required": ["file_path", "start_line", "end_line"],
            },
        },
    }


def dispatch_tool(
    name: str,
    arguments_json: str,
    registry: dict[str, Callable[..., object]],
) -> str:
    """安全调度本地工具：解析参数、调用函数并捕获异常转为 error JSON。"""
    if name not in registry:
        return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)

    try:
        args = json.loads(arguments_json or "{}")
    except json.JSONDecodeError as exc:
        return json.dumps({"error": f"参数 JSON 解析失败: {exc}"}, ensure_ascii=False)

    if not isinstance(args, dict):
        return json.dumps({"error": "工具参数必须是 JSON 对象"}, ensure_ascii=False)

    try:
        result = registry[name](**args)
    except Exception as exc:
        return json.dumps({"error": f"工具执行异常: {exc}"}, ensure_ascii=False)

    if isinstance(result, str):
        return result
    return json.dumps(result, ensure_ascii=False)


if __name__ == "__main__":
    import sys
    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from src.code_tools import CodeToolbox

    toolbox = CodeToolbox(project_root / "sample_cpp_project")
    registry = {"read_code": toolbox.read_code}

    print("=== Day 09 端到端工具分发演示 ===")
    print("[Step 1] 发给模型的 Tool Schema 名称:", build_read_code_tool_schema()["function"]["name"])
    err_feedback = dispatch_tool("read_code", '{"file_path": "../README.md", "start_line": 1, "end_line": 5}', registry)
    print("[Step 2] 模型首次幻觉越界 -> 分发器返回自愈提示:", err_feedback)
    ok_code = dispatch_tool("read_code", '{"file_path": "src/game_launcher.cpp", "start_line": 10, "end_line": 22}', registry)
    print("[Step 3] 模型修正参数重调 -> 成功读出磁盘 C++ 源码:\n" + ok_code)
