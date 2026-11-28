"""
코드 과제 AI 힌트. AI가 꺼져 있거나 실패하면 과제에 미리 적어 둔 힌트(task['hints'])로 대체한다.

    from app.ai.hints import task_hint
    task_hint(task, code="def f(nums): ...", error="IndexError ...", level=1)
    → {"hint": "...", "concept": "...", "line": 3 | None, "level": 1, "engine": "llm:..." | "rule"}
"""
import logging
from typing import Any, Dict

from app import config
from app.ai import client, prompts

log = logging.getLogger("kkang.ai")


def _rule_hint(task: Dict[str, Any], level: int) -> Dict[str, Any]:
    hints = task.get("hints") or ["문제 설명을 한 줄씩 다시 읽고, 입력이 비어 있거나 하나뿐인 경우부터 손으로 따라가 보세요."]
    return {"hint": hints[min(level, len(hints)) - 1], "concept": task.get("concept") or "", "line": None,
            "level": level, "engine": "rule"}


def task_hint(task: Dict[str, Any], code: str, error: str = "", level: int = 1) -> Dict[str, Any]:
    level = max(1, min(3, int(level or 1)))
    if not config.AI.llm_enabled or not (code or "").strip():
        return _rule_hint(task, level)
    try:
        data = client.chat_json(prompts.hint_messages(task, code, error, level), max_tokens=400)
        hint = str(data.get("hint") or "").strip()
        if not hint:
            raise client.AIError("빈 힌트")
        line = data.get("line")
        return {"hint": hint[:600], "concept": str(data.get("concept") or "").strip()[:40],
                "line": line if isinstance(line, int) and line > 0 else None,
                "level": level, "engine": f"llm:{config.AI.model}"}
    except client.AIError as exc:
        log.info("AI 힌트 실패 → 과제 기본 힌트: %s", exc)
        out = _rule_hint(task, level)
        out["engine"] = "rule (AI 연결 실패로 대체)"
        return out
