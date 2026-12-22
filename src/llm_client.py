from __future__ import annotations

import json
from dataclasses import dataclass, field

import httpx

from src.config import AppConfig


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments_json: str


@dataclass
class LLMResponse:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)


class OpenAICompatClient:
    """OpenAI-compatible chat client using openai SDK when installed, else httpx."""

    def __init__(self, config: AppConfig) -> None:
        if not config.api_key or config.api_key == "your_api_key_here":
            raise ValueError(
                "未配置有效的 LLM_API_KEY。请复制 .env.example 为 .env 并填入真实 API Key，"
                "或追加 --mock 参数运行离线演示模式。"
            )
        self.config = config
        self._sdk_client = self._try_init_sdk_client()

    def _try_init_sdk_client(self):
        try:
            from openai import OpenAI  # type: ignore

            return OpenAI(
                api_key=self.config.api_key,
                base_url=self.config.base_url,
                timeout=self.config.timeout_seconds,
            )
        except ImportError:
            return None

    def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        tool_choice: str = "auto",
        temperature: float = 0.1,
    ) -> LLMResponse:
        if self._sdk_client is not None:
            return self._chat_via_sdk(messages, tools, tool_choice, temperature)
        return self._chat_via_httpx(messages, tools, tool_choice, temperature)

    def _chat_via_sdk(
        self,
        messages: list[dict],
        tools: list[dict] | None,
        tool_choice: str,
        temperature: float,
    ) -> LLMResponse:
        kwargs: dict = {
            "model": self.config.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = tool_choice

        resp = self._sdk_client.chat.completions.create(**kwargs)
        msg = resp.choices[0].message
        parsed_calls: list[ToolCall] = []
        for tc in getattr(msg, "tool_calls", None) or []:
            parsed_calls.append(
                ToolCall(
                    id=tc.id,
                    name=tc.function.name,
                    arguments_json=tc.function.arguments or "{}",
                )
            )
        usage = {}
        if getattr(resp, "usage", None):
            usage = {
                "prompt_tokens": int(getattr(resp.usage, "prompt_tokens", 0) or 0),
                "completion_tokens": int(getattr(resp.usage, "completion_tokens", 0) or 0),
            }
        return LLMResponse(content=msg.content or "", tool_calls=parsed_calls, usage=usage)

    def _chat_via_httpx(
        self,
        messages: list[dict],
        tools: list[dict] | None,
        tool_choice: str,
        temperature: float,
    ) -> LLMResponse:
        url = f"{self.config.base_url}/chat/completions"
        payload: dict = {
            "model": self.config.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice

        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=self.config.timeout_seconds) as client:
                response = client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(
                f"LLM 接口请求失败 (HTTP {exc.response.status_code}): {exc.response.text}"
            ) from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"LLM 网络请求异常: {exc}") from exc

        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"LLM 返回缺少 choices 字段: {json.dumps(data, ensure_ascii=False)}")

        message = choices[0].get("message", {})
        parsed_calls: list[ToolCall] = []
        for tc in message.get("tool_calls") or []:
            fn = tc.get("function", {})
            parsed_calls.append(
                ToolCall(
                    id=str(tc.get("id", "")),
                    name=str(fn.get("name", "")),
                    arguments_json=str(fn.get("arguments", "{}")),
                )
            )

        raw_usage = data.get("usage") or {}
        usage = {
            "prompt_tokens": int(raw_usage.get("prompt_tokens", 0) or 0),
            "completion_tokens": int(raw_usage.get("completion_tokens", 0) or 0),
        }
        return LLMResponse(
            content=str(message.get("content") or ""),
            tool_calls=parsed_calls,
            usage=usage,
        )
