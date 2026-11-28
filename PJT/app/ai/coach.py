"""
LLM(Qwen 등)을 쓰는 AI 코치. 응답 모양은 규칙 기반 코치(app/coach.py RuleBasedCoach)와 똑같다.

- 말로 설명하기: 내용 점수(개념·구조·정확성)는 LLM이, 전달력(길이·군말·말 빠르기)은 규칙으로 잰다.
- LLM 호출이 실패하면 규칙 기반 결과를 그대로 돌려준다 (engine 값으로 어느 쪽인지 구분됨).
- 수준 판정·학습법 추천(recommend)은 학습 기록 숫자로 계산하는 게 더 정확해서 규칙 기반을 그대로 쓴다.
"""
import logging
from typing import Any, Dict, List

from app import config
from app.ai import client, prompts
from app.coach import RuleBasedCoach

log = logging.getLogger("kkang.ai")


def _clamp_int(v: Any, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(round(float(v)))))
    except (TypeError, ValueError):
        raise client.AIError(f"점수가 숫자가 아니에요: {v!r}")


def _str_list(v: Any, limit: int) -> List[str]:
    if not isinstance(v, list):
        return []
    return [str(x).strip()[:200] for x in v if str(x).strip()][:limit]


class LLMCoach(RuleBasedCoach):
    def __init__(self, settings=None):
        self.settings = settings  # None이면 config.AI (벤치마크 스크립트는 모델별 설정을 넘긴다)

    @property
    def name(self) -> str:
        s = self.settings or config.AI
        return f"llm:{s.model}"

    def evaluate_speech(self, topic: Dict[str, Any], transcript: str, duration_sec: float) -> Dict[str, Any]:
        base = super().evaluate_speech(topic, transcript, duration_sec)
        base["engine"] = "rule"
        if not base["words"]:
            return base
        try:
            data = client.chat_json(prompts.speech_messages(topic, transcript), settings=self.settings)
            return self._merge(topic, base, data)
        except client.AIError as exc:
            log.info("말로 설명하기 LLM 채점 실패 → 규칙 기반: %s", exc)
            base["engine"] = "rule (AI 연결 실패로 대체)"
            return base

    def _merge(self, topic: Dict[str, Any], base: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        bd = base["breakdown"]
        concept = _clamp_int(data.get("concept"), 0, bd["concept"]["max"])
        structure = _clamp_int(data.get("structure"), 0, bd["structure"]["max"])
        accuracy = _clamp_int(data.get("accuracy"), 0, bd["accuracy"]["max"])
        delivery = bd["delivery"]["score"]  # 길이·군말·말 빠르기는 규칙으로 잰 값이 더 믿을 만함
        score = concept + structure + accuracy + delivery

        names = [g["name"] for g in topic["groups"]]
        covered = [n for n in _str_list(data.get("covered"), 20) if n in names]
        missing = [n for n in names if n not in covered]
        if not covered and not _str_list(data.get("missing"), 20):
            covered, missing = base["covered"], base["missing"]  # 항목 이름을 못 맞추면 규칙 결과 사용

        # 전달력 관련 조언(군말·속도·길이)은 규칙 쪽 문장을 이어 붙인다
        delivery_notes = [m for m in base["improvements"] if any(k in m for k in ("군말", "빨라요", "짧아요", "길어요"))]
        improvements = (_str_list(data.get("improvements"), 4) + delivery_notes)[:6]
        strengths = _str_list(data.get("strengths"), 3) or base["strengths"]

        out = dict(base)
        out.update({
            "score": score,
            "grade": "S" if score >= 90 else "A" if score >= 75 else "B" if score >= 55 else "C",
            "breakdown": {**bd,
                          "concept": {**bd["concept"], "score": concept},
                          "structure": {**bd["structure"], "score": structure},
                          "accuracy": {**bd["accuracy"], "score": accuracy}},
            "covered": covered, "missing": missing,
            "strengths": strengths, "improvements": improvements or base["improvements"],
            "follow_up": str(data.get("follow_up") or "").strip()[:200] or None,
            "engine": self.name,
        })
        return out
