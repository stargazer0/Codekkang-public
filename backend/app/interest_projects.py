"""Locally authored, version-pinned projects for optional learner interests."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Scenario:
    title: str
    setup: str
    measure: str


# Each pack contains a starting index and three scenarios in lesson order. Start
# with the product that fits the topic: a scoreboard for baseball, a setlist for music.
# All student text stays in display fields. Executable exercises come from the fixed lessons below.
THEMES = (
    (("야구", "baseball", "kbo", "mlb"), 0, (
        Scenario("이닝 전광판", "홈팀과 원정팀이 각 이닝에 낸 득점을 입력해 두 팀의 총점과 홈팀 기준 점수 차를 전광판에 띄웁니다.", "이닝 득점"),
        Scenario("강타자의 하이라이트 필름", "경기마다 한 타자의 총루타를 기록합니다. 편집자에게 기준 이상을 기록한 경기 수와 그중 총루타가 가장 높았던 첫 경기 번호를 건넵니다.", "경기별 총루타"),
        Scenario("불펜 투구 계획표", "투수 코치가 순서대로 배치한 훈련 묶음마다 필요한 투구 수가 있습니다. 오늘의 투구 한도 안에서 끝낼 수 있는 훈련 수와 남는 투구 수를 표시합니다.", "훈련별 투구 수"),
    )),
    (("음악", "밴드", "노래", "공연", "뮤지컬", "music", "k-pop", "kpop"), 2, (
        Scenario("앵코르 투표판", "공연 중 두 앵코르 후보곡에 들어온 구간별 투표를 집계해 후보별 총득표와 첫 후보의 표 차를 무대 뒤에 띄웁니다.", "구간 득표"),
        Scenario("라이브 음반 선곡표", "트랙마다 관객의 앵코르 요청 수를 담습니다. 수록 기준을 채운 트랙 수와 요청이 가장 많았던 첫 트랙 번호를 음반 제작자에게 전달합니다.", "트랙별 요청 수"),
        Scenario("막차 전 세트리스트", "공연 종료 시각까지 연주할 수 있는 시간이 정해져 있습니다. 정해진 순서대로 완주할 곡 수와 남는 시간을 알려줍니다.", "곡 길이(분)"),
    )),
    (("우주", "천문", "행성", "별자리", "천체", "astronomy", "space"), 1, (
        Scenario("유성우 관측 상황판", "동쪽 관측소와 서쪽 관측소에서 시간대별로 센 유성 수를 더해 두 관측소의 합계와 동쪽 기준 차이를 상황판에 표시합니다.", "시간대별 유성 수"),
        Scenario("별똥별 관측 일지", "관측 구간별로 유성 수를 기록해 관측 기준을 채운 구간 수와 가장 많은 유성이 보인 첫 구간 번호를 표시합니다.", "구간별 유성 수"),
        Scenario("밤하늘 촬영 일정표", "해가 뜨기까지 남은 시간에 성단을 순서대로 촬영합니다. 끝낼 수 있는 촬영 수와 남은 노출 시간을 계산합니다.", "촬영 시간(분)"),
    )),
    (("요리", "베이킹", "음식", "제과", "카페", "커피", "cooking", "baking"), 2, (
        Scenario("팝업 식당 주문판", "메뉴 두 가지의 시간대별 주문을 모아 메뉴별 총주문과 첫 메뉴 기준 차이를 조리대에 표시합니다.", "시간대별 주문 수"),
        Scenario("디저트 시식회 인기상", "테이블별 추천 스티커 수를 기록해 본선 기준을 채운 테이블 수와 가장 인기 있던 첫 테이블 번호를 뽑습니다.", "테이블별 스티커 수"),
        Scenario("마감 전 오븐 일정표", "한 번에 한 판씩 주문 순서대로 굽습니다. 마감까지 구울 수 있는 판 수와 남는 오븐 시간을 알려줍니다.", "한 판 굽는 시간(분)"),
    )),
    (("게임", "이스포츠", "gaming", "esports", "game"), 2, (
        Scenario("레이드 보급 상황판", "두 파티가 각 방에서 모은 회복 물약 수를 더해 파티별 보급량과 첫 파티 기준 차이를 표시합니다.", "방별 물약 수"),
        Scenario("보스전 명장면 편집기", "전투 구간마다 연속 타격 수를 기록합니다. 하이라이트 기준을 채운 구간 수와 최고 연속 타격의 첫 구간 번호를 구합니다.", "구간별 연속 타격 수"),
        Scenario("던전 횃불 원정표", "다음 방에 들어가려면 방마다 정해진 횃불 수가 필요합니다. 경로를 따라 끝까지 탐색할 수 있는 방 수와 남은 횃불 수를 표시합니다.", "방별 횃불 소모량"),
    )),
    (("축구", "농구", "배구", "스포츠", "football", "soccer", "basketball"), 0, (
        Scenario("라이벌 슈팅 전광판", "두 팀이 슈팅 훈련에서 라운드마다 성공한 횟수를 모아 각 팀의 누적 성공 수와 첫 팀 기준 차이를 전광판에 띄웁니다.", "라운드별 성공 수"),
        Scenario("훈련 베스트 컷", "세션마다 성공한 패스 수를 기록해 훈련 기준을 채운 세션 수와 패스 성공이 가장 많았던 첫 세션 번호를 고릅니다.", "세션별 패스 성공 수"),
        Scenario("휘슬 전 훈련 계획표", "정해진 훈련 목록을 순서대로 진행합니다. 종료 휘슬 전까지 끝낼 훈련 수와 남은 시간을 계산합니다.", "훈련 시간(분)"),
    )),
    (("그림", "사진", "영상", "미술", "영화", "디자인", "photo", "photography", "cinema", "art"), 1, (
        Scenario("작품 투표 전시판", "두 작품에 회차마다 들어온 관객 표를 집계해 작품별 득표와 첫 작품 기준 차이를 전시장에 표시합니다.", "회차별 득표"),
        Scenario("관객이 고른 명장면", "장면마다 받은 관객 표를 입력해 상영 기준을 채운 장면 수와 가장 인기 있는 첫 장면 번호를 고릅니다.", "장면별 득표"),
        Scenario("미니 상영회 편성표", "작품 소개 영상을 프로그램 순서대로 재생합니다. 상영 시간 안에 끝까지 틀 수 있는 영상 수와 남은 시간을 표시합니다.", "영상 길이(분)"),
    )),
    (("여행", "캠핑", "산책", "등산", "travel", "hiking"), 2, (
        Scenario("탐험대 걸음 기록판", "두 탐험대의 구간별 걸음 수를 합쳐 누적 걸음과 첫 탐험대 기준 차이를 구합니다.", "구간별 걸음 수"),
        Scenario("전망대 탐방 수첩", "전망대별로 관찰한 새의 수를 담아 탐방 기준을 채운 지점 수와 가장 많은 새를 본 첫 지점 번호를 표시합니다.", "지점별 관찰 수"),
        Scenario("일몰 전 산책 경로표", "해가 지기 전에 예정된 경로를 따라 걷습니다. 완주 가능한 구간 수와 여유 시간을 구합니다.", "구간 소요 시간(분)"),
    )),
)

WORKSHOP = (
    Scenario("체험전 현장 집계판", "이 관심사로 체험 부스 두 곳을 열었습니다. 회차별 방문객 수를 모아 부스별 총방문객과 첫 부스 기준 차이를 집계합니다.", "회차별 방문객 수"),
    Scenario("동아리 전시 인기상", "이 관심사를 소개하는 작품마다 추천 스티커를 받습니다. 인기상 기준을 채운 작품 수와 스티커가 가장 많았던 첫 작품 번호를 뽑습니다.", "작품별 스티커 수"),
    Scenario("하루 체험 코스 설계기", "이 관심사를 처음 접하는 친구를 위해 순서가 정해진 활동을 준비합니다. 주어진 시간 안에 끝낼 활동 수와 남는 시간을 구합니다.", "활동 시간(분)"),
)


@dataclass(frozen=True)
class Exercise:
    id: str
    title: str
    concept_id: str
    concept: str
    hint: str
    function_task: str
    blank_task: str
    scaffold: str
    missing: str
    example: str
    tests: tuple[str, ...]

    def step(self, scenario, next_level):
        question_id = f"solve-{self.id}"
        if next_level == "BEGINNER":
            code = self.scaffold
            quiz = dict(id=question_id, kind="blank", prompt=self.blank_task, answer=self.missing)
        else:
            code = self.example
            quiz = dict(id=question_id, kind="function", prompt=self.function_task,
                        signature=self.scaffold.splitlines()[0], tests=list(self.tests),
                        answer=self.scaffold.replace("___", self.missing))
        return dict(id=self.id, title=self.title, conceptId=self.concept_id, code=code,
                    concept=f"{scenario.measure} · {self.concept}", hint=self.hint, quiz=quiz)


SCOREBOARD = (
    Exercise("total", "한쪽 기록을 합산하기", "accumulation",
             "목록의 각 값은 한 구간의 기록입니다. 모두 더하면 처음부터 지금까지의 누적 기록이 됩니다.",
             "빈 목록에서도 합계가 0이 되는 파이썬 내장 함수를 떠올려 보세요.",
             "구간별 기록 values가 주어지면 합계를 반환하는 total을 작성하세요. 빈 목록의 합계는 0입니다.",
             "한쪽 기록 [0, 2, 1]을 3으로 합산하도록 ___에 내장 함수 이름을 입력하세요.",
             "def total(values):\n    return ___(values)", "sum", "total([0, 2, 1])  # 3",
             ("assert total([]) == 0", "assert total([3]) == 3", "assert total([0, 2, 1]) == 3",
              "assert total([1, 0, 4, 2]) == 7")),
    Exercise("margin", "어느 쪽이 얼마나 앞서는지 구하기", "arithmetic",
             "두 누적값의 차이는 첫 번째 쪽이 앞서면 양수, 뒤지면 음수, 같으면 0입니다.",
             "두 값의 순서를 바꾸면 차이의 부호도 달라집니다.",
             "양쪽의 누적값 first와 second를 받아 첫 번째 쪽 기준의 차이를 반환하는 margin을 작성하세요.",
             "첫 번째 쪽이 3, 두 번째 쪽이 5일 때 -2가 나오도록 ___에 연산자를 입력하세요.",
             "def margin(first, second):\n    return first ___ second", "-", "margin(3, 5)  # -2",
             ("assert margin(3, 5) == -2", "assert margin(0, 0) == 0", "assert margin(6, 1) == 5",
              "assert margin(0, 2) == -2")),
    Exercise("board", "합계와 차이를 한 화면에 담기", "variables",
             "앞서 구한 양쪽 합계를 이름에 담아 두면 출력할 때도, 차이를 계산할 때도 같은 값을 읽을 수 있습니다.",
             "마지막 칸은 첫 번째 쪽 기준입니다. [3, 2, 1]에서 1을 만드는 식을 확인해 보세요.",
             "board(first, second)에 두 기록 목록을 받아 [첫 합계, 둘째 합계, 첫 합계에서 둘째 합계를 뺀 값]을 반환하세요. 빈 목록의 합계는 0입니다.",
             "마지막 칸에 첫 번째 쪽 기준 차이가 표시되도록 ___에 빼야 할 변수 이름을 입력하세요.",
             "def board(first, second):\n    a = sum(first)\n    b = sum(second)\n    return [a, b, a - ___]", "b",
             "board([0, 2, 1], [1, 0, 1])  # [3, 2, 1]",
             ("assert board([], []) == [0, 0, 0]", "assert board([0, 2, 1], [1, 0, 1]) == [3, 2, 1]",
              "assert board([0, 2], [2, 2]) == [2, 4, -2]", "assert board([1, 1], [0, 2]) == [2, 2, 0]")),
)

HIGHLIGHTS = (
    Exercise("qualifies", "기준과 같은 기록도 선발하기", "branching",
             "기록이 기준과 같아도 선발합니다. 비교식은 선발 여부를 참 또는 거짓으로 반환합니다.",
             "값 4를 기준 4와 비교했을 때 결과가 참이어야 합니다.",
             "정수 value가 기준 limit 이상이면 True, 미만이면 False를 반환하는 qualifies를 작성하세요.",
             "기록을 기준 이상부터 포함하도록 ___에 비교 연산자를 입력하세요.",
             "def qualifies(value, limit):\n    return value ___ limit", ">=", "qualifies(4, 4)  # True",
             ("assert qualifies(4, 4) == True", "assert qualifies(5, 4) == True",
              "assert qualifies(3, 4) == False", "assert qualifies(0, 1) == False")),
    Exercise("first-best", "처음 나온 최고 기록의 번호 찾기", "branching",
             "목록의 위치는 0부터 시작하지만 관객에게 보여줄 번호는 1부터 시작합니다. 동점이면 먼저 나온 번호를 유지합니다.",
             "새 값이 기존 최고 기록보다 클 때만 최고 위치를 바꿉니다.",
             "values에서 가장 큰 값이 처음 나온 번호(1부터)를 반환하는 first_best를 작성하세요. 빈 목록이면 0입니다.",
             "같은 최고 기록이 두 번 나와도 첫 번호를 유지하도록 ___에 비교 연산자를 입력하세요.",
             "def first_best(values):\n    if not values:\n        return 0\n    best = 0\n    for i in range(1, len(values)):\n        if values[i] ___ values[best]:\n            best = i\n    return best + 1",
             ">", "first_best([2, 6, 6])  # 2",
             ("assert first_best([]) == 0", "assert first_best([2, 6, 6]) == 2",
              "assert first_best([0]) == 1", "assert first_best([4, 3, 7]) == 3")),
    Exercise("highlights", "선발 수와 대표 번호 발표하기", "accumulation",
             "선발된 기록 수와 대표 번호를 나란히 돌려줍니다. 아무도 기준에 닿지 못하면 두 값 모두 0입니다.",
             "선발 수를 셌어도 최고 기록이 처음 나온 위치를 따로 기억해야 합니다.",
             "highlights(values, limit)에서 기준 이상인 기록 수와 그중 최고 기록의 첫 번호(1부터)를 [수, 번호]로 반환하세요. 선발한 기록이 없으면 [0, 0]입니다.",
             "목록 위치 i를 화면에 표시할 번호로 바꾸도록 마지막 ___에 더할 정수를 입력하세요.",
             "def highlights(values, limit):\n    count = 0\n    best = 0\n    for i in range(len(values)):\n        if values[i] >= limit:\n            count += 1\n            if count == 1 or values[i] > values[best]:\n                best = i\n    if count == 0:\n        return [0, 0]\n    return [count, best + ___]",
             "1", "highlights([3, 6, 6, 4], 4)  # [3, 2]",
             ("assert highlights([], 3) == [0, 0]", "assert highlights([1, 2], 3) == [0, 0]",
              "assert highlights([3, 6, 6, 4], 4) == [3, 2]", "assert highlights([2, 4, 7], 4) == [2, 3]",
              "assert highlights([0], 0) == [1, 1]")),
)

BUDGET = (
    Exercise("fits", "한 묶음을 끝낼 수 있는지 확인하기", "branching",
             "남은 자원과 필요한 양이 정확히 같아도 끝낼 수 있습니다.",
             "잔량보다 필요한 양이 크면 거짓, 같으면 참입니다.",
             "필요량 cost가 잔량 left 안에 들어오면 True를 반환하는 fits를 작성하세요. 두 값은 음이 아닌 정수입니다.",
             "필요량이 잔량 이하일 때 참이 되도록 ___에 비교 연산자를 입력하세요.",
             "def fits(cost, left):\n    return cost ___ left", "<=", "fits(5, 5)  # True",
             ("assert fits(5, 5) == True", "assert fits(3, 7) == True", "assert fits(5, 4) == False",
              "assert fits(1, 0) == False")),
    Exercise("leftover", "완료한 묶음의 소모량 반영하기", "accumulation",
             "완료한 묶음만 목록에 담아 처음 자원에서 소모량을 하나씩 빼면 남은 자원이 됩니다.",
             "처음에 자원 8이 있고 3을 썼다면 다음 잔량은 5입니다.",
             "처음 자원 budget에서 완료 목록 used의 양을 모두 차감하는 leftover를 작성하세요. 소모량 합은 처음 자원 이하입니다.",
             "완료한 묶음의 소모량을 잔량에서 차감하도록 ___에 복합 대입 연산자를 입력하세요.",
             "def leftover(budget, used):\n    left = budget\n    for cost in used:\n        left ___ cost\n    return left",
             "-=", "leftover(8, [3, 2])  # 3",
             ("assert leftover(0, []) == 0", "assert leftover(7, []) == 7", "assert leftover(8, [3, 2]) == 3",
              "assert leftover(9, [3, 2, 4]) == 0")),
    Exercise("plan", "정해진 순서로 최종 계획 짜기", "branching",
             "다음 묶음을 끝낼 수 없으면 그 자리에서 멈춥니다. 뒤의 짧은 묶음으로 건너뛰지 않습니다.",
             "필요량이 잔량을 넘는 순간에는 아직 그 묶음을 시작하지 않았습니다.",
             "plan(costs, budget)에 순서대로 필요한 양과 자원을 받아 [완료한 묶음 수, 남은 자원]을 반환하세요. 처음 부족해진 곳에서 멈춥니다. costs의 항목은 양의 정수입니다.",
             "남은 자원이 부족하면 그 자리에서 두 값을 돌려주도록 ___에 파이썬 키워드를 입력하세요.",
             "def plan(costs, budget):\n    done = 0\n    left = budget\n    for cost in costs:\n        if cost > left:\n            ___ [done, left]\n        left -= cost\n        done += 1\n    return [done, left]",
             "return", "plan([3, 4, 2], 6)  # [1, 3]",
             ("assert plan([], 7) == [0, 7]", "assert plan([3, 4, 2], 6) == [1, 3]",
              "assert plan([4, 1], 3) == [0, 3]", "assert plan([2, 2, 1], 4) == [2, 0]",
              "assert plan([1, 2, 3], 8) == [3, 2]")),
)

LESSONS = (SCOREBOARD, HIGHLIGHTS, BUDGET)
VARIANT_COUNT = len(LESSONS)
MAX_INTEREST_LENGTH = 200
PREVIEWS = (
    "양쪽 기록이 [0, 2, 1]과 [1, 0, 1]이면 [3, 2, 1]을 표시합니다. 마지막 1은 첫 번째 쪽이 앞선 양입니다.",
    "기준이 4이고 기록이 [3, 6, 6, 4]라면 세 기록이 선발되고 최고 기록이 처음 나온 번호는 2입니다. 결과는 [3, 2]입니다.",
    "한도가 6이고 순서대로 필요한 양이 [3, 4, 2]라면 첫 묶음만 끝냅니다. 결과 [1, 3]은 완료한 묶음 1개와 남은 자원 3을 뜻합니다.",
)


def _theme(name):
    folded = name.casefold()
    words = set(re.findall(r"[a-z]+(?:-[a-z]+)*", folded))
    for aliases, first, pack in THEMES:
        if any(alias in words if alias.isascii() else alias in folded for alias in aliases):
            return first, pack
    return 0, WORKSHOP


def build_project(interest: str, next_level: str, slug: str, sequence: int) -> dict:
    """Materialize one complete local edition. Sequence is per interest and learning level."""
    if next_level not in ("BEGINNER", "INTERMEDIATE") or not 0 <= sequence < VARIANT_COUNT:
        raise ValueError("Unsupported interest project level or sequence.")
    name = interest.strip()
    if not name or len(name) > MAX_INTEREST_LENGTH:
        raise ValueError(f"Provide an interest of 1 to {MAX_INTEREST_LENGTH} characters.")
    first, pack = _theme(name)
    variant = (first + sequence) % VARIANT_COUNT
    scenario = pack[variant]
    short_name = name if len(name) <= 60 else name[:59] + "…"
    return {
        "slug": slug, "version": 1, "title": f"{short_name} · {scenario.title}", "isSample": False,
        "nextLevel": next_level, "overview": f"‘{name}’ 프로젝트. {scenario.setup} {PREVIEWS[variant]}",
        "steps": [lesson.step(scenario, next_level) for lesson in LESSONS[variant]],
    }
