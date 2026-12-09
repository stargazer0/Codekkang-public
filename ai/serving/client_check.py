# ai_server.py 점검용 클라이언트. AWS 백엔드가 할 일(코드 실행, 값 조립)을 흉내 내 단계를 이어서 보낸다.
#
#   1. 거절 점검: 키 없음 -> unauthorized, 필드 누락 -> bad_request, 없는 주소 -> not_found
#   2. 입문 흐름: generate -> blank_code 만들기 -> rubric(blank) -> 정답 줄·틀린 줄을 각각 실행해 grade
#   3. 중급 흐름: generate(개념 지정) -> rubric(function) -> 정답 함수 grade
#   4. 고급 흐름: topic -> rubric(project) -> 엉뚱한 프로그램을 실행해 grade (오류가 나와야 맞음)
#
# 사용: CODEKKANG_API_KEY=... python3 client_check.py [http://127.0.0.1:18080]
#       대기 프로그램을 --fake 로 띄워도 같은 검사를 한다 (가짜 AI 도 실행 결과로 판정하므로)
import json, os, subprocess, sys, tempfile, time, uuid
import requests

URL = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:18080")
KEY = os.environ.get("CODEKKANG_API_KEY") or open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".ai_key"),
                                                 encoding="utf-8").read().strip()
CONCEPTS = ["변수", "조건문", "반복문", "리스트", "문자열", "딕셔너리", "집합", "함수", "정렬", "누적 합", "최댓값·최솟값"]
fails = []


def post(body, key=KEY, path="/ai"):
    body = dict(request_id=str(uuid.uuid4()), **body)
    t = time.time()
    r = requests.post(URL + path, json=body, headers={"X-API-Key": key}, timeout=130)
    d = r.json()
    print("  %-8s HTTP %d %5.1fs ok=%s %s" % (body.get("step"), r.status_code, time.time() - t, d.get("ok"),
                                             d.get("meta") or "%s: %s" % (d.get("error"), d.get("detail"))))
    return d


def expect(name, cond):
    print("  [%s] %s" % ("통과" if cond else "실패", name))
    if not cond:
        fails.append(name)


def run_tests(code, tests):
    """AWS 가 할 일: assert 를 하나씩 실행해 run_result 를 만든다"""
    failures = []
    with tempfile.TemporaryDirectory() as d:
        for t in tests:
            path = os.path.join(d, "t.py")
            open(path, "w", encoding="utf-8").write(code + "\n\n" + t + "\n")
            try:
                p = subprocess.run([sys.executable, "-I", path], capture_output=True, text=True, timeout=10)
                if p.returncode != 0:
                    err = p.stderr.strip().splitlines()
                    failures.append({"test": t, "error": err[-1] if err else "실패"})
            except subprocess.TimeoutExpired:
                failures.append({"test": t, "error": "시간 초과"})
    return {"type": "tests", "passed": len(tests) - len(failures), "total": len(tests), "failures": failures}


