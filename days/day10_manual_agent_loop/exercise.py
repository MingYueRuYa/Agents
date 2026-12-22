from __future__ import annotations

import json
from typing import Callable


def run_agent_loop(
    llm_fn: Callable[[list[dict]], dict],
    initial_messages: list[dict],
    tool_registry: dict[str, Callable[..., object]],
    max_steps: int = 5,
) -> tuple[str, int]:
    """手写多步 Tool-Calling 循环。

    返回值: (最终文本结果或 'MAX_STEPS_REACHED', 实际消耗步数)
    """
    # TODO:
    # 1. messages = list(initial_messages)
    # 2. for step in range(1, max_steps + 1):
    #      msg = llm_fn(messages)
    #      tool_calls = msg.get("tool_calls") or []
    #      若无 tool_calls，返回 (str(msg.get("content", "")), step)
    #      若有 tool_calls，先 append(msg)，再逐个解析 function.name / function.arguments 执行
    #      并 append({"role": "tool", "tool_call_id": tc["id"], "content": str_result})
    # 3. 循环结束仍未得出答案，返回 ("MAX_STEPS_REACHED", max_steps)
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
