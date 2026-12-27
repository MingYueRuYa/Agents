from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = DAY_DIR.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.code_tools import CodeToolbox  # noqa: E402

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
    preview_lines: list[str] = ["[1] 多步 Agent Loop 真实推理轨迹:"]
    LAST_PREVIEW = ""
    try:
        target = _load_target(use_solution)
        toolbox = CodeToolbox(PROJECT_ROOT / "sample_cpp_project")

        registry = {
            "match_log_to_source": toolbox.match_log_to_source,
            "read_code": toolbox.read_code,
        }

        def scripted_llm(messages: list[dict]) -> dict:
            tool_msgs = [m for m in messages if m.get("role") == "tool"]
            if len(tool_msgs) == 0:
                args = {"log_line": "[INFO] [Launcher] Waiting for AntiCheat IPC handshake ready signal..."}
                preview_lines.append(f"    Step 1 -> 模型请求工具 match_log_to_source({args['log_line']!r})")
                return {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": "match_log_to_source",
                                "arguments": json.dumps(args),
                            },
                        }
                    ],
                }
            if len(tool_msgs) == 1:
                hits = json.loads(tool_msgs[0]["content"])
                preview_lines.append(f"           <- 本地工具返回: {hits}")
                args = {
                    "file_path": hits[0]["file"],
                    "start_line": hits[0]["line"],
                    "end_line": hits[0]["line"] + 20,
                }
                preview_lines.append(
                    f"    Step 2 -> 模型请求工具 read_code({args['file_path']}, L{args['start_line']}~L{args['end_line']})"
                )
                return {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_2",
                            "type": "function",
                            "function": {
                                "name": "read_code",
                                "arguments": json.dumps(args),
                            },
                        }
                    ],
                }
            code_text = tool_msgs[-1]["content"]
            wait_lines = [ln.strip() for ln in code_text.splitlines() if "WaitForSingleObject" in ln]
            preview_lines.append(
                f"           <- 本地工具返回 {len(code_text.splitlines())} 行源码，关键行: {wait_lines[0] if wait_lines else '(无)'}"
            )
            assert "WaitForSingleObject" in code_text
            final_text = "根因定位：src/game_launcher.cpp 调用 WaitForSingleObject(..., INFINITE) 造成无限阻塞。"
            preview_lines.append(f"    Step 3 -> 模型收敛给出结论: {final_text}")
            return {"role": "assistant", "content": final_text}

        answer, steps = target.run_agent_loop(
            llm_fn=scripted_llm,
            initial_messages=[{"role": "user", "content": "游戏卡死，日志无报错"}],
            tool_registry=registry,
            max_steps=5,
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert steps == 3, f"期望 3 步结束，实际 {steps} 步"
        assert "WaitForSingleObject" in answer

        # 验证最大步数熔断器
        def infinite_tool_llm(_msgs: list[dict]) -> dict:
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "loop",
                        "type": "function",
                        "function": {"name": "read_code", "arguments": '{"file_path":"src/main.cpp","start_line":1,"end_line":5}'},
                    }
                ],
            }

        breaker_ans, breaker_steps = target.run_agent_loop(
            llm_fn=infinite_tool_llm,
            initial_messages=[{"role": "user", "content": "test"}],
            tool_registry=registry,
            max_steps=2,
        )
        preview_lines.append(f"[2] 死循环看门狗熔断测试 (max_steps=2): 返回 ({breaker_ans!r}, steps={breaker_steps})")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert breaker_ans == "MAX_STEPS_REACHED" and breaker_steps == 2
        return "passed", "✅ Day 10 通关！你已手写出完整的 Tool-Calling 多步 Agent 核心循环。"
    except NotImplementedError as exc:
        LAST_PREVIEW = ""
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
