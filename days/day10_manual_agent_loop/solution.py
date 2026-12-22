from __future__ import annotations

import json
from typing import Callable


def run_agent_loop(
    llm_fn: Callable[[list[dict]], dict],
    initial_messages: list[dict],
    tool_registry: dict[str, Callable[..., object]],
    max_steps: int = 5,
) -> tuple[str, int]:
    """手写多步 Tool-Calling 循环。"""
    messages = list(initial_messages)

    for step in range(1, max_steps + 1):
        assistant_msg = llm_fn(messages)
        tool_calls = assistant_msg.get("tool_calls") or []
        if not tool_calls:
            return str(assistant_msg.get("content", "")), step

        messages.append(assistant_msg)
        for tc in tool_calls:
            fn = tc.get("function", {})
            name = str(fn.get("name", ""))
            raw_args = fn.get("arguments", "{}")

            if name not in tool_registry:
                result_str = json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)
            else:
                try:
                    args = json.loads(raw_args or "{}")
                    res = tool_registry[name](**args)
                    result_str = res if isinstance(res, str) else json.dumps(res, ensure_ascii=False)
                except Exception as exc:
                    result_str = json.dumps({"error": str(exc)}, ensure_ascii=False)

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": str(tc.get("id", "")),
                    "content": result_str,
                }
            )

    return "MAX_STEPS_REACHED", max_steps
