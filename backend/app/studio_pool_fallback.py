"""Prepare interest-themed Studio snapshots from locally authored exercises."""

from random import Random

from .integrations.coursework_runner import test_case
from .interest_projects import LESSONS, _theme
from .studio_content import _learning_project
from .studio_interest import candidate_topics


_CONCEPTS = {
    "accumulation": "누적 계산",
    "arithmetic": "산술 연산",
    "branching": "조건 분기",
    "variables": "변수 사용",
}

# Only the Studio display copy varies by scenario. The shared lessons supply
# the function signatures, reference code, and grading cases.
_SCORE = {
    "이닝 전광판": ("이닝", "홈팀", "원정팀", "득점"),
    "앵코르 투표판": ("공연 구간", "첫 번째 후보곡", "두 번째 후보곡", "득표 수"),
    "유성우 관측 상황판": ("시간대", "동쪽 관측소", "서쪽 관측소", "유성 수"),
    "팝업 식당 주문판": ("시간대", "첫 번째 메뉴", "두 번째 메뉴", "주문 수"),
    "레이드 보급 상황판": ("방", "첫 번째 파티", "두 번째 파티", "회복 물약 수"),
    "라이벌 슈팅 전광판": ("라운드", "첫 번째 팀", "두 번째 팀", "슈팅 성공 횟수"),
    "작품 투표 전시판": ("회차", "첫 번째 작품", "두 번째 작품", "득표 수"),
    "탐험대 걸음 기록판": ("구간", "첫 번째 탐험대", "두 번째 탐험대", "걸음 수"),
    "체험전 현장 집계판": ("회차", "첫 번째 부스", "두 번째 부스", "방문객 수"),
}

_HIGHLIGHTS = {
    "강타자의 하이라이트 필름": ("경기", "총루타", "하이라이트로 뽑을", "총루타가 가장 높은 경기"),
    "라이브 음반 선곡표": ("트랙", "앵코르 요청 수", "음반에 실을", "요청이 가장 많은 트랙"),
    "별똥별 관측 일지": ("관측 구간", "유성 수", "기준을 충족한", "유성이 가장 많이 보인 구간"),
    "디저트 시식회 인기상": ("테이블", "추천 스티커 수", "본선에 진출할", "스티커를 가장 많이 받은 테이블"),
    "보스전 명장면 편집기": ("전투 구간", "연속 타격 횟수", "편집에 넣을", "연속 타격이 가장 많은 구간"),
    "훈련 베스트 컷": ("훈련 세션", "패스 성공 횟수", "기준을 충족한", "패스 성공이 가장 많은 세션"),
    "관객이 고른 명장면": ("장면", "득표 수", "상영할", "최다 득표 장면"),
    "전망대 탐방 수첩": ("전망대", "관찰한 새의 수", "기준을 충족한", "새를 가장 많이 본 전망대"),
    "동아리 전시 인기상": ("작품", "추천 스티커 수", "인기상 후보가 될", "스티커를 가장 많이 받은 작품"),
}

_BUDGET = {
    "불펜 투구 계획표": ("훈련", "투구 가능 횟수", "훈련별 투구 횟수", "완료한 훈련의 투구 횟수", "회"),
    "막차 전 세트리스트": ("곡", "연주 시간", "곡 길이", "연주를 마친 곡의 길이", "분"),
    "밤하늘 촬영 일정표": ("촬영", "촬영 시간", "촬영에 걸리는 시간", "끝낸 촬영에 걸린 시간", "분"),
    "마감 전 오븐 일정표": ("오븐 작업", "오븐 사용 시간", "한 판 굽는 시간", "이미 구운 판에 걸린 시간", "분"),
    "던전 횃불 원정표": ("방", "횃불 수", "방마다 필요한 횃불 수", "지나온 방에서 쓴 횃불 수", "개"),
    "휘슬 전 훈련 계획표": ("훈련", "훈련 시간", "훈련에 걸리는 시간", "마친 훈련에 걸린 시간", "분"),
    "미니 상영회 편성표": ("소개 영상", "상영 시간", "소개 영상 길이", "재생을 마친 소개 영상의 길이", "분"),
    "일몰 전 산책 경로표": ("구간", "산책 가능 시간", "구간을 걷는 데 걸리는 시간", "이미 걸은 구간의 소요 시간", "분"),
    "하루 체험 코스 설계기": ("체험 활동", "체험 가능 시간", "활동에 걸리는 시간", "마친 활동에 걸린 시간", "분"),
}


def _score_copy(exercise, period, first, second, measure):
    if exercise == "total":
        return (
            f"{first} {measure} 합계 구하기",
            f"{period}마다 {first}의 {measure} 기록을 모아 합계를 구합니다.",
            f"{first}의 {period}별 {measure} 목록 values를 받아 합계를 반환하세요. 빈 목록의 합계는 0입니다.",
            f"{period}별 숫자를 모두 더합니다. 더할 숫자가 하나도 없으면 0입니다.",
        )
    if exercise == "margin":
        return (
            f"{first} 기준 {measure} 차이 구하기",
            f"{first} 기준으로 두 쪽의 총 {measure} 차이를 구합니다.",
            f"{first}의 총 {measure} first와 {second}의 총 {measure} second를 받아 first에서 second를 뺀 값을 반환하세요.",
            f"{first} 쪽 합계가 더 작으면 차이는 음수입니다.",
        )
    return (
        f"{first}·{second} {measure} 비교하기",
        f"{period}별 수치를 더해 각 {measure}의 합계와 {first} 기준 차이를 구합니다.",
        f"{first}의 {period}별 {measure} 목록 first와 {second}의 목록 second를 받습니다. "
        f"[{first} 합계, {second} 합계, {first} 합계에서 {second} 합계를 뺀 값]을 반환하세요. 빈 목록의 합계는 0입니다.",
        f"{first} 합계에서 {second} 합계를 빼면 목록의 마지막 값이 됩니다.",
    )


