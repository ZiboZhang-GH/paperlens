"""Minimal LLM provider interface for PaperLens."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    model: str
    api_key: str
    base_url: str

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.model)


def load_llm_config() -> LLMConfig:
    provider = os.getenv("PAPERLENS_LLM_PROVIDER", "openai-compatible")
    model = os.getenv("PAPERLENS_LLM_MODEL", "")
    api_key = os.getenv("PAPERLENS_LLM_API_KEY", "")
    default_base_url = (
        "http://localhost:11434/v1" if provider == "local-openai" else "https://api.openai.com/v1"
    )
    base_url = os.getenv("PAPERLENS_LLM_BASE_URL", default_base_url)
    return LLMConfig(provider=provider, model=model, api_key=api_key, base_url=base_url.rstrip("/"))


def check_llm_config() -> dict:
    config = load_llm_config()
    missing = []
    if not config.model:
        missing.append("PAPERLENS_LLM_MODEL")
    if config.provider != "local-openai" and not config.api_key:
        missing.append("PAPERLENS_LLM_API_KEY")
    configured = bool(config.model) and (config.provider == "local-openai" or bool(config.api_key))
    return {
        "provider": config.provider,
        "model_configured": bool(config.model),
        "api_key_configured": bool(config.api_key),
        "base_url": config.base_url,
        "configured": configured,
        "missing": missing,
    }


def complete(system: str, user: str, *, max_tokens: int = 4000) -> str:
    config = load_llm_config()
    status = check_llm_config()
    if not status["configured"]:
        missing = ", ".join(check_llm_config()["missing"])
        raise RuntimeError(f"LLM is not configured; missing: {missing}")
    if config.provider not in {"openai-compatible", "local-openai"}:
        raise RuntimeError(f"Unsupported LLM provider: {config.provider}")

    payload = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
    }
    headers = {"Content-Type": "application/json"}
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"
    request = urllib.request.Request(
        f"{config.base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"LLM request failed: HTTP {exc.code}: {body[:500]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"LLM request failed: {exc}") from exc

    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("LLM response did not contain choices")
    message = choices[0].get("message") or {}
    return str(message.get("content") or "")
