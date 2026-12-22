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
