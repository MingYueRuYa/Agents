from __future__ import annotations

import json
from typing import Callable


def run_agent_loop(
    llm_fn: Callable[[list[dict]], dict],
    initial_messages: list[dict],
    tool_registry: dict[str, Callable[..., object]],
    max_steps: int = 5,
) -> tuple[str, int]:
    """手写有界智能体动态闭环（Bounded Agentic Loop / ReAct Loop）。

    相似概念辨析：
    - vs 固定线性工作流（Fixed Pipeline / Workflow）：步骤由代码写死，观测不改变路径。
    - vs 无界死循环（Unbounded Loop）：缺少 max_steps 硬熔断（Circuit Breaker）。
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


if __name__ == "__main__":
    # 端到端数据流：读取磁盘 case3 静默卡死日志提取末行锚点 -> 挂载真实 CodeToolbox -> run_agent_loop 3 步定位 C++ 死锁源码
    import sys
    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from src.code_tools import CodeToolbox

    log_file = project_root / "sample_logs" / "case3_silent_hang.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        non_empty = [ln.strip() for ln in f if ln.strip()]
    anchor = non_empty[-1].split("] ", 1)[-1]  # 剥掉时间戳保留 "[PID] [INFO] [Launcher] ..."
    anchor_tag_msg = anchor.split("] ", 1)[-1]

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
