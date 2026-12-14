# AWS 통신 시험용 가짜 AI (ai_server.py --fake 가 쓴다)
#
# GPU·모델 없이 응답 형식(요청형식 문서 7절)에 맞는 결과를 만든다. 요청 값을 반영해 AWS 쪽 흐름을 끝까지 시험할 수 있게 한다.
#   generate·topic  지정한 개념, auto 면 개념 목록에서 고른 개념(최근 틀린 개념 우선, 최근 연습한 개념 회피)과 관심사를 결과에 넣는다
#   rubric          요청의 출제 의도·요구사항으로 항목을 만들고 배점 합 100
#   grade           run_result 로 판정: 테스트가 모두 통과하거나 정상 종료면 "정답", 아니면 "오류"
#   define          찾은 단어를 그대로 name 으로 쓴 사전 항목. 단어가 "[아님]" 으로 시작하면 is_term false
#   quiz            설명이 있으면 체크리스트 앞쪽 절반을 맞힌 것으로, 비어 있으면 0점
# 내용(문제·피드백 글)은 고정된 예시다. AI 품질 시험이 아니라 통신·형식 시험용이다.
import service_prompts as sp


def pick_concept(r):
    if r["concept"] != sp.AUTO:
        return r["concept"]
    cl = r["concept_list"]
    done = set(r.get("recent_practiced_concepts") or [])
    for c in (r.get("recent_wrong_concepts") or []):
        if c in cl and c not in done:
            return c
    return next((c for c in cl if c not in done), cl[0])


def generate(r):
    c, interest = pick_concept(r), r.get("interest") or "자유 주제"
    return {
        "concept": c,
        "title": "[시험] %s 점수 합계" % interest,
        "story": "%s 속 점수 목록이 주어진다. 점수를 모두 더한 값을 반환하는 함수를 완성하자." % interest,
        "intent": "연습 목표: %s. for 문으로 리스트를 돌며 합을 누적한다" % c,
        "signature": 'def total_score(scores):\n    """점수 리스트의 합을 반환한다.\n    예: total_score([3, 4]) -> 7, total_score([]) -> 0\n    """',
        "solution": 'def total_score(scores):\n    """점수 리스트의 합을 반환한다.\n    예: total_score([3, 4]) -> 7, total_score([]) -> 0\n    """\n'
                    "    total = 0\n    for s in scores:\n        total += s\n    return total",
        "blank_text": "total += s",          # sp.check 가 7번 줄로 바꾼다
        "tests": ["assert total_score([]) == 0", "assert total_score([3, 4]) == 7", "assert total_score([5]) == 5",
                  "assert total_score([1, 2, 3]) == 6", "assert total_score([-1, 1]) == 0"],
        "concepts": [c, "리스트"] if c != "리스트" else [c],
        "hints": ["합을 담아 둘 변수를 두고, 반복할 때마다 지금 점수를 더해 나가 보자"],
    }


def topic(r):
    c, interest = pick_concept(r), r.get("interest") or "자유 주제"
    return {
        "concept": c,
        "title": "[시험] %s 기록 관리 프로그램" % interest,
        "description": "%s 기록을 저장하고 조건에 맞는 기록을 찾아 출력하는 프로그램을 만든다." % interest,
        "intent": "연습 목표: %s. 기록을 딕셔너리 목록으로 저장하고 반복문으로 찾는다" % c,
        "requirements": [{"id": 1, "feature": "기록을 {이름, 점수} 딕셔너리의 리스트로 코드 안에 저장한다"},
                         {"id": 2, "feature": "점수가 기준 이상인 기록의 이름 목록을 반환하는 함수를 만든다"},
                         {"id": 3, "feature": "점수 높은 순으로 정렬해 이름과 점수를 한 줄씩 출력한다"}],
        "examples": [{"input": "기준 50, 기록 [('a', 70), ('b', 30)]", "output": "['a']"}],
        "constraints": ["input() 을 쓰지 않고 코드 안의 데이터로 실행한다", "Python 3.9 표준 라이브러리만 쓴다"],
        "concepts": [c, "딕셔너리", "정렬"],
        "hints": ["기록 한 개를 어떤 모양의 딕셔너리로 둘지부터 정하자", "기준과 비교하는 조건문은 반복문 안 어디에 들어가야 할까?",
                  "걸러낸 뒤 sorted 의 key 로 점수를 주고, 높은 순이 되게 reverse 를 써 보자"],
    }


