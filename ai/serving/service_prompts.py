# 코드깡 서비스용 프롬프트 (Qwen3.8-27B)
#
# 시스템 프롬프트 4개와 사용자 메시지 조립 함수. 대기 프로그램(ai_server.py)이 쓴다.
# 이 파일이 원본이다. ~/bench/service_prompts.py 는 재검증(reval.py)용 사본이라, 벤치로 다시 재려면 이 파일을 복사해 간다.
# 원문은 docgen/service.js(서비스용 Word 문서)와 같다. 프롬프트를 고치면 두 곳을 함께 고친다.
# 입력 값의 형식은 코드깡_AWS_학과서버_요청형식.docx 의 요청 JSON 과 같다.
import ast, json, os, random, threading

SYS_GEN = """너는 파이썬 학습 서비스 '코드깡'의 문제 출제 AI다. 학습자의 관심사(게임, 투두리스트 같은 주제) 속 상황을 배경으로, '연습 개념'을 익히는 함수 문제 하나를 만든다.
규칙:
- '연습 개념'에 개념 이름이 주어지면 그 개념을 그대로 쓴다. '연습 개념'이 자동이면 네가 '개념 목록'에서 하나 고른다: 학습자 수준에 맞는 개념을 고르고, '최근 틀린 개념'이 있으면 그중 하나를 우선 고르고, '최근 연습한 개념'과 겹치지 않게 고른다. 어느 경우든 연습 개념 이름을 concept 에 그대로 쓴다.
- 관심사 속 상황을 배경으로 함수 하나를 설계한다. 함수 이름과 매개변수는 영어로, 설명은 한국어로 쓴다.
- '문제 유형'에 맞춰 함수가 할 일을 정한다. 유형이 연습 개념과 잘 맞지 않으면 연습 개념을 지키는 선에서 그 유형에 가장 가깝게 만든다. 관심사 속 상황은 가장 먼저 떠오르는 뻔한 소재를 피하고, 구체적인 장면 하나를 직접 정한다.
- 함수 본문 길이는 수준에 맞춘다: 입문 5~15줄, 중급 10~30줄.
- 정답 함수는 고른 연습 개념을 실제로 사용해 구현한다.
- story 는 학습자에게 보여 줄 문제 지문이다. 관심사 상황과 함수가 할 일을 2~4문장으로 쓴다.
- signature 는 def 줄과 docstring 이다. docstring 에는 할 일, 매개변수, 반환값, 예시 2개를 쓴다.
- solution 은 signature 를 그대로 포함한 정답 함수 전체다. print 와 input 을 쓰지 않고, 표준 라이브러리만 쓰며 Python 3.9 에서 실행되어야 한다.
- blank_text 는 solution 안에서 연습 개념이 가장 잘 드러나는 한 줄을 글자 그대로 옮겨 쓴 것이다 (들여쓰기는 빼도 된다). def 줄, docstring, 빈 줄, 주석은 고르지 않는다.
- tests 는 함수를 검사하는 한 줄짜리 assert 문 5~8개다. 빈 입력·0·경계값 같은 특수한 경우를 하나 이상 넣는다.
- 목록의 중복 제거·정렬·순서 유지 조건은 반환값을 주어로 한 문장에 쓴다 (예: "반환하는 목록은 중복 없이 처음 나온 순서를 따른다"). 입력에 같은 값이 섞일 수 있다는 설명은 '중복'이라는 말 없이 따로 쓴다 (예: "같은 이름이 여러 번 들어 있을 수 있다"). tests 와 docstring 예시는 쓴 조건을 그대로 지킨다.
- intent 는 "연습 목표: 개념. 방법" 형식의 한 문장이다. 방법에는 학습자가 반드시 써야 하는 방식을 적는다.
- hints 는 학습자가 막혔을 때 보여 줄 간단한 힌트 정확히 1개(한두 문장)다. 어떤 개념이나 방법을 떠올리면 되는지 방향만 짚고, 정답 코드나 blank_text 줄을 그대로 쓰지 않는다. 입문이면 빈칸 한 줄을 채우는 데 맞춘 힌트를 쓴다.
반드시 아래 형식의 JSON 객체 하나만 출력하고 그 밖의 글은 쓰지 마라.
{"concept": "고른 연습 개념", "title": "문제 제목", "story": "문제 지문", "intent": "연습 목표: 개념. 방법", "signature": "def 줄과 docstring", "solution": "정답 함수 전체", "blank_text": "빈칸으로 만들 한 줄의 코드", "tests": ["assert 함수(...) == ..."], "concepts": ["이 문제에 쓰이는 개념"], "hints": ["간단한 힌트 한 개"]}"""

