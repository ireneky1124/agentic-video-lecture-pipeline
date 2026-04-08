"""LLM client abstraction: OpenAI (vision) and Anthropic (vision)."""

from __future__ import annotations

import base64
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from lecture_agents import config


def _encode_image_data_url(image_path: Path, mime: str = "image/png") -> str:
    raw = image_path.read_bytes()
    b64 = base64.standard_b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


class LLMClient(ABC):
    @abstractmethod
    def complete(self, system: str, user_text: str, image_paths: list[Path] | None = None) -> str:
        pass


class OpenAIClient(LLMClient):
    def __init__(self, model: str | None = None) -> None:
        from openai import OpenAI

        key = config.openai_api_key()
        if not key:
            raise RuntimeError("OPENAI_API_KEY is required for llm_provider=openai.")
        self._client = OpenAI(api_key=key)
        self._model = model or "gpt-4o"

    def complete(self, system: str, user_text: str, image_paths: list[Path] | None = None) -> str:
        content: list[dict[str, Any]] = [{"type": "text", "text": user_text}]
        if image_paths:
            for p in image_paths:
                url = _encode_image_data_url(p)
                content.append({"type": "image_url", "image_url": {"url": url, "detail": "high"}})
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            temperature=0.4,
        )
        choice = resp.choices[0]
        if not choice.message.content:
            return ""
        return choice.message.content.strip()


class AnthropicClient(LLMClient):
    def __init__(self, model: str | None = None) -> None:
        import anthropic

        key = config.anthropic_api_key()
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY is required for llm_provider=anthropic.")
        self._client = anthropic.Anthropic(api_key=key)
        self._model = model or "claude-3-5-sonnet-20241022"

    def complete(self, system: str, user_text: str, image_paths: list[Path] | None = None) -> str:
        blocks: list[dict[str, Any]] = []
        if image_paths:
            for p in image_paths:
                raw = p.read_bytes()
                blocks.append(
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": base64.standard_b64encode(raw).decode("ascii"),
                        },
                    }
                )
        blocks.append({"type": "text", "text": user_text})
        message = self._client.messages.create(
            model=self._model,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": blocks}],
        )
        parts: list[str] = []
        for block in message.content:
            if block.type == "text":
                parts.append(block.text)
        return "\n".join(parts).strip()


def get_llm_client(provider: str) -> LLMClient:
    p = provider.lower().strip()
    if p == "openai":
        return OpenAIClient()
    if p == "anthropic":
        return AnthropicClient()
    raise ValueError(f"Unknown llm_provider: {provider}. Use 'openai' or 'anthropic'.")