def rubric(r):
    if r["form"] == "project":
        reqs = r["project"]["requirements"]
        intent = r["project"]["intent"]
        crit = [{"item": "출제 의도의 방법을 썼는가 (이 방법을 쓰지 않으면 0점)", "points": 20}]
        share = 80 // len(reqs)
        for i, q in enumerate(reqs):
            pts = share + (80 - share * len(reqs) if i == len(reqs) - 1 else 0)
            crit.append({"item": "요구사항 %s: %s" % (q.get("id", i + 1), q["feature"]), "points": pts})
        crit[0]["item"] = "%s (이 방법을 쓰지 않으면 0점)" % intent
        return {"criteria": crit}
    return {"criteria": [{"item": "%s (이 방법을 쓰지 않으면 0점)" % r["problem"]["intent"], "points": 30},
                         {"item": "모든 테스트를 통과하는가", "points": 70}]}


def grade(r):
    rr = r["run_result"]
    if rr["type"] == "tests":
        good = rr["passed"] == rr["total"]
        why = "테스트 %d개 중 %d개 통과" % (rr["total"], rr["passed"])
    else:
        good = rr["status"] == "ok"
        why = "실행 결과: %s" % rr["status"]
    items = [{"item": c["item"], "earned": c["points"] if good else 0, "max": c["points"], "reason": why}
             for c in r["criteria"]]
    concept = r["concept_list"][0]
    return {
        "score": sum(i["earned"] for i in items),
        "items": items,
        "verdict": "정답" if good else "오류",
        "errors": [] if good else [{"line": 1, "type": "논리", "explanation": "[시험] " + why}],
        "improvements": [{"line": 1, "explanation": "[시험] 더 나은 방법 예시", "code": "# 예시"}] if good else [],
        "fixed_code": r["submission"],
        "concepts_to_review": [] if good else [{"concept": concept, "line": 1, "reason": "[시험] 부족한 개념 예시"}],
        "feedback": "[시험 응답] 실제 AI 채점이 아니다. " + why,
    }


def define(r):
    term = r["term"].strip()
    if term.startswith("[아님]"):        # 용어가 아닌 경우의 흐름을 시험할 때 쓴다
        return {"is_term": False, "name": "", "section": "", "summary": "", "description": "", "example": ""}
    return {"is_term": True, "name": term, "section": "python",
            "summary": "[시험] %s 의 한 문장 요약" % term,
            "description": "[시험 응답] 실제 AI 설명이 아니다. %s 의 동작과 쓰임을 설명하는 자리다." % term,
            "example": "items = [1, 2]\nitems.append(3)\nprint(items)"}


def quiz(r):
    n = len(r["checklist"])
    said = bool(r["explanation"].strip())
    return {"covered": list(range((n + 1) // 2)) if said else [],
            "structure": 10 if said else 0, "accuracy": 10 if said else 0, "delivery": 10 if said else 0,
            "strength": "[시험 응답] 실제 AI 채점이 아니다.",
            "improvement": "[시험] 체크리스트 뒷부분 항목도 설명해 보자."}


STEP = {"generate": generate, "topic": topic, "rubric": rubric, "grade": grade, "define": define, "quiz": quiz}


def result(r):
    o = STEP[r["step"]](r)
    why = sp.check(r["step"], o, r)
    assert why is None, why     # 가짜 결과도 진짜와 같은 형식 검사를 통과해야 한다
    return o