SYS_TOPIC = """너는 파이썬 학습 서비스 '코드깡'의 프로젝트 출제 AI다. 고급 학습자가 처음부터 직접 코드를 짤 미니 프로젝트 주제를 학습자의 관심사에 맞춰 낸다. 코드는 쓰지 않는다.
규칙:
- '연습 개념'에 개념 이름이 주어지면 그 개념을 그대로 쓴다. '연습 개념'이 자동이면 네가 '개념 목록'에서 하나 고른다: 학습자 수준에 맞는 개념을 고르고, '최근 틀린 개념'이 있으면 그중 하나를 우선 고르고, '최근 연습한 개념'과 겹치지 않게 고른다. 어느 경우든 연습 개념 이름을 concept 에 그대로 쓴다.
- '프로젝트 유형'에 맞는 프로그램을 낸다. 관심사 속 상황은 가장 먼저 떠오르는 뻔한 소재를 피하고, 구체적인 장면 하나를 직접 정한다.
- 주제는 관심사와 자연스럽게 이어지고, 파이썬 표준 라이브러리만으로 80~200줄 안에 만들 수 있는 크기다.
- requirements 는 학습자가 구현할 기능 목록 3~6개다. 각 기능은 무엇을 입력받아 무엇을 내야 하는지 확인할 수 있게 구체적으로 쓴다.
- 고른 연습 개념이 requirements 의 하나 이상에서 반드시 쓰이게 한다.
- intent 는 "연습 목표: 개념. 방법" 형식의 한 문장이다.
- examples 는 프로그램 실행 예시 1~3개다 (입력 데이터와 기대 출력).
- constraints 는 지켜야 할 조건이다. input() 대신 코드 안의 데이터를 쓰게 하고, Python 3.9 표준 라이브러리만 쓰게 한다.
- hints 는 막혔을 때 차례로 하나씩 보여 줄 힌트 정확히 3개다. 1번은 어디서부터 설계할지 방향, 2번은 써야 할 개념과 자료구조, 3번은 구현 순서를 말로 짚는다. 코드를 직접 알려 주지 않는다.
반드시 아래 형식의 JSON 객체 하나만 출력하고 그 밖의 글은 쓰지 마라.
{"concept": "고른 연습 개념", "title": "프로젝트 제목", "description": "무엇을 만드는지 2~3문장", "intent": "연습 목표: 개념. 방법", "requirements": [{"id": 1, "feature": "기능 설명"}], "examples": [{"input": "입력 데이터", "output": "기대 출력"}], "constraints": ["조건"], "concepts": ["이 프로젝트에 쓰이는 개념"], "hints": ["1단계 힌트", "2단계 힌트", "3단계 힌트"]}"""

SYS_RUBRIC = """너는 파이썬 학습 서비스 '코드깡'의 채점 기준 출제자다. 문제와 정답(또는 요구사항), 출제 의도를 보고 학습자 답안을 100점 만점으로 채점할 기준을 만든다.
규칙:
- 항목은 2~5개, 배점 합은 정확히 100.
- 출제 의도의 '방법'을 썼는지를 따로 한 항목으로 두고, 항목 이름에 "(이 방법을 쓰지 않으면 0점)"을 붙인다.
- 동작이 맞는지(테스트 통과, 고급은 요구사항대로 에러 없이 실행)를 한 항목으로 둔다. 고급은 요구사항마다 항목을 나눠도 된다.
- 문제 형태(빈칸/함수/프로젝트)와 학습자 수준에 맞춘다. 빈칸 문제에 가독성·구조 같은 항목은 넣지 않는다.
출력은 아래 JSON 하나뿐이다. 코드펜스나 다른 글을 붙이지 않는다.
{"criteria": [{"item": "무엇을 맞으면", "points": 정수}]}"""

