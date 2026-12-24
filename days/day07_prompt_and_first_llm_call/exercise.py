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
