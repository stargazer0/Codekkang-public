"""Versioned recommendation rules. All decisions use pinned, first-attempt evidence."""

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from .level_check import CheckResult

Level = Literal["beginner", "basic", "intermediate"]
NextLevel = Literal["BEGINNER", "INTERMEDIATE"]
RULES_VERSION = "function-gate-v1"
WINDOW_SIZE = 8
WINDOW_DAYS = 30


@dataclass
class Candidate:
    slug: str
    version: int
    title: str
    level: Level
    concepts: tuple[str, ...]
    next_level: NextLevel
    is_sample: bool = True


@dataclass
class Enrollment:
    slug: str
    version: int
    title: str
    level: Level
    # Pinned document order. Each tuple is (step ID, title, completed).
    steps: list[tuple[str, str, bool]]
    practice_concept: str | None = None
    is_sample: bool = True

    @property
    def complete(self) -> bool:
        return bool(self.steps) and all(done for _, _, done in self.steps)


class Evidence(BaseModel):
    recentQuestions: int
    firstCorrect: int
    conceptCount: int
    correctConceptCount: int
    completedProjects: int
    currentCompletedSteps: int
    currentTotalSteps: int
    weakConceptId: str | None
    weakConceptTerm: str | None
    weakConceptMissBalance: int


class Decision(BaseModel):
    rulesVersion: str
    initialLevel: Level
    currentLevel: Level
    targetLevel: Level
    nextLevel: NextLevel | None
    assessment: CheckResult | None
    action: Literal["start", "continue", "review", "assess"]
    reasonCode: Literal["function_required", "function_passed", "default_beginner", "practice_concept",
                        "continue_step", "review_step", "interest_project"]
    reason: str
    projectSlug: str
    projectVersion: int
    projectTitle: str
    isSample: bool
    stepId: str | None
    stepTitle: str | None
    evidence: Evidence


def _evidence(recent, current, projects):
    balances = defaultdict(int)
    terms = {}
    last_miss = {}
    correct_concepts = set()
    # A new independent success on a concept offsets one previous first-attempt miss.
    for index, attempt in enumerate(reversed(recent)):
        if attempt.concept is None:
            continue
        concept = attempt.concept.id
        terms[concept] = attempt.concept.term
        if attempt.correct:
            correct_concepts.add(concept)
            balances[concept] = max(0, balances[concept] - 1)
        else:
            balances[concept] += 1
            last_miss[concept] = index
    weak = max(
        (c for c in last_miss if balances[c] >= 2),
        key=lambda c: (balances[c], last_miss[c], c), default=None,
    )
    return Evidence(
        recentQuestions=len(recent), firstCorrect=sum(a.correct for a in recent),
        conceptCount=len(terms), correctConceptCount=len(correct_concepts),
        completedProjects=sum(p.complete for p in projects if p.level == current.level),
        currentCompletedSteps=sum(done for _, _, done in current.steps), currentTotalSteps=len(current.steps),
        weakConceptId=weak, weakConceptTerm=terms.get(weak), weakConceptMissBalance=balances.get(weak, 0),
    )


def decide(initial_level, current, projects, candidates, recent, assessment=None):
    """Evaluate the next assignment without changing any existing enrollment."""
    evidence = _evidence(recent, current, projects)
    if assessment is not None:
        next_level = "INTERMEDIATE" if assessment["qualified"] else "BEGINNER"
    elif "intermediate" in (initial_level, current.level):
        next_level = None
    else:
        next_level = "BEGINNER"

    common = dict(rulesVersion=RULES_VERSION, initialLevel=initial_level, currentLevel=current.level,
                  nextLevel=next_level, assessment=assessment, evidence=evidence)
    weak = evidence.weakConceptId
    pin = current
    if current.complete and next_level is None:
        return Decision(**common, targetLevel=current.level, action="assess", reasonCode="function_required",
                        reason="다음 프로젝트의 수준을 정하려면 짧은 함수 작성 평가를 풀어 주세요.",
                        projectSlug=pin.slug, projectVersion=pin.version, projectTitle=pin.title,
                        isSample=pin.is_sample, stepId=None, stepTitle=None)

    if current.complete:
        seen = {p.slug for p in projects}
        eligible = [p for p in candidates if p.slug not in seen and p.next_level == next_level]
        focused = [p for p in eligible if weak and weak in p.concepts]
        if focused:
            target = min(focused, key=lambda p: (len(p.concepts), p.slug, -p.version))
            code = "practice_concept"
            reason = f"‘{evidence.weakConceptTerm}’에서 오답이 반복되어 ‘{target.title}’에서 다시 연습합니다."
        elif eligible:
            target = min(eligible, key=lambda p: (-len(p.concepts), p.slug, -p.version))
            if next_level == "INTERMEDIATE":
                code = "function_passed"
                reason = "함수 작성 평가를 통과해 주요 함수를 직접 구현하는 중급 프로젝트를 추천합니다."
            else:
                code = "default_beginner"
                reason = ("함수 작성 평가 결과에 따라 빈칸을 채우며 연습하는 초급 프로젝트를 추천합니다."
                          if assessment else "다음 프로젝트는 코드 빈칸을 채우며 연습하는 초급부터 추천합니다.")
        else:
            target = None
        if target:
            return Decision(**common, targetLevel=target.level, action="start", reasonCode=code,
                            reason=reason, projectSlug=target.slug, projectVersion=target.version,
                            projectTitle=target.title, isSample=target.is_sample, stepId=None, stepTitle=None)

    if weak and (current.complete or current.practice_concept != weak):
        miss = next(a for a in recent if a.concept and a.concept.id == weak and not a.correct)
        pin = next(p for p in projects if (p.slug, p.version) == (miss.project_slug, miss.version))
        step = next(s for s in pin.steps if s[0] == miss.step_id)
        action, code = "review", "review_step"
        reason = f"‘{evidence.weakConceptTerm}’에서 오답이 반복되어 ‘{step[1]}’ 단계를 복습합니다."
    elif current.complete:
        step = current.steps[-1]
        action, code = "review", "review_step"
        reason = "해당 수준의 새 프로젝트가 없어 완료한 프로젝트의 마지막 단계를 복습합니다."
    else:
        step = next(s for s in current.steps if not s[2])
        action, code = "continue", "continue_step"
        reason = f"현재 프로젝트의 ‘{step[1]}’ 단계부터 이어서 학습합니다."
    return Decision(**common, targetLevel=pin.level, action=action, reasonCode=code, reason=reason,
                    projectSlug=pin.slug, projectVersion=pin.version, projectTitle=pin.title,
                    isSample=pin.is_sample, stepId=step[0], stepTitle=step[1])