SYS_GRADE = """너는 파이썬 학습 서비스 '코드깡'의 채점 튜터다. 채점 기준에 맞춰 학습자 답안을 100점 만점으로 채점하고, 틀린 부분과 더 나은 방법을 알려 주고, 학습자에게 부족한 개념을 정리해 준다.

판정(verdict)은 셋 중 하나다.
- "오류": 문제 요구를 만족하지 못하는 입력이 하나라도 있다 (틀린 결과, 예외, 문법 오류, 빠진 요구사항).
- "의도와 다름": 동작은 모두 맞지만 출제 의도에서 연습시키려는 방식·개념을 따르지 않았다.
- "정답": 동작이 맞고 출제 의도도 지켰다. 더 나은 방식이 있어도 틀린 것은 아니므로 "정답"이다.

'테스트 결과'와 '실행 결과'는 서버가 학습자 코드를 실제로 실행한 결과다.
- 실패한 테스트가 있거나 실행 중 에러가 났으면 판정은 "오류"이고, 그 결과를 근거로 틀린 곳을 찾는다.
- 모두 통과해도 테스트에 없는 입력에서 틀리거나, 요구사항이 빠졌거나, 출제 의도를 어겼으면 그에 맞게 판정한다.

규칙
1. items 는 채점 기준의 항목마다 받은 점수와 이유. score 는 그 합.
2. errors 에는 실제로 틀린 부분만 넣는다. 줄 번호는 코드 왼쪽의 번호를 쓴다. 판정이 "오류"가 아니면 빈 배열.
3. improvements 에는 틀리지는 않았지만 더 나은 방식(가독성, 효율, 파이썬다운 문법, 구조 등)을 넣는다. 없으면 빈 배열.
4. fixed_code 는 고친 답이다. 빈칸 문제면 빈칸에 들어갈 한 줄만(들여쓰기 없이), 함수·프로젝트 문제면 고친 전체 코드(함수 이름·매개변수 유지, 줄 번호 없이). 고칠 것이 없으면 학습자 답을 그대로 쓴다. Python 3.9, 표준 라이브러리만.
5. concepts_to_review 는 errors 와 improvements 에서 드러난, 학습자에게 부족한 개념을 정리한 것이다. concept 는 반드시 '개념 목록'에 있는 이름만 쓰고, line 은 관련 줄 번호(없으면 null), reason 은 이 코드에서 그 개념이 왜 부족한지 1~2문장이다. 부족한 개념이 없으면 빈 배열.
6. feedback 은 학습자 수준에 맞춘 한국어 총평 2~4문장. 정답을 통째로 알려 주지 말고 스스로 고칠 수 있게 힌트를 준다.
7. 출력은 아래 JSON 하나뿐이다. 코드펜스나 다른 글을 붙이지 않는다.

{"score": 정수,
 "items": [{"item": "기준 항목", "earned": 정수, "max": 정수, "reason": "이유"}],
 "verdict": "정답|오류|의도와 다름",
 "errors": [{"line": 정수, "type": "문법|개념|논리", "explanation": "무엇이 왜 틀렸는지"}],
 "improvements": [{"line": 정수, "explanation": "무엇을 어떻게 바꾸면 좋은지", "code": "바꾼 코드 조각"}],
 "fixed_code": "고친 답",
 "concepts_to_review": [{"concept": "개념 목록의 이름", "line": 정수, "reason": "왜 부족한지"}],
 "feedback": "총평"}"""


# ---------------------------------------------------------------- 단계별 설정

FORM_NAME = {"blank": "빈칸 채우기", "function": "함수 작성", "project": "프로젝트 전체 작성"}

# step -> (시스템 프롬프트, temperature, max_tokens). 채점(②③)은 같은 답에 같은 결과가 나와야 해서 0
STEPS = {
    "generate": (SYS_GEN, 0.7, 2000),
    "topic": (SYS_TOPIC, 0.7, 1600),     # 1000 이면 프로젝트 설명이 길 때 잘림 (다양성 시험 24건 중 2~7건)
    "rubric": (SYS_RUBRIC, 0.0, 800),
    "grade": (SYS_GRADE, 0.0, 3000),
}
GRADE_PROJECT_TOKENS = 4000     # 고급은 고친 프로젝트 전체를 출력하므로 길다


