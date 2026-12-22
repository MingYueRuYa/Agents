from __future__ import annotations

from typing import Callable


def build_chat_payload(
    model: str,
    symptom: str,
    log_digest: str,
    code_snippet: str,
) -> dict:
    """构造 OpenAI 兼容接口的 /chat/completions 请求体。"""
    # TODO:
    # 返回包含 "model", "temperature" (如 0.1), "messages" 的字典：
    # messages[0] role="system"，指示大模型作为 Windows C++ 诊断专家结合日志与源码定位根因
    # messages[1] role="user"，包含 symptom、log_digest、code_snippet 三部分信息
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def ask_llm(payload: dict, send_fn: Callable[[dict], dict]) -> str:
    """通过传入的 send_fn 发送请求并提取模型回复文本。"""
    # TODO: 调用 send_fn(payload)，返回 choices[0]["message"]["content"].strip()
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