def _highlight_copy(exercise, item, measure, selection, best):
    if exercise == "qualifies":
        return (
            f"{item}별 {measure} 기준 확인하기",
            f"{item} 한 건의 {measure} 값이 최소 기준에 도달했는지 확인합니다.",
            f"입력은 {item} 한 건의 {measure} value와 최소 {measure} limit입니다. "
            "value가 limit 이상이면 True, 그보다 작으면 False를 반환하세요.",
            "입력 값이 최소 기준과 정확히 같아도 True입니다.",
        )
    if exercise == "first-best":
        return (
            f"{best} 번호 찾기",
            f"{item}별 {measure} 값을 비교해 {best} 번호를 찾습니다.",
            f"{item}별 {measure} 목록 values를 받아 가장 큰 값이 처음 나온 번호를 반환하세요. "
            "번호는 1부터 시작합니다. 빈 목록이면 0을 반환하세요.",
            "값이 같으면 앞서 기록한 번호를 그대로 둡니다.",
        )
    return (
        f"{selection} {item} 수와 {best} 번호 구하기",
        f"{item}별 {measure} 값을 비교해 {selection} {item} 수와 {best} 번호를 구합니다.",
        f"입력은 {item}별 {measure} 목록 values와 최소 {measure} limit입니다. "
        f"기준을 충족한 항목에서 [선정된 {item} 수, {best} 번호]를 반환하세요. "
        "번호는 1부터 시작하고, 동점이면 먼저 나온 번호를 선택합니다. 기준을 충족한 값이 없으면 [0, 0]을 반환하세요.",
        "값이 기준과 같아도 개수에 포함하고, 가장 큰 값이 처음 나온 번호를 함께 기억하세요.",
    )


def _budget_copy(exercise, item, budget, cost, used, unit):
    amount = f"남은 {budget}"
    if exercise == "leftover":
        return (
            f"{amount} 계산하기",
            f"{used} 목록의 합계를 배정된 {budget}에서 뺍니다. 계산 결과는 {amount}입니다.",
            f"배정된 {budget} budget과 {used} 목록 used를 받습니다. "
            f"모든 값의 단위는 {unit}입니다. 이미 사용한 양을 합쳐 배정량에서 뺀 뒤 {amount}에 해당하는 정수를 반환하세요. "
            "이미 사용한 양의 합은 배정량을 넘지 않습니다.",
            f"배정량이 8{unit}, 사용량이 3{unit}이면 반환값은 5입니다.",
        )
    return (
        f"{budget}에 맞춰 진행 범위 정하기",
        f"정해진 순서대로 진행할 수 있는 {item} 수를 세고 {amount}도 계산합니다.",
        f"진행 순서대로 기록한 {cost} 목록 costs와 배정된 {budget} budget을 받습니다. "
        f"필요한 양은 모두 {unit} 단위 양의 정수입니다. 다음 항목에 필요한 양이 남은 양보다 크면 즉시 멈추세요. "
        f"뒤 항목으로 건너뛰지 않고 [진행 가능한 {item} 수, {amount}]을 반환하세요.",
        f"다음 {item}에 필요한 양이 남은 양과 같아도 완료할 수 있습니다.",
    )


def _copy(scenario, exercise):
    if scenario.title in _SCORE:
        return _score_copy(exercise.id, *_SCORE[scenario.title])
    if scenario.title in _HIGHLIGHTS:
        return _highlight_copy(exercise.id, *_HIGHLIGHTS[scenario.title])
    return _budget_copy(exercise.id, *_BUDGET[scenario.title])


def _snapshot(topic, level, scenario, exercise):
    signature = exercise.scaffold.splitlines()[0]
    examples = [test_case(source) for source in exercise.tests]
    title, overview, instruction, hint = _copy(scenario, exercise)
    if level == "BEGINNER":
        instruction += f"\n힌트 · {hint}"
    core = {
        "title": f"{scenario.title} · {title}",
        "story": f"‘{topic}’ 프로젝트. {overview}",
        "intent": instruction,
        "concept": _CONCEPTS[exercise.concept_id],
        "starter": signature + "\n    pass",
        "functionName": examples[0][0],
        "cases": [{"args": args, "output": expected} for _, args, expected in examples],
    }
    project = _learning_project(core, topic, (), {"source": "verified-interest-exercises"})
    project["reason"] = f"검증된 연습 문제입니다. {project['reason']}"
    return project


def fallback_candidates(interest, level, seed):
    """Choose six different exercises and give each one its own interest."""
    random = Random(seed)
    selected = []
    for index, exercises in enumerate(LESSONS):
        # fits and qualifies both compare two numbers against a cutoff.
        distinct = [exercise for exercise in exercises if exercise.id != "fits"]
        selected.extend((index, exercise) for exercise in random.sample(distinct, 2))
    random.shuffle(selected)
    return [
        _snapshot(topic, level, _theme(topic)[1][index], exercise)
        for (index, exercise), topic in zip(selected, candidate_topics(interest, seed, len(selected)), strict=True)
    ]