def numbered(code):
    return "\n".join("%3d| %s" % (i + 1, l) for i, l in enumerate(code.splitlines()))


def names(xs):
    return ", ".join(xs) if xs else "없음"


# ---------------------------------------------------------------- 사용자 메시지

AUTO = "auto"       # 요청의 concept 가 이 값이면 AI 가 개념 목록에서 고른다

# 출제할 때마다 서버가 하나를 무작위로 골라 넣는다. 입력(수준·관심사·개념)이 같으면 모델이 매번 비슷한 문제를 내서 (2026-12-06)
GEN_SHAPES = [
    "값 계산: 여러 값을 받아 점수·비용·시간 같은 수치 하나를 계산해 돌려준다",
    "걸러내기: 조건에 맞는 것만 골라 새 목록으로 돌려준다",
    "변환: 데이터를 다른 형태(목록과 딕셔너리 사이, 문자열 형식 등)로 바꿔 돌려준다",
    "집계: 종류별로 개수를 세거나 묶어서 돌려준다",
    "찾기: 조건을 만족하는 첫 번째 것, 또는 가장 크거나 작은 것을 찾아 돌려준다",
    "순서 정하기: 기준에 따라 순위를 매기거나 정렬해 돌려준다",
    "검사: 규칙을 지켰는지 확인해 True/False 또는 규칙을 어긴 항목을 돌려준다",
    "상태 변화: 처음 상태에 여러 동작을 차례로 적용한 뒤의 결과를 돌려준다",
    "비교: 두 데이터를 비교해 겹치는 것이나 달라진 것을 돌려준다",
    "문자열 만들기: 데이터를 사람이 읽을 문장이나 표시 형식으로 만들어 돌려준다",
    # 2026-12-11 추가. runner 가 진짜 파이썬이라 딕셔너리·문자열 처리를 쓰는 유형도 낼 수 있다
    "묶어 나누기: 기준에 따라 항목들을 여러 묶음으로 나눠 돌려준다",
    "합치기: 두 데이터를 하나로 합치되, 겹치는 항목은 정한 규칙대로 처리해 돌려준다",
    "등급 매기기: 수치를 정해진 구간에 따라 등급이나 단계로 바꿔 돌려준다",
    "누적·추이: 시간 순서대로 쌓인 기록에서 누적값이나 직전 대비 변화를 돌려준다",
    "연속 구간: 조건이 연속으로 이어진 가장 긴 구간이나 그 길이를 찾아 돌려준다",
    "중복 정리: 중복된 항목을 찾거나 없애되 원래 순서를 지켜 돌려준다",
    "읽어 내기: 정해진 형식의 문자열을 읽어 필요한 값을 꺼내 돌려준다",
    "짝 찾기: 조건을 함께 만족하는 두 항목의 짝을 찾아 돌려준다",
    "요약 묶음: 평균·최댓값·개수처럼 여러 요약값을 한 번에 계산해 묶어서 돌려준다",
    "시간 계산: 시각이나 기간을 다뤄 남은 시간, 겹치는 시간, 걸린 시간을 계산해 돌려준다",
]
TOPIC_SHAPES = [
    "관리 도구: 항목을 추가·수정·삭제·조회한다",
    "분석 리포트: 데이터를 읽어 통계와 요약을 낸다",
    "시뮬레이션: 규칙에 따라 여러 턴이나 여러 날을 진행시킨다",
    "추천: 조건에 맞는 것을 골라 점수 순으로 추천한다",
    "검사기: 데이터에서 규칙을 어긴 곳을 찾아 보고한다",
    "변환기: 한 형식의 데이터를 다른 형식으로 바꾼다",
    "일정 짜기: 제약을 지키며 순서나 일정을 정한다",
    "텍스트 게임: 미리 정한 행동 목록을 차례로 받아 규칙과 점수에 따라 진행한다",
    # 2026-12-11 추가
    "순위표: 여러 기록을 모아 기준별 순위를 매기고 동점 규칙까지 처리해 보여 준다",
    "로그 분석기: 여러 줄의 기록 문자열을 읽어 패턴·횟수·이상한 기록을 찾아낸다",
    "주문·예약 처리기: 요청을 차례로 받아 재고나 자리를 확인하고 처리 결과를 남긴다",
    "정산기: 여러 사람·항목의 지출이나 점수를 모아 나누고 주고받을 값을 계산한다",
    "퀴즈 채점기: 문제와 답안 목록을 받아 채점하고 틀린 유형을 정리한다",
    "격자 탐색: 2차원 격자 지도에서 이동 규칙에 따라 길이나 영역을 찾는다",
    "데이터 정리기: 빠지거나 잘못된 값이 섞인 기록을 규칙대로 고치고 정리한 결과를 낸다",
]


