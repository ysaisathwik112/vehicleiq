"""Optional provider-agnostic LLM adapter for any OpenAI-compatible chat endpoint. Disabled unless configured."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Protocol

from ..errors import VehicleIQError


class LLMProvider(Protocol):
    def complete(self, system: str, prompt: str) -> str: ...


class OpenAICompatibleProvider:
    def __init__(self, base_url: str, model: str, api_key: str | None = None, timeout: float = 20.0):
        if not base_url.startswith(("http://", "https://")):
            raise VehicleIQError("LLM base URL must start with http:// or https://")
        self.url, self.model, self.key, self.timeout = base_url.rstrip("/") + "/chat/completions", model, api_key, timeout

    def complete(self, system: str, prompt: str) -> str:
        body = json.dumps({"model": self.model, "temperature": 0, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {self.key}"} if self.key else {})}
        try:  # single attempt: completion calls are not retried to avoid duplicate side effects/cost
            with urllib.request.urlopen(urllib.request.Request(self.url, body, headers), timeout=self.timeout) as r:  # noqa: S310 (scheme validated)
                return json.loads(r.read())["choices"][0]["message"]["content"]
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as exc:
            raise VehicleIQError("The language-model service is unavailable; showing source-grounded answer only.") from exc
