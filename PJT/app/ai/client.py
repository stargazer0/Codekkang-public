"""
LLM 서버 클라이언트 (OpenAI 호환 /v1/chat/completions).

학과 서버에서 Qwen Coder를 어떤 방식으로 띄우든 같은 코드로 붙는다.
    vLLM       : python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen2.5-Coder-7B-Instruct
                 → AI_BASE_URL=http://서버:8000/v1
    Ollama     : ollama run qwen2.5-coder:7b   → AI_BASE_URL=http://서버:11434/v1 , AI_MODEL=qwen2.5-coder:7b
    LM Studio  : → AI_BASE_URL=http://서버:1234/v1

추가 라이브러리 없이 표준 라이브러리(urllib)만 쓴다.
AI 서버가 꺼져 있어도 사이트가 느려지지 않도록, 한 번 실패하면 잠시(COOLDOWN_SEC) 동안은 바로 실패로 처리한다.
(부르는 쪽은 AIError를 잡아서 규칙 기반 결과로 대체한다)
"""
import json
import logging
import re
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from app import config

log = logging.getLogger("kkang.ai")

COOLDOWN_SEC = 60


class AIError(RuntimeError):
    """LLM 호출 실패 (서버 꺼짐 · 시간 초과 · 잘못된 응답). 부르는 쪽에서 규칙 기반으로 대체할 것."""


_lock = threading.Lock()
_down_until = 0.0
_last_error = ""


def _mark_down(reason: str) -> None:
    global _down_until, _last_error
    with _lock:
        _down_until = time.time() + COOLDOWN_SEC
        _last_error = reason
    log.warning("AI 서버 호출 실패 → %s초 동안 규칙 기반으로 대체: %s", COOLDOWN_SEC, reason)


def _mark_up() -> None:
    global _down_until, _last_error
    with _lock:
        _down_until = 0.0
        _last_error = ""


def _request(path: str, payload: Optional[dict], timeout: float, settings=None) -> dict:
    s = settings or config.AI
    if not s.base_url:
        raise AIError("AI_BASE_URL 이 설정되지 않았어요.")
    headers = {"Content-Type": "application/json"}
    if s.api_key:
        headers["Authorization"] = f"Bearer {s.api_key}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(s.base_url + path, data=data, headers=headers,
                                 method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:300]
        raise AIError(f"HTTP {exc.code}: {body}") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise AIError(f"{type(exc).__name__}: {exc}") from exc


def chat(messages: List[Dict[str, str]], *, json_mode: bool = False, temperature: Optional[float] = None,
         max_tokens: Optional[int] = None, settings=None) -> str:
    """메시지를 보내고 답변 텍스트를 돌려준다. 실패하면 AIError."""
    s = settings or config.AI
    if settings is None and time.time() < _down_until:
        raise AIError(f"AI 서버가 잠시 응답하지 않아 규칙 기반으로 대체 중이에요. ({_last_error})")
    payload: Dict[str, Any] = {
        "model": s.model, "messages": messages,
        "temperature": s.temperature if temperature is None else temperature,
        "max_tokens": max_tokens or s.max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        try:
            data = _request("/chat/completions", payload, s.timeout, s)
        except AIError as exc:
            # response_format을 모르는 서버도 있으니 한 번은 빼고 다시 시도
            if json_mode and str(exc).startswith("HTTP 4"):
                payload.pop("response_format", None)
                data = _request("/chat/completions", payload, s.timeout, s)
            else:
                raise
        content = data["choices"][0]["message"]["content"] or ""
    except (AIError, KeyError, IndexError, TypeError) as exc:
        if settings is None:
            _mark_down(str(exc)[:200])
        raise exc if isinstance(exc, AIError) else AIError(f"응답 형식이 달라요: {exc}") from exc
    if settings is None:
        _mark_up()
    # Qwen3 등 '생각 과정'을 <think> 태그로 내보내는 모델 대비
    return re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()


def parse_json(text: str) -> dict:
    """모델 답변에서 JSON 객체를 꺼낸다 (```json 코드 블록 · 앞뒤 설명 문장이 붙어도 OK)."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I)
    try:
        val = json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise AIError("답변에서 JSON을 찾지 못했어요.")
        try:
            val = json.loads(text[start:end + 1])
        except ValueError as exc:
            raise AIError(f"JSON 해석 실패: {exc}") from exc
    if not isinstance(val, dict):
        raise AIError("JSON 객체가 아니에요.")
    return val


def chat_json(messages: List[Dict[str, str]], **kw) -> dict:
    return parse_json(chat(messages, json_mode=True, **kw))


def status(timeout: float = 3.0) -> dict:
    """AI 서버 연결 확인 (관리자 상태 화면용). 예외를 던지지 않는다."""
    s = config.AI
    info = {"engine": s.engine, "model": s.model, "base_url": s.base_url or None, "enabled": s.llm_enabled,
            "cooling_down": time.time() < _down_until, "last_error": _last_error or None}
    if not s.llm_enabled:
        info["ok"] = None
        info["note"] = "AI_ENGINE=rule (규칙 기반). LLM을 쓰려면 .env 에 AI_ENGINE=llm 과 AI_BASE_URL 을 설정하세요."
        return info
    try:
        data = _request("/models", None, timeout, s)
        models = [m.get("id") for m in data.get("data", []) if isinstance(m, dict)]
        info.update(ok=True, server_models=models[:20], model_available=(s.model in models) if models else None)
    except AIError as exc:
        info.update(ok=False, error=str(exc)[:300])
    return info
