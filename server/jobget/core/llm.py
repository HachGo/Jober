"""LLM access behind one interface, so the provider can be switched (develop.md §2).

Both supported providers speak the OpenAI chat-completions protocol, including tool calls.
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from jobget.core.config import get_settings

PROVIDERS = {
    "qwen": ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    "deepseek": ("https://api.deepseek.com", "deepseek-chat"),
}


class LLMError(Exception):
    pass


@dataclass
class LLMResult:
    data: dict[str, Any]
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    raw: str = field(default="", repr=False)


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ChatTurn:
    content: str
    tool_calls: list[ToolCall]
    message: dict[str, Any]  # assistant message to append to the history as-is
    input_tokens: int = 0
    output_tokens: int = 0
    reasoning: str = ""  # provider "thinking" text, when the model exposes it


class LLMClient(Protocol):
    model: str

    def json(self, system: str, user: str, *, temperature: float = 0.0) -> LLMResult: ...

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
    ) -> ChatTurn: ...


class OpenAICompatClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 120) -> None:
        self.model = model
        self._http = httpx.Client(
            base_url=base_url, headers={"Authorization": f"Bearer {api_key}"}, timeout=timeout
        )

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(4):
            try:
                r = self._http.post("/chat/completions", json=body)
            except httpx.TransportError as e:
                if attempt == 3:
                    raise LLMError(f"network: {e}") from e
                time.sleep(2**attempt)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                if attempt == 3:
                    raise LLMError(f"HTTP {r.status_code}: {r.text[:200]}")
                time.sleep(2**attempt)
                continue
            if r.status_code >= 400:
                raise LLMError(f"HTTP {r.status_code}: {r.text[:300]}")
            return r.json()
        raise AssertionError("unreachable")

    def json(self, system: str, user: str, *, temperature: float = 0.0) -> LLMResult:
        start = time.monotonic()
        payload = self._post(
            {
                "model": self.model,
                "temperature": temperature,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            }
        )
        content = payload["choices"][0]["message"]["content"] or ""
        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            raise LLMError(f"model did not return JSON: {content[:200]}") from e
        if not isinstance(data, dict):
            raise LLMError("model returned JSON that is not an object")
        usage = payload.get("usage") or {}
        return LLMResult(
            data=data,
            model=payload.get("model", self.model),
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
            seconds=time.monotonic() - start,
            raw=content,
        )

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
    ) -> ChatTurn:
        payload = self._post(
            {
                "model": self.model,
                "temperature": temperature,
                "messages": messages,
                "tools": tools,
                "tool_choice": "auto",
            }
        )
        msg = payload["choices"][0]["message"]
        calls = []
        for tc in msg.get("tool_calls") or []:
            raw = tc["function"].get("arguments") or "{}"
            try:
                args = json.loads(raw)
            except json.JSONDecodeError:
                args = {"_invalid_json": raw[:500]}
            calls.append(
                ToolCall(tc["id"], tc["function"]["name"], args if isinstance(args, dict) else {})
            )
        clean: dict[str, Any] = {"role": "assistant", "content": msg.get("content") or ""}
        if msg.get("tool_calls"):
            clean["tool_calls"] = msg["tool_calls"]
        usage = payload.get("usage") or {}
        return ChatTurn(
            content=msg.get("content") or "",
            tool_calls=calls,
            message=clean,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
            reasoning=msg.get("reasoning_content") or "",
        )


def get_llm(provider: str | None = None, model: str | None = None) -> OpenAICompatClient:
    s = get_settings()
    provider = provider or s.llm_provider
    if provider not in PROVIDERS:
        raise ValueError(f"unknown LLM provider {provider!r}")
    base_url, default_model = PROVIDERS[provider]
    key = s.dashscope_api_key if provider == "qwen" else s.deepseek_api_key
    if not key:
        raise LLMError(f"no API key configured for {provider}")
    return OpenAICompatClient(base_url, key, model or s.llm_model or default_model)
