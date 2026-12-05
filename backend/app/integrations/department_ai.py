"""Bounded OpenAI-compatible calls to the configured inference service."""

import asyncio
from dataclasses import dataclass
import json
import os
import re
from urllib.parse import urlsplit

import httpx


class AIError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    endpoint: str
    model: str
    token: str
    timeout: float


def settings(operation: str) -> Settings | None:
    base_url = os.getenv("AI_BASE_URL", "").strip().rstrip("/")
    model = os.getenv("AI_MODEL", "").strip()
    limit = 6 if operation == "hint" else 25
    default = 3 if operation == "hint" else 12
    try:
        url = urlsplit(base_url)
        timeout = float(os.getenv(f"AI_{operation.upper()}_TIMEOUT", str(default)))
        if (url.scheme not in ("https", "http") or not url.hostname or url.username is not None
                or url.query or url.fragment or not model or not 0.1 <= timeout <= limit):
            return None
    except ValueError:
        return None
    return Settings(base_url + "/chat/completions", model, os.getenv("AI_API_KEY", ""), timeout)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate response field")
        result[key] = value
    return result


def _object(text):
    result = json.loads(text, object_pairs_hook=_unique)
    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object")
    return result


async def complete(config, request_id, instruction, payload):
    headers = {"X-Request-ID": request_id, "Accept-Encoding": "identity"}
    if config.token:
        headers["Authorization"] = "Bearer " + config.token
    body = {
        "model": config.model, "temperature": 0, "max_tokens": 750, "stream": False,
        "messages": [{"role": "system", "content": instruction},
                     {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
    }
    try:
        async with asyncio.timeout(config.timeout):
            async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=config.timeout) as client:
                async with client.stream("POST", config.endpoint, json=body, headers=headers) as response:
                    response.raise_for_status()
                    if response.headers.get("content-encoding", "identity").lower() != "identity":
                        raise ValueError("Expected an uncompressed response")
                    data = bytearray()
                    async for part in response.aiter_raw():
                        if len(data) + len(part) > 64 * 1024:
                            raise ValueError("Response exceeds limit")
                        data.extend(part)
        envelope = _object(data)
        choice = envelope["choices"][0]
        if choice.get("finish_reason") not in (None, "stop"):
            raise ValueError("Incomplete response")
        model = envelope["model"]
        if not isinstance(model, str) or not model.strip() or len(model) > 255:
            raise ValueError("Invalid model identity")
        model.encode("utf-8")
        content = choice["message"]["content"].strip()
        content = re.sub(r"^<think>.*?</think>\s*", "", content, flags=re.S)
        fenced = re.fullmatch(r"\x60\x60\x60(?:json)?\s*(.*?)\s*\x60\x60\x60", content, flags=re.S | re.I)
        return model, _object(fenced[1] if fenced else content)
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise AIError("timeout") from exc
    except httpx.HTTPError as exc:
        raise AIError("upstream_unavailable") from exc
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError) as exc:
        raise AIError("invalid_response") from exc
