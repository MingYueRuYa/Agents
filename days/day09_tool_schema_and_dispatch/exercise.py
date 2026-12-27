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


if __name__ == "__main__":
    # 端到端数据流：生成 Tool Schema -> 挂载真实本地 C++ 源码读取器 -> 演示越界错误自愈反馈 + 正常读取磁盘 .cpp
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
