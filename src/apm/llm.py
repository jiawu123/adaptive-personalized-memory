from __future__ import annotations

import json
import os
import urllib.request
from typing import Dict, List, Optional

from .models import Memory


class OpenAICompatibleClient:
    def __init__(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 60.0,
    ):
        self.model = model
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        if not self.api_key:
            raise ValueError("Set OPENAI_API_KEY or pass api_key explicitly")

    def complete(self, messages: List[Dict[str, str]], temperature: float = 0.0) -> str:
        body = json.dumps({
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload["choices"][0]["message"]["content"]


class LLMResponder:
    def __init__(self, client: OpenAICompatibleClient):
        self.client = client

    def respond(self, query: str, selected: List[Memory]) -> str:
        memory_text = "\n".join(
            f"- [{memory.scope}] {memory.content} (source: {memory.source_turn_id})"
            for memory in selected
        ) or "No memories selected."
        messages = [
            {
                "role": "system",
                "content": (
                    "Answer using the selected memories when relevant. "
                    "An explicit current user instruction outranks historical memories. "
                    "Do not invent preferences. Ask for clarification when evidence is insufficient."
                ),
            },
            {
                "role": "user",
                "content": f"Selected memories:\n{memory_text}\n\nCurrent request:\n{query}",
            },
        ]
        return self.client.complete(messages)
