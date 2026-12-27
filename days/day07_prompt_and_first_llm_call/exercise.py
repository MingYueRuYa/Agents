from __future__ import annotations

from typing import Callable


def build_chat_payload(
    model: str,
    symptom: str,
    log_digest: str,
    code_snippet: str,
) -> dict:
    """构造 OpenAI 兼容 /chat/completions 的低熵工程诊断请求体（Low-Entropy Engineering Prompt Payload）。

    相似概念辨析：
    - 指令与数据分离（Instruction-Data Separation）：system 放规范、user 放运行时数据；但无硬件 NX 隔离，仍须防间接提示词注入（Indirect Prompt Injection）。
    - vs 高熵发散参数（High-Entropy Sampling）：temperature 应 <= 0.2（降低波动，但 temp=0 仍不治无证据幻觉 Hallucination）。
    """
    # TODO:
    # 返回包含 "model", "temperature" (如 0.1), "messages" 的字典：
    # messages[0] role="system"，指示大模型作为 Windows C++ 诊断专家结合日志与源码定位根因
    # messages[1] role="user"，包含 symptom、log_digest、code_snippet 三部分信息
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def ask_llm(payload: dict, send_fn: Callable[[dict], dict]) -> str:
    """通过依赖注入（Dependency Injection）的 send_fn 发送请求并提取回复文本（注意：fake 单测无法替代真实 Eval 测限流/截断）。"""
    # TODO: 调用 send_fn(payload)，返回 choices[0]["message"]["content"].strip()
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


if __name__ == "__main__":
    # 第 1 周全链路合龙：读磁盘日志 + 读磁盘 C++ 源码 -> build_chat_payload -> ask_llm -> 输出诊断结果
    import json
    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent.parent
    log_file = project_root / "sample_logs" / "case1_access_denied.log"
    cpp_file = project_root / "sample_cpp_project" / "src" / "game_launcher.cpp"

    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        err_lines = [f"L{no:04d} | {ln.strip()}" for no, ln in enumerate(f, 1) if "[ERROR]" in ln]
    with cpp_file.open("r", encoding="utf-8", errors="replace") as f:
        cpp_all = f.readlines()
    cpp_snippet = "".join(f"L{i:04d} | {cpp_all[i - 1]}" for i in range(42, min(len(cpp_all), 62) + 1)).rstrip()

    payload = build_chat_payload(
        model="deepseek-chat",
        symptom="双击启动器后游戏一直起不来",
        log_digest="\n".join(err_lines),
        code_snippet=cpp_snippet,
    )
    answer = ask_llm(
        payload,
        send_fn=lambda req: {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": f"[模拟模型收到 {len(req['messages'])} 条消息] 根因：game_launcher.cpp CreateProcessW 返回 win32_err=5 (拒绝访问)。",
                    }
                }
            ]
        },
    )
    print("=== Day 07 第 1 周端到端合龙演示 ===")
    print("[Step 1] 组装发往大模型的请求报文:\n", json.dumps(payload, ensure_ascii=False, indent=2))
    print("[Step 2] 模型返回诊断结论:\n ", answer)
