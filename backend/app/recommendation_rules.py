"""Versioned recommendation rules. All decisions use pinned, first-attempt evidence."""

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel


Level = Literal["beginner", "basic", "intermediate"]
LEVELS = ("beginner", "basic", "intermediate")
RULES_VERSION = "first-attempt-v1"
WINDOW_SIZE = 8
WINDOW_DAYS = 30


@dataclass
class Candidate:
    slug: str
    version: int
    title: str
    level: Level
    concepts: tuple[str, ...]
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
    action: Literal["start", "continue", "review"]
    reasonCode: Literal["promote", "practice_concept", "same_level", "continue_step", "review_step"]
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


def decide(initial_level, current, projects, candidates, recent):
    """recent contains the newest eligible distinct questions, first submission only."""
    evidence = _evidence(recent, current, projects)
    seen = {p.slug for p in projects}
    unseen = [p for p in candidates if p.slug not in seen]
    same_level = [p for p in unseen if p.level == current.level]
    count = evidence.recentQuestions
    correct = evidence.firstCorrect
    weak = evidence.weakConceptId
    can_promote = (
        current.complete and count >= 4 and 4 * correct >= 3 * count
        and evidence.correctConceptCount >= 2 and current.level != LEVELS[-1]
    )
    target = None
    continuing_practice = bool(weak and current.practice_concept == weak and not current.complete)
    if weak:
        # Prefer a project focused on this concept over a broad project that mentions it.
        if not continuing_practice:
            target = min((p for p in same_level if weak in p.concepts),
                         key=lambda p: (len(p.concepts), p.slug, -p.version), default=None)
        code = "practice_concept"
        misses = sum(not a.correct and a.concept is not None and a.concept.id == weak for a in recent)
        reason = f"‘{evidence.weakConceptTerm}’ 문항 {misses}개를 첫 시도에 틀렸습니다."
        if target:
            reason += f" ‘{target.title}’에서 이 개념을 다시 연습해 보세요."
    elif can_promote:
        higher = LEVELS[LEVELS.index(current.level) + 1]
        target = min((p for p in unseen if p.level == higher),
                     key=lambda p: (-len(p.concepts), p.slug, -p.version), default=None)
        code = "promote"
        terms = sorted({a.concept.id: a.concept.term for a in recent if a.correct and a.concept}.values())
        reason = (f"프로젝트를 완료했고 최근 {count}문항 중 {correct}문항을 첫 시도에 맞혔습니다. "
                  f"‘{terms[0]}’, ‘{terms[1]}’ 개념을 적용해 다음 수준에 도전할 수 있습니다.")
    else:
        code = "same_level"
        if count == 0:
            reason = f"최근 {WINDOW_DAYS}일 동안 처음 풀어 본 문항이 없어 현재 수준을 유지합니다."
        elif count < 4:
            reason = f"최근 처음 풀어 본 문항이 {count}개라서 현재 수준에서 조금 더 연습합니다."
        else:
            reason = f"최근 {count}문항에서 첫 시도 정답은 {correct}개입니다. 현재 수준에서 학습을 이어갑니다."

    if current.complete and target is None and not weak:
        target = min(same_level, key=lambda p: (-len(p.concepts), p.slug, -p.version), default=None)
        if can_promote and target is not None:
            code = "same_level"
            reason = "지금 시작할 수 있는 다음 수준 프로젝트가 없어 현재 수준의 새 프로젝트를 추천합니다."

    common = dict(rulesVersion=RULES_VERSION, initialLevel=initial_level, currentLevel=current.level,
                  evidence=evidence)
    if target:
        return Decision(**common, targetLevel=target.level, action="start", reasonCode=code,
                        reason=reason, projectSlug=target.slug, projectVersion=target.version,
                        projectTitle=target.title, isSample=target.is_sample, stepId=None, stepTitle=None)

    pin = current
    if weak and not continuing_practice:
        attempt = next(a for a in recent if a.concept and a.concept.id == weak and not a.correct)
        pin = next(p for p in projects if (p.slug, p.version) == (attempt.project_slug, attempt.version))
        step = next(s for s in pin.steps if s[0] == attempt.step_id)
        action, code = "review", "review_step"
        reason += f" 같은 개념의 새 연습 프로젝트가 없어 ‘{step[1]}’ 단계를 다시 풀어 보세요."
    elif current.complete:
        step = current.steps[-1]
        action, code = "review", "review_step"
        reason = "추천할 새 프로젝트가 없어 완료한 프로젝트의 마지막 단계를 복습합니다."
    else:
        step = next(s for s in current.steps if not s[2])
        action, code = "continue", "continue_step"
        reason += f" 이어서 ‘{step[1]}’ 단계를 풀어 보세요."
    return Decision(**common, targetLevel=current.level, action=action, reasonCode=code, reason=reason,
                    projectSlug=pin.slug, projectVersion=pin.version, projectTitle=pin.title,
                    isSample=pin.is_sample, stepId=step[0], stepTitle=step[1])
