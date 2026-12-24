from __future__ import annotations

import json
from typing import Callable


def build_read_code_tool_schema() -> dict:
    """构造 read_code 工具的 OpenAI 函数调用（Function Calling / Tool Calling）JSON Schema（发给云端模型阅读，类似 IDL / .h 声明）。"""
    # TODO: 返回符合 {"type": "function", "function": {"name": "read_code", ...}} 的字典
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def dispatch_tool(
    name: str,
    arguments_json: str,
    registry: dict[str, Callable[..., object]],
) -> str:
    """安全调度本地工具分发器（Dispatcher）：解析参数、调用函数并捕获 Exception 转为可读 error JSON（自愈反馈 Self-Healing Error Feedback）。

    相似概念辨析：
    - vs 无保护裸调用（Uncaught Dispatch）：参数幻觉直接炸穿宿主循环。
    - vs 静默吞错（Silent Swallowing）：return "" 让模型不知错在哪无法纠错。
    - 切勿捕获 BaseException（会吞掉 Ctrl+C 的 KeyboardInterrupt）。
    """
    # TODO:
    # 1. 检查 name 是否在 registry
    # 2. json.loads(arguments_json) 解析参数字典
    # 3. 执行函数并把非 str 结果转为 json.dumps(..., ensure_ascii=False)
    # 4. 任何步骤出错都返回 json.dumps({"error": ...}, ensure_ascii=False)
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