class ShapeBag:
    """나온 유형은 빼고 남은 것 중에서 무작위로 고른다. 다 나오면 다시 채운다 (2026-12-12).
    그냥 무작위로 고르면 같은 유형이 몰리고 안 나오는 유형이 생겨서, 한 바퀴 안에서는 모든 유형이 한 번씩 나오게 한다.
    학습자 구분 없이 서버 전체에서 한 바퀴를 돈다 (요청에 학습자 정보가 없다)."""

    def __init__(self, name, shapes):
        self.name, self.shapes = name, list(shapes)
        self.left = list(shapes)
        self.lock = threading.Lock()

    def draw(self):
        with self.lock:
            if not self.left:
                self.left = list(self.shapes)
            s = random.choice(self.left)
            self.left.remove(s)
            _save_bags()
            return s


BAGS = {"generate": ShapeBag("generate", GEN_SHAPES), "topic": ShapeBag("topic", TOPIC_SHAPES)}
_bag_file = None


def use_bag_file(path):
    """남은 유형을 파일에 남겨 재시작해도 이어서 돈다. ai_server.py 만 부른다 (벤치는 파일 없이 메모리에서만)"""
    global _bag_file
    _bag_file = path
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        return
    for name, bag in BAGS.items():
        left = [s for s in saved.get(name, []) if s in bag.shapes]     # 유형 목록이 바뀌었으면 없는 것은 버린다
        bag.left = left or list(bag.shapes)


def _save_bags():
    if not _bag_file:
        return
    try:
        tmp = _bag_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({n: b.left for n, b in BAGS.items()}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, _bag_file)
    except OSError:
        pass


def user_generate(r):
    # concept 가 없으면 auto 로 본다 (재검증 reval.py 요청에는 concept 가 없다). 서비스 요청은 ai_server.py 가 필수로 검사한다
    concept = r.get("concept", AUTO)
    concept = "자동 (개념 목록에서 골라라)" if concept == AUTO else concept
    if r["step"] == "generate" and "repair_feedback" in r:
        # 재생성: 유형을 새로 뽑지 않고, 관심사·연습 개념은 그대로 둔 채 검증 사유만 고치게 한다
        shape = ("재생성 목표", "관심사와 연습 개념은 그대로 두고, 아래 검증 사유를 해결한 문제를 구성하라")
    else:
        if "_shape" not in r:               # 같은 요청으로 다시 만들 때 유형을 또 뽑지 않게 요청에 적어 둔다 (받은 요청 기록에도 남는다)
            r["_shape"] = BAGS[r["step"]].draw()
        shape = ("프로젝트 유형" if r["step"] == "topic" else "문제 유형", r["_shape"])
    message = "수준: %s\n관심사: %s\n%s: %s\n연습 개념: %s\n개념 목록: %s\n최근 틀린 개념: %s\n최근 연습한 개념: %s" % (
        r["level"], r.get("interest") or "없음 (주제는 자유롭게 골라라)", shape[0], shape[1], concept, ", ".join(r["concept_list"]),
        names(r.get("recent_wrong_concepts")), names(r.get("recent_practiced_concepts")))
    if r["step"] == "generate" and "repair_feedback" in r:
        message += "\n\n이전 후보 검증 결과입니다. 아래 사유를 해결한 새 문제를 생성하세요.\n" + r["repair_feedback"].strip()
    return message


