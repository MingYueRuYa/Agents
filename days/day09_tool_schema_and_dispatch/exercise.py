from __future__ import annotations

import json
from typing import Callable


def build_read_code_tool_schema() -> dict:
    """构造 read_code 工具的 OpenAI Function Calling JSON Schema。"""
    # TODO: 返回符合 {"type": "function", "function": {"name": "read_code", ...}} 的字典
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def dispatch_tool(
    name: str,
    arguments_json: str,
    registry: dict[str, Callable[..., object]],
) -> str:
    """安全调度本地工具：解析参数、调用函数并捕获异常转为 error JSON。"""
    # TODO:
    # 1. 检查 name 是否在 registry
    # 2. json.loads(arguments_json) 解析参数字典
    # 3. 执行函数并把非 str 结果转为 json.dumps(..., ensure_ascii=False)
    # 4. 任何步骤出错都返回 json.dumps({"error": ...}, ensure_ascii=False)
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
