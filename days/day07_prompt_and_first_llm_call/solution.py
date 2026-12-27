from __future__ import annotations

from typing import Callable


def build_chat_payload(
    model: str,
    symptom: str,
    log_digest: str,
    code_snippet: str,
) -> dict:
    """构造 OpenAI 兼容接口的 /chat/completions 请求体。"""
    system_prompt = (
        "你是资深 Windows C++ 客户端故障诊断专家。"
        "请严格依据用户提供的日志与源码片段分析根因，明确指出对应的文件与行号，禁止臆测。"
    )
    user_prompt = (
        f"【用户反馈现象】\n{symptom}\n\n"
        f"【日志摘要】\n{log_digest}\n\n"
        f"【相关 C++ 源码】\n{code_snippet}"
    )
    return {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }


def ask_llm(payload: dict, send_fn: Callable[[dict], dict]) -> str:
    """通过传入的 send_fn 发送请求并提取模型回复文本。"""
    response = send_fn(payload)
    choices = response.get("choices") or []
    if not choices:
        raise ValueError("模型返回中缺少 choices 字段")
    content = choices[0].get("message", {}).get("content", "")
    return str(content).strip()


if __name__ == "__main__":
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