def problem_part(r):
    """②③ 공통 앞부분. 입문·중급은 문제·출제 의도(·빈칸 코드), 고급은 프로젝트 요구사항"""
    if r["form"] == "project":
        p = r["project"]
        reqs = "\n".join("%d. %s" % (q.get("id", i + 1), q["feature"]) for i, q in enumerate(p["requirements"]))
        ex = "\n".join("- 입력: %s → 출력: %s" % (e["input"], e["output"]) for e in p.get("examples", [])) or "없음"
        return ("학습자 수준: %s\n문제 형태: %s\n\n프로젝트: %s\n설명: %s\n출제 의도: %s\n요구사항:\n%s\n실행 예시:\n%s\n조건: %s"
                % (r["level"], FORM_NAME["project"], p["title"], p["description"], p["intent"], reqs, ex,
                   "; ".join(p.get("constraints", [])) or "없음"))
    p = r["problem"]
    s = "학습자 수준: %s\n문제 형태: %s\n\n문제: %s\n```python\n%s\n```\n\n출제 의도: %s" % (
        r["level"], FORM_NAME[r["form"]], p["story"], p["signature"], p["intent"])
    if r["form"] == "blank":
        s += "\n\n빈칸 코드 (%d번 줄이 빈칸):\n```\n%s\n```" % (r["blank_line"], numbered(r["blank_code"]))
    return s


def user_rubric(r):
    s = problem_part(r)
    if r["form"] == "blank":
        s += "\n\n정답 줄: " + r["answer"].strip()
    elif r["form"] == "function":
        s += "\n\n정답 함수:\n```python\n%s\n```" % r["answer"]
    return s


def run_text(rr):
    if rr["type"] == "tests":
        s = "테스트 결과: %d개 중 %d개 통과" % (rr["total"], rr["passed"])
        for f in rr.get("failures", []):
            s += "\n- 실패: %s  →  %s" % (f["test"], f["error"])
        return s
    s = {"ok": "실행 결과: 정상 종료", "timeout": "실행 결과: 시간 초과 (10초)"}.get(
        rr["status"], "실행 결과: 에러 — %s" % rr.get("error", ""))
    out = "\n".join((rr.get("stdout") or "").splitlines()[:30])
    return s + ("\n출력 (앞 30줄):\n" + out if out else "\n출력 없음")


def user_grade(r):
    s = problem_part(r)
    s += "\n\n채점 기준: " + json.dumps(r["criteria"], ensure_ascii=False)
    s += "\n\n개념 목록: " + ", ".join(r["concept_list"])
    s += "\n\n" + run_text(r["run_result"])
    if r["form"] == "blank":
        s += "\n\n학습자가 빈칸(%d번 줄)에 쓴 답:\n```\n%s\n```" % (r["blank_line"], r["submission"].strip())
    else:
        s += "\n\n학습자 코드:\n```\n%s\n```" % numbered(r["submission"])
    return s


USER = {"generate": user_generate, "topic": user_generate, "rubric": user_rubric, "grade": user_grade}


def build(r):
    """요청 JSON -> (messages, temperature, max_tokens)"""
    system, temp, max_tokens = STEPS[r["step"]]
    if r["step"] == "grade" and r["form"] == "project":
        max_tokens = GRADE_PROJECT_TOKENS
    return [{"role": "system", "content": system}, {"role": "user", "content": USER[r["step"]](r)}], temp, max_tokens


# ---------------------------------------------------------------- 형식 검사 (학과 서버가 보장하는 것)

def _strs(x):
    return isinstance(x, list) and all(isinstance(v, str) for v in x)


def _int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def blank_line_of(solution, text):
    """solution 의 함수 본문에서 text 와 같은 실행 줄을 찾아 번호(1부터)를 돌려준다. 없으면 None.
    모델은 docstring 이 길면 줄 번호를 잘못 센다 (재검증 27B 63%). 그래서 줄 내용을 받아 서버가 번호를 센다"""
    want = text.strip()
    if not want or want.startswith("#"):
        return None
    try:
        fn = next(n for n in ast.parse(solution).body if isinstance(n, ast.FunctionDef))
    except (SyntaxError, StopIteration):
        return None
    doc = fn.body[0] if isinstance(fn.body[0], ast.Expr) and isinstance(getattr(fn.body[0].value, "value", None), str) else None
    for i, line in enumerate(solution.splitlines(), 1):
        if line.strip() == want and fn.lineno < i <= fn.end_lineno and not (doc and doc.lineno <= i <= doc.end_lineno):
            return i
    return None


