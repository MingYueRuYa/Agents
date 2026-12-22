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
