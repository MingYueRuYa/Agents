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


if __name__ == "__main__":
    import sys
    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from src.code_tools import CodeToolbox

    log_file = project_root / "sample_logs" / "case3_silent_hang.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        non_empty = [ln.strip() for ln in f if ln.strip()]
    anchor_tag_msg = non_empty[-1].split("] ", 2)[-1]

    toolbox = CodeToolbox(project_root / "sample_cpp_project")
    registry = {"match_log_to_source": toolbox.match_log_to_source, "read_code": toolbox.read_code}

    def demo_llm(msgs: list[dict]) -> dict:
        tools_done = [m for m in msgs if m.get("role") == "tool"]
        if len(tools_done) == 0:
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "match_log_to_source", "arguments": json.dumps({"log_line": anchor_tag_msg})}}],
            }
        if len(tools_done) == 1:
            hit = json.loads(tools_done[0]["content"])[0]
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"id": "c2", "type": "function", "function": {"name": "read_code", "arguments": json.dumps({"file_path": hit["file"], "start_line": hit["line"], "end_line": hit["line"] + 18})}}],
            }
        return {"role": "assistant", "content": f"已定位静默卡死根因（共读源码 {len(tools_done[-1]['content'].splitlines())} 行）：WaitForSingleObject(..., INFINITE) 无限等待反作弊事件。"}

    final_ans, used_steps = run_agent_loop(
        llm_fn=demo_llm,
        initial_messages=[{"role": "user", "content": f"日志停在: {anchor_tag_msg}"}],
        tool_registry=registry,
        max_steps=5,
    )
    print(f"=== Day 10 端到端 Agent Loop ({log_file.name}, 消耗 {used_steps} 步) ===")
    print(" ", final_ans)
