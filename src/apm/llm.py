from __future__ import annotations

import hashlib
import http.client
import json
import os
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Union

from .models import Memory


class LLMRequestError(RuntimeError):
    pass


class OpenAICompatibleClient:
    def __init__(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 180.0,
        cache_path: Optional[Union[str, Path]] = None,
        max_retries: int = 2,
        retry_backoff: float = 1.0,
        requests_per_minute: float = 0.0,
        rate_limit_backoff: float = 20.0,
        cache_only: bool = False,
    ):
        self.model = model
        self.api_key = (
            api_key
            or os.environ.get("OPENAI_API_KEY")
            or os.environ.get("MOONSHOT_API_KEY")
        )
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.retry_backoff = max(0.0, retry_backoff)
        self.rate_limit_backoff = max(0.0, rate_limit_backoff)
        self.min_request_interval = 60.0 / requests_per_minute if requests_per_minute > 0 else 0.0
        self.last_request_at: Optional[float] = None
        self.cache_path = str(cache_path) if cache_path else None
        self.cache_only = cache_only
        self.calls: List[Dict[str, object]] = []
        if self.cache_only and not self.cache_path:
            raise ValueError("cache_only requires cache_path")
        if not self.api_key and not self.cache_only:
            raise ValueError("Set OPENAI_API_KEY or MOONSHOT_API_KEY, or pass api_key explicitly")
        if self.cache_path:
            Path(self.cache_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(self.cache_path) as connection:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS responses ("
                    "cache_key TEXT PRIMARY KEY, content TEXT NOT NULL, created_at REAL NOT NULL)"
                )

    def complete(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        operation: str = "response",
        json_object: bool = False,
    ) -> str:
        request_body: Dict[str, object] = {
            "model": self.model,
            "messages": messages,
        }
        if not self.model.lower().startswith("kimi-k3"):
            request_body["temperature"] = temperature
        if json_object:
            request_body["response_format"] = {"type": "json_object"}
        cache_key = self._cache_key(messages, temperature, operation, json_object)
        started = time.perf_counter()
        cached = self._cache_get(cache_key)
        if cached is not None:
            self.calls.append({
                "operation": operation,
                "model": self.model,
                "timestamp": time.time(),
                "latency_seconds": time.perf_counter() - started,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "cached": True,
                "attempts": 0,
            })
            return cached
        if self.cache_only:
            raise LLMRequestError(
                f"{operation} response is not present in the local cache. "
                "No network request was sent in cache-only mode."
            )
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(request_body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Accept-Encoding": "identity",
                "Connection": "close",
            },
            method="POST",
        )
        for attempt in range(self.max_retries + 1):
            self._wait_for_request_slot()
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as error:
                provider_message = self._provider_error(error)
                billing_error = "insufficient balance" in provider_message.lower()
                if error.code == 429 and not billing_error and attempt < self.max_retries:
                    delay = self._rate_limit_delay(error, attempt)
                    time.sleep(delay)
                    continue
                message = (
                    f"{operation} request failed: HTTP {error.code} {error.reason} "
                    f"at {self.base_url}."
                )
                if error.code == 401:
                    message += (
                        " Authentication failed. Check that OPENAI_API_KEY or MOONSHOT_API_KEY "
                        "is valid for the provider selected by --base-url or OPENAI_BASE_URL."
                    )
                elif error.code == 403:
                    message += " Access was denied. Check provider permissions and model access."
                elif error.code == 429 and not billing_error:
                    message += (
                        " The provider rate limit was reached. Lower --rpm below your account "
                        "limit or increase --retries for automatic backoff."
                    )
                if provider_message:
                    message += f" Provider message: {provider_message}"
                raise LLMRequestError(message) from error
            except (
                urllib.error.URLError,
                http.client.IncompleteRead,
                http.client.RemoteDisconnected,
                TimeoutError,
                ConnectionError,
                json.JSONDecodeError,
            ) as error:
                if attempt >= self.max_retries:
                    raise LLMRequestError(
                        f"{operation} request failed after {attempt + 1} attempts: "
                        f"{type(error).__name__}: {error}. The connection closed or the response "
                        "was incomplete. Check the network and provider status, then rerun the "
                        "same command with --cache to reuse completed responses."
                    ) from error
                time.sleep(self.retry_backoff * (2 ** attempt))
        attempts = attempt + 1
        latency = time.perf_counter() - started
        usage = payload.get("usage", {})
        content = payload["choices"][0]["message"]["content"]
        self._cache_put(cache_key, content)
        self.calls.append({
            "operation": operation,
            "model": self.model,
            "timestamp": time.time(),
            "latency_seconds": latency,
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
            "cached": False,
            "attempts": attempts,
        })
        return content

    def complete_json(
        self, messages: List[Dict[str, str]], operation: str
    ) -> Dict[str, object]:
        rendered = self.complete(messages, operation=operation, json_object=True)
        return parse_json_object(rendered)

    def usage_summary(self) -> Dict[str, object]:
        prompt_tokens = sum(
            int(call["prompt_tokens"] or 0) for call in self.calls
        )
        completion_tokens = sum(
            int(call["completion_tokens"] or 0) for call in self.calls
        )
        total_latency = sum(float(call["latency_seconds"]) for call in self.calls)
        cache_hits = sum(bool(call.get("cached")) for call in self.calls)
        retries = sum(max(0, int(call.get("attempts", 0)) - 1) for call in self.calls)
        return {
            "model": self.model,
            "calls": len(self.calls),
            "api_calls": len(self.calls) - cache_hits,
            "cache_hits": cache_hits,
            "request_retries": retries,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "total_latency_seconds": total_latency,
            "call_log": self.calls,
        }

    def _wait_for_request_slot(self) -> None:
        if self.last_request_at is not None and self.min_request_interval:
            elapsed = time.perf_counter() - self.last_request_at
            remaining = self.min_request_interval - elapsed
            if remaining > 0:
                time.sleep(remaining)
        self.last_request_at = time.perf_counter()

    def _rate_limit_delay(self, error: urllib.error.HTTPError, attempt: int) -> float:
        retry_after = error.headers.get("Retry-After")
        if retry_after:
            try:
                return min(120.0, max(0.0, float(retry_after)))
            except ValueError:
                pass
        exponential = self.rate_limit_backoff * (2 ** attempt)
        return min(120.0, max(self.rate_limit_backoff, exponential))

    def _provider_error(self, error: urllib.error.HTTPError) -> str:
        try:
            payload = json.loads(error.read(4096).decode("utf-8"))
            detail = payload.get("error", payload)
            message = detail.get("message") if isinstance(detail, dict) else str(detail)
        except (ValueError, UnicodeDecodeError, AttributeError):
            return ""
        if not message:
            return ""
        rendered = str(message)[:500]
        if self.api_key:
            rendered = rendered.replace(self.api_key, "[REDACTED]")
        return rendered

    def _cache_key(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        operation: str,
        json_object: bool,
    ) -> str:
        value = json.dumps({
            "base_url": self.base_url,
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "operation": operation,
            "json_object": json_object,
        }, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def _cache_get(self, cache_key: str) -> Optional[str]:
        if not self.cache_path:
            return None
        with sqlite3.connect(self.cache_path) as connection:
            row = connection.execute(
                "SELECT content FROM responses WHERE cache_key = ?", (cache_key,)
            ).fetchone()
        return str(row[0]) if row else None

    def _cache_put(self, cache_key: str, content: str) -> None:
        if not self.cache_path:
            return
        with sqlite3.connect(self.cache_path) as connection:
            connection.execute(
                "INSERT OR REPLACE INTO responses VALUES (?, ?, ?)",
                (cache_key, content, time.time()),
            )


def parse_json_object(rendered: str) -> Dict[str, object]:
    text = rendered.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError("The model did not return valid JSON") from error
    if not isinstance(value, dict):
        raise ValueError("The model JSON response must be an object")
    return value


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
        return self.client.complete(messages, operation="response")