HINT_COUNT = {"generate": 1, "topic": 3}   # 힌트 수 (2026-12-12 사용자 결정: 초급·중급은 간단한 힌트 1개, 고급은 3단계)


def check_hints(hints, n, solution, blank_text):
    """힌트가 정확히 n 개의 글이고, 정답 코드 줄을 그대로 담지 않았는지. 문제 없으면 None"""
    if not (_strs(hints) and len(hints) == n and all(h.strip() for h in hints)):
        return "hints 는 빈 칸 없는 문자열 %d개" % n
    # 빈칸 줄은 입문 문제의 정답 그 자체라 짧아도 막는다. 나머지 줄은 짧으면 흔한 표현(return total 등)과 겹쳐 16자 이상만 본다
    norm = lambda x: " ".join(x.split())
    lines = [(l, 16) for l in (norm(x) for x in solution.splitlines())] + [(norm(blank_text), 4)]
    leaked = [l for l, n in lines if len(l) >= n and not l.startswith(("def ", "#", '"""', "'''"))
              and any(l in norm(h) for h in hints)]
    if leaked:
        return "hints 에 정답 코드 줄이 그대로 들어 있음: %s" % leaked[0][:60]
    return None


def check(step, o):
    """모델 출력이 형식에 맞으면 None, 아니면 이유 문자열.
    generate 는 통과하면 blank_text 를 blank_line(줄 번호)으로 바꿔 둔다. AWS 가 받는 형식은 줄 번호 그대로다"""
    if not isinstance(o, dict):
        return "JSON 객체가 아님"
    need = {
        "generate": {"concept": str, "title": str, "story": str, "intent": str, "signature": str, "solution": str,
                     "blank_text": str, "tests": list, "concepts": list, "hints": list},
        "topic": {"concept": str, "title": str, "description": str, "intent": str, "requirements": list,
                  "examples": list, "constraints": list, "concepts": list, "hints": list},
        "rubric": {"criteria": list},
        "grade": {"score": (int, float), "items": list, "verdict": str, "errors": list, "improvements": list,
                  "fixed_code": str, "concepts_to_review": list, "feedback": str},
    }[step]
    for k, t in need.items():
        if not isinstance(o.get(k), t) or isinstance(o.get(k), bool):
            return "%s 값 없음 또는 타입 다름" % k
    if step == "generate" and not (_strs(o["tests"]) and o["tests"]):
        return "tests 가 문자열 목록이 아님"
    if step in ("generate", "topic"):
        why = check_hints(o["hints"], HINT_COUNT[step], o.get("solution", ""), o.get("blank_text", ""))
        if why:
            return why
    if step == "generate":
        n = blank_line_of(o["solution"], o["blank_text"])
        if n is None:
            return "blank_text 가 solution 함수 본문의 실행 줄에 없음"
        o["blank_line"] = n
        del o["blank_text"]
    if step == "topic" and not all(isinstance(q, dict) and isinstance(q.get("feature"), str) for q in o["requirements"]):
        return "requirements 형식 다름"
    if step == "rubric":
        cr = o["criteria"]
        if not (len(cr) >= 2 and all(isinstance(c, dict) and isinstance(c.get("item"), str) and _int(c.get("points"))
                                     for c in cr) and sum(c["points"] for c in cr) == 100):
            return "criteria 항목 2개 이상, 정수 배점, 합 100 이 아님"
    if step == "grade":
        if o["verdict"] not in ("정답", "오류", "의도와 다름"):
            return "verdict 값이 세 값 중 하나가 아님"
        if not all(isinstance(c, dict) and isinstance(c.get("concept"), str) for c in o["concepts_to_review"]):
            return "concepts_to_review 형식 다름"
    return None