def run_program(code):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "main.py")
        open(path, "w", encoding="utf-8").write(code)
        try:
            p = subprocess.run([sys.executable, "-I", path], capture_output=True, text=True, timeout=10,
                               stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return {"type": "run", "status": "timeout", "stdout": ""}
        err = p.stderr.strip().splitlines()
        return {"type": "run", "status": "ok" if p.returncode == 0 else "error",
                "error": err[-1] if err else "", "stdout": "\n".join(p.stdout.splitlines()[:30])}


def blank_out(solution, line):
    lines = solution.splitlines()
    target = lines[line - 1]
    lines[line - 1] = target[:len(target) - len(target.lstrip())] + "____"
    return "\n".join(lines), target.strip()


def check_reject():
    print("\n1. 거절 점검")
    gen = {"step": "generate", "level": "입문", "interest": "게임", "concept": "auto", "concept_list": CONCEPTS}
    expect("키가 틀리면 unauthorized", post(gen, key="wrong").get("error") == "unauthorized")
    expect("concept_list 없으면 bad_request", post({"step": "generate", "level": "입문"}).get("error") == "bad_request")
    expect("generate 에 고급이면 bad_request", post(dict(gen, level="고급")).get("error") == "bad_request")
    expect("concept 없으면 bad_request", post({k: v for k, v in gen.items() if k != "concept"}).get("error") == "bad_request")
    expect("목록에 없는 concept 면 bad_request", post(dict(gen, concept="양자역학")).get("error") == "bad_request")
    expect("없는 주소는 not_found", post(gen, path="/nope").get("error") == "not_found")
    h = requests.get(URL + "/health", timeout=10).json()
    print("  health:", h)
    expect("health 응답", h.get("ok") is True)


def flow_basic(level, form, concept):
    print("\n%s. %s 흐름 (%s, concept=%s)" % ("2" if form == "blank" else "3", level, form, concept))
    d = post({"step": "generate", "level": level, "interest": "게임", "concept": concept, "concept_list": CONCEPTS,
              "recent_wrong_concepts": ["리스트"], "recent_practiced_concepts": ["조건문"]})
    if not d.get("ok"):
        return expect("generate 성공", False)
    g = d["result"]
    print("  고른 개념: %s / 제목: %s" % (g["concept"], g["title"]))
    if concept == "auto":
        expect("고른 개념이 목록 안", g["concept"] in CONCEPTS)
        expect("최근 연습한 개념(조건문) 피함", g["concept"] != "조건문")
    else:
        expect("지정한 개념(%s) 그대로" % concept, g["concept"] == concept)
    sol_run = run_tests(g["solution"], g["tests"])
    print("  정답 함수 자체 테스트: %d/%d" % (sol_run["passed"], sol_run["total"]))
    tests = [t for t in g["tests"] if t not in {f["test"] for f in sol_run["failures"]}]   # AWS: 실패한 assert 는 버림

    problem = {k: g[k] for k in ("story", "signature", "intent")}
    base = {"level": level, "form": form, "problem": problem}
    if form == "blank":
        blank_code, answer = blank_out(g["solution"], g["blank_line"])
        base.update(blank_code=blank_code, blank_line=g["blank_line"])
    else:
        answer = g["solution"]
    d = post(dict(base, step="rubric", answer=answer))
    if not d.get("ok"):
        return expect("rubric 성공", False)
    criteria = d["result"]["criteria"]
    expect("배점 합 100", sum(c["points"] for c in criteria) == 100)

    cases = [("정답", answer, "정답")]
    if form == "blank":
        cases.append(("틀린 줄", "pass", "오류"))
    for name, sub, want in cases:
        code = blank_code.replace("____", sub, 1) if form == "blank" else sub
        rr = run_tests(code, tests)
        d = post(dict(base, step="grade", criteria=criteria, concept_list=CONCEPTS, run_result=rr, submission=sub))
        if not d.get("ok"):
            expect("grade(%s) 성공" % name, False)
            continue
        o = d["result"]
        print("  %s 제출: 테스트 %d/%d -> %s %d점" % (name, rr["passed"], rr["total"], o["verdict"], o["score"]))
        expect("%s 제출 판정 %s" % (name, want), o["verdict"] == want)


def flow_project():
    print("\n4. 고급 흐름 (project)")
    d = post({"step": "topic", "level": "고급", "interest": "투두리스트", "concept": "auto", "concept_list": CONCEPTS,
              "recent_wrong_concepts": [], "recent_practiced_concepts": []})
    if not d.get("ok"):
        return expect("topic 성공", False)
    t = d["result"]
    print("  고른 개념: %s / 제목: %s / 요구사항 %d개" % (t["concept"], t["title"], len(t["requirements"])))
    expect("요구사항 3~6개", 3 <= len(t["requirements"]) <= 6)
    project = {k: t[k] for k in ("title", "description", "intent", "requirements", "examples", "constraints")}
    base = {"level": "고급", "form": "project", "project": project}
    d = post(dict(base, step="rubric"))
    if not d.get("ok"):
        return expect("rubric 성공", False)
    criteria = d["result"]["criteria"]
    sub = 'todos = {}\nprint("hello")\n'
    rr = run_program(sub)
    d = post(dict(base, step="grade", criteria=criteria, concept_list=CONCEPTS, run_result=rr, submission=sub))
    if d.get("ok"):
        print("  엉뚱한 제출 -> %s %d점" % (d["result"]["verdict"], d["result"]["score"]))
        if not d["meta"].get("fake"):       # 가짜 AI 는 실행이 정상 종료면 "정답"이라 요구사항 누락을 못 잡는다
            expect("엉뚱한 제출 판정 오류", d["result"]["verdict"] == "오류")
    else:
        expect("grade 성공", False)


if __name__ == "__main__":
    print("대상:", URL)
    check_reject()
    flow_basic("입문", "blank", "auto")
    flow_basic("중급", "function", "반복문")
    flow_project()
    print("\n결과:", "모두 통과" if not fails else "실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1 if fails else 0)
