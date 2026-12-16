# 코드깡 채점 증류용 합성 데이터 (RunPod 에서 실행)
#
# 교사(Qwen3.8-27B, 서비스와 같은 모델)가 서비스와 똑같은 프롬프트(service_prompts.py)로
#   출제(generate) → 채점 기준(rubric) → 채점(grade) 을 하고, 판정의 정답은 테스트 실행 결과로 정한다.
# 학습자 답안은 문제마다 세 종류로 만든다.
#   정답      : 출제 정답 + 교사가 쓴 다른 풀이 (테스트 모두 통과)
#   명백한 오답: 정답 코드 한 줄을 기계적으로 바꾼 것 (부등호·연산자·상수·return 등, 테스트 실패)
#   애매한 오답: 교사가 쓴 "초보자 실수 한 군데" 답 (테스트 실패) + 출제 의도의 방법을 안 쓴 답 (테스트 통과 → 의도와 다름)
# 교사 판정이 확정 판정과 같은 것만 남겨, 문제 200개 × 답안 10개 = 2,000건을 만든다 (평가용 20문제 200건 포함).
#
# 단계마다 out/<단계>.jsonl 에 쌓고, 다시 돌리면 끝난 것은 건너뛴다.
# 사용: python3 datagen.py gen | rubric | answers | grade | build | all
#       교사 llama-server 가 TEACHER_URL(기본 http://127.0.0.1:8080) 에 떠 있어야 한다 (build 제외)
import concurrent.futures as cf, json, os, random, re, subprocess, sys, threading, time, urllib.request
import service_prompts as sp

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
URL = os.environ.get("TEACHER_URL", "http://127.0.0.1:8080")
WORKERS = int(os.environ.get("WORKERS", "16"))

N_PROBLEMS = 200        # 입문(빈칸) 100 + 중급(함수) 100
N_EVAL = 20             # 평가용 문제 (입문 10 + 중급 10). 학습에 쓰지 않는다
PER = 10                # 문제당 답안 수
MIX = {"correct": 4, "obvious": 3, "subtle": 3}
GEN_TRIES = int(os.environ.get("GEN_TRIES", "300"))   # 출제 요청 최대 수 (검사 실패분을 감안해 넉넉히)

BASIC = ["산술 연산", "비교와 논리 연산", "문자열", "문자열 분리와 결합", "문자열 포매팅", "형 변환", "리스트",
         "리스트 항목 추가", "인덱싱과 슬라이싱", "튜플", "딕셔너리", "집합", "조건에 따른 선택", "for 반복문",
         "범위 생성", "while 반복문", "반복 제어", "언패킹", "번호와 병렬 순회", "함수와 반환값", "멤버십 검사",
         "길이와 집계 함수", "조건 표현식", "반복과 누적"]
MORE = ["컴프리헨션", "익명 함수", "정렬 함수와 정렬 기준", "함수 인자와 기본값", "예외 처리", "스택", "큐", "덱",
        "빈도표", "행렬과 격자", "순차 탐색", "이진 탐색", "누적 합", "투 포인터", "슬라이딩 윈도우", "탐욕법",
        "동적 계획법", "재귀와 종료 조건", "유클리드 호제법", "시뮬레이션"]
INTERESTS = ["게임", "축구", "농구", "야구", "요리", "베이킹", "음악", "아이돌", "영화", "웹툰", "여행", "캠핑", "등산",
             "반려동물", "식물 키우기", "쇼핑", "카페", "편의점", "주식", "가계부", "투두리스트", "다이어리", "공부 계획",
             "도서관", "택배", "지하철", "자전거", "헬스", "날씨", "보드게임", "포켓몬", "e스포츠", "유튜브", "사진",
             "패션", "자동차", "우주", "공룡", "코딩 대회", "학교 급식"]

ALT_SYS = "너는 파이썬 강사다. JSON 객체 하나만 출력한다."
ALT_FUNC = ("아래 문제의 정답 함수와 같은 동작을 하는 다른 풀이 3개를 써라. 출제 의도의 방법은 반드시 지키되, "
            "변수 이름·반복 방식·조건 쓰는 법을 서로 다르게 한다. 함수 이름과 매개변수는 그대로, docstring 은 빼고, "
            "print·input 없이 Python 3.9 표준 라이브러리만 쓴다.\n"
            '출력 형식: {"answers": ["함수 코드", "함수 코드", "함수 코드"]}')
ALT_BLANK = ("아래 빈칸 문제에서 빈칸 줄에 들어가 정답과 같은 동작을 하는 다른 한 줄 3개를 써라 (들여쓰기 없이). "
             "출제 의도의 방법은 지킨다.\n"
             '출력 형식: {"answers": ["한 줄", "한 줄", "한 줄"]}')
BUG_FUNC = ("아래 문제를 푸는 초보 학습자의 답 3개를 써라. 각 답에는 초보자가 흔히 하는 실수(경계 조건 누락, "
            "off-by-one, 조건 반대로 쓰기, 특수한 경우 빠뜨리기, 누적 변수 초기화 위치 등)를 딱 한 군데씩, "
            "서로 다른 종류로 넣는다. 실수가 있다는 주석이나 설명은 쓰지 않는다. 함수 이름과 매개변수는 그대로, docstring 은 뺀다.\n"
            '출력 형식: {"answers": ["함수 코드", "함수 코드", "함수 코드"]}')
BUG_BLANK = ("아래 빈칸 문제를 푸는 초보 학습자가 빈칸 줄에 쓸 법한 틀린 한 줄 3개를 써라 (들여쓰기 없이). "
             "문법은 맞지만 결과가 틀리는, 서로 다른 종류의 실수로 한다.\n"
             '출력 형식: {"answers": ["한 줄", "한 줄", "한 줄"]}')
INTENT_FUNC = ("아래 문제를 출제 의도의 '방법'을 쓰지 않고 다른 방식(내장 함수, 다른 자료구조 등)으로 푼 함수 1개를 써라. "
               "결과는 정답과 똑같이 맞아야 한다. 함수 이름과 매개변수는 그대로, docstring 은 뺀다.\n"
               '출력 형식: {"answers": ["함수 코드"]}')

_lock = threading.Lock()


def log(*a):
    with _lock:
        print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------- 파일

def path(stage):
    return os.path.join(OUT, stage + ".jsonl")


def load(stage):
    try:
        with open(path(stage), encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]
    except FileNotFoundError:
        return []


def append(stage, row):
    with _lock:
        with open(path(stage), "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- 교사 호출

def chat(messages, temp, max_tokens):
    """서비스(ai_server.chat)와 같은 옵션으로 부른다"""
    body = json.dumps({"messages": messages, "temperature": temp, "max_tokens": max_tokens,
                       "response_format": {"type": "json_object"},
                       "chat_template_kwargs": {"enable_thinking": False}}).encode("utf-8")
    req = urllib.request.Request(URL + "/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=900) as f:
                d = json.load(f)
            c = d["choices"][0]
            return c["message"]["content"] or "", c.get("finish_reason")
        except OSError as e:
            log("교사 호출 실패, 다시", repr(e)[:120])
            time.sleep(5 * (attempt + 1))
    return "", "error"


def parse(text):
    t = text.strip()
    m = re.search(r"\{.*\}", t, re.S)
    try:
        return json.loads(m.group(0) if m else t)
    except ValueError:
        return None


def ask(r):
    """서비스 단계 요청. 서비스처럼 형식 검사에 걸리면 1번 더 받는다. (결과, None) 또는 (None, 이유)"""
    messages, temp, max_tokens = sp.build(r)
    why = None
    for _ in range(2):
        text, finish = chat(messages, temp, max_tokens)
        o = parse(text)
        why = "출력이 max_tokens 에서 잘림" if finish == "length" else sp.check(r["step"], o, r)
        if why is None:
            return o, None
    return None, why


def ask_list(prompt, problem_text, temp=0.8):
    text, _ = chat([{"role": "system", "content": ALT_SYS},
                    {"role": "user", "content": prompt + "\n\n" + problem_text}], temp, 2500)
    o = parse(text)
    xs = o.get("answers") if isinstance(o, dict) else None
    return [x for x in xs if isinstance(x, str) and x.strip()] if isinstance(xs, list) else []


def pool(fn, items, label):
    done = 0
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        for _ in ex.map(fn, items):
            done += 1
            if done % 20 == 0 or done == len(items):
                log("%s %d/%d" % (label, done, len(items)))


# ---------------------------------------------------------------- 실행 (학습자 답 + 테스트)

RUNNER = r'''
import json, sys
d = json.load(sys.stdin)
ns = {}
try:
    exec(compile(d["code"], "<answer>", "exec"), ns)
except BaseException as e:
    print(json.dumps({"load": "%s: %s" % (type(e).__name__, str(e)[:200])}))
    sys.exit()
res = []
for t in d["tests"]:
    try:
        exec(t, dict(ns))
        res.append(None)
    except AssertionError:
        res.append("AssertionError")
    except BaseException as e:
        res.append("%s: %s" % (type(e).__name__, str(e)[:200]))
print(json.dumps({"res": res}))
'''


def run_tests(code, tests):
    """백엔드 CPython 실행기와 같은 모양의 run_result (failures: 테스트 N / AssertionError 또는 예외)"""
    try:
        p = subprocess.run([sys.executable, "-I", "-c", RUNNER], input=json.dumps({"code": code, "tests": tests}),
                           capture_output=True, text=True, timeout=10)
        d = json.loads(p.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        d = {"load": "TimeoutError: 시간 초과"}
    except (ValueError, IndexError):
        d = {"load": "RuntimeError: 실행 실패"}
    if "load" in d:
        fails = [{"test": "테스트 %d" % (i + 1), "error": d["load"]} for i in range(len(tests))]
    else:
        fails = [{"test": "테스트 %d" % (i + 1), "error": e} for i, e in enumerate(d["res"]) if e]
    return {"type": "tests", "passed": len(tests) - len(fails), "total": len(tests), "failures": fails}


def fill_blank(blank_code, line):
    out = []
    for l in blank_code.splitlines():
        if l.strip() == "____":
            l = l[:len(l) - len(l.lstrip())] + line.strip()
        out.append(l)
    return "\n".join(out)


def full_code(p, sub):
    return fill_blank(p["blank_code"], sub) if p["form"] == "blank" else sub


# ---------------------------------------------------------------- 기계적 변형 (명백한 오답)

SWAPS = [(r"<=", "<"), (r"(?<![<>=!])<(?![<=])", "<="), (r">=", ">"), (r"(?<![<>=!-])>(?![>=])", ">="),
         (r"==", "!="), (r"!=", "=="), (r" \+ ", " - "), (r" - ", " + "), (r" \* ", " + "), (r"\+=", "-="),
         (r" and ", " or "), (r" or ", " and "), (r"\bTrue\b", "False"), (r"\bFalse\b", "True"),
         (r"\bmax\(", "min("), (r"\bmin\(", "max("), (r"\[0\]", "[1]"), (r"\[-1\]", "[0]"),
         (r"range\(len\(([^()]*)\)\)", r"range(len(\1) - 1)"), (r"range\(1, ", "range(0, "),
         (r"reverse=True", "reverse=False"), (r"\b1\b", "2"), (r"\b0\b", "1")]


def body_lines(code):
    """함수 본문 실행 줄 번호(0부터). def·docstring·주석·빈 줄 제외"""
    lines = code.splitlines()
    out, in_doc = [], False
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith(('"""', "'''")):
            if not (len(s) > 3 and s.endswith(('"""', "'''"))):
                in_doc = not in_doc
            continue
        if in_doc or not s or s.startswith(("#", "def ")):
            continue
        out.append(i)
    return out


def mutants(text, one_line):
    """한 줄만 바꾼 변형들. one_line 이면 text 자체가 한 줄 (빈칸 답)"""
    lines = text.splitlines()
    idx = [0] if one_line else body_lines(text)
    out = []
    for i in idx:
        for pat, rep in SWAPS:
            new, n = re.subn(pat, rep, lines[i], count=1)
            if n and new != lines[i]:
                out.append("\n".join(lines[:i] + [new] + lines[i + 1:]))
        s = lines[i].strip()
        if not one_line and s.startswith("return ") and len(idx) > 1:
            out.append("\n".join(lines[:i] + [lines[i].replace("return " + s[7:], "return None", 1)] + lines[i + 1:]))
    return out


# ---------------------------------------------------------------- 1. 출제

def gen_requests():
    rnd = random.Random(7)
    reqs = []
    for i in range(GEN_TRIES):
        level = "입문" if i % 2 == 0 else "중급"
        cl = BASIC if level == "입문" else BASIC + MORE
        pick = BASIC if level == "입문" else MORE + BASIC[::3]
        reqs.append({"step": "generate", "id": "p%03d" % i, "level": level, "interest": rnd.choice(INTERESTS),
                     "concept": pick[(i // 2) % len(pick)], "concept_list": cl,
                     "_shape": sp.GEN_SHAPES[rnd.randrange(len(sp.GEN_SHAPES))]})
    return reqs


def stage_gen():
    have = load("gen")
    done = {r["id"] for r in have}
    ok = {lv: sum(1 for r in have if r.get("ok") and r["level"] == lv) for lv in ("입문", "중급")}
    todo = [r for r in gen_requests() if r["id"] not in done]
    # 수준별 목표 (+10 여유). 2000건이 모자라면 run.sh 가 늘려서 다시 돌린다
    need = {lv: int(os.environ.get("GEN_NEED_" + k, N_PROBLEMS // 2 + 10)) for lv, k in (("입문", "BASIC"), ("중급", "MID"))}

    def one(r):
        if ok[r["level"]] >= need[r["level"]]:
            return
        o, why = ask(r)
        row = {"id": r["id"], "level": r["level"], "req": r, "ok": False}
        if o is None:
            row["why"] = why
        else:
            rr = run_tests(o["solution"], o["tests"])
            if rr["passed"] != rr["total"]:
                row["why"] = "정답이 자기 테스트를 통과 못 함 %d/%d" % (rr["passed"], rr["total"])
            else:
                row.update(ok=True, out=o)
                with _lock:
                    ok[r["level"]] += 1
        append("gen", row)

    pool(one, todo, "출제")
    log("출제 통과:", ok)


def problems():
    """통과한 출제 결과를 서비스 형식의 문제로. 입문 = 빈칸(blank), 중급 = 함수(function)"""
    out = []
    for g in load("gen"):
        if not g.get("ok"):
            continue
        o, r = g["out"], g["req"]
        sol = o["solution"]
        lines = sol.splitlines()
        p = {"id": g["id"], "level": g["level"], "form": "blank" if g["level"] == "입문" else "function",
             "problem": {"title": o["title"], "story": o["story"], "signature": o["signature"], "intent": o["intent"]},
             "solution": sol, "tests": o["tests"], "concept": o["concept"], "concept_list": r["concept_list"]}
        if p["form"] == "blank":
            ln = o["blank_line"]
            indent = lines[ln - 1][:len(lines[ln - 1]) - len(lines[ln - 1].lstrip())]
            p["blank_line"], p["answer"] = ln, lines[ln - 1].strip()
            p["blank_code"] = "\n".join(lines[:ln - 1] + [indent + "____"] + lines[ln:])
        else:
            p["answer"] = sol
        out.append(p)
    by = {lv: [p for p in out if p["level"] == lv] for lv in ("입문", "중급")}
    return by["입문"] + by["중급"]


def problem_text(p):
    s = "문제: %s\n```python\n%s\n```\n출제 의도: %s\n" % (p["problem"]["story"], p["problem"]["signature"], p["problem"]["intent"])
    if p["form"] == "blank":
        s += "\n빈칸 코드 (____ 가 빈칸):\n```python\n%s\n```\n정답 줄: %s" % (p["blank_code"], p["answer"])
    else:
        s += "\n정답 함수:\n```python\n%s\n```" % p["solution"]
    return s


# ---------------------------------------------------------------- 2. 채점 기준

def stage_rubric():
    done = {r["id"] for r in load("rubric")}
    todo = [p for p in problems() if p["id"] not in done]

    def one(p):
        r = {"step": "rubric", "level": p["level"], "form": p["form"], "problem": p["problem"], "answer": p["answer"]}
        if p["form"] == "blank":
            r.update(blank_code=p["blank_code"], blank_line=p["blank_line"])
        o, why = ask(r)
        append("rubric", {"id": p["id"], "criteria": o["criteria"] if o else None, "why": why})

    pool(one, todo, "채점 기준")


# ---------------------------------------------------------------- 3. 답안 후보

def norm(code):
    return "\n".join(l.rstrip() for l in code.strip().splitlines() if l.strip())


def stage_answers():
    done = {r["id"] for r in load("answers")}
    crit = {r["id"]: r["criteria"] for r in load("rubric") if r["criteria"]}
    todo = [p for p in problems() if p["id"] in crit and p["id"] not in done]

    def one(p):
        blank = p["form"] == "blank"
        text = problem_text(p)
        cands = [("correct", "given", p["answer"])]
        cands += [("correct", "alt", a) for a in ask_list(ALT_BLANK if blank else ALT_FUNC, text)]
        cands += [("obvious", "mutant", m) for m in mutants(p["answer"], blank)]
        cands += [("subtle", "learner", a) for a in ask_list(BUG_BLANK if blank else BUG_FUNC, text)]
        if not blank:
            cands += [("intent", "intent", a) for a in ask_list(INTENT_FUNC, text, temp=0.5)]
        rows = check_cands(p, cands, set())
        append("answers", {"id": p["id"], "cands": rows})
        log(p["id"], {k: sum(1 for r in rows if r["kind"] == k) for k in MIX})

    pool(one, todo, "답안")


def check_cands(p, cands, seen):
    """후보 답을 실행해 확정 판정을 붙인다. seen 에 있는(이미 본) 답은 뺀다"""
    blank = p["form"] == "blank"
    rows = []
    for kind, src, sub in cands:
        k = norm(sub)
        if not k or k in seen or (blank and "\n" in k):
            continue
        seen.add(k)
        rr = run_tests(full_code(p, sub), p["tests"])
        passed = rr["passed"] == rr["total"]
        # 확정 판정: 테스트 실패면 오류. 통과면 정답, 단 의도 위반으로 만든 답은 의도와 다름
        if kind in ("obvious", "subtle") and passed:
            continue            # 오답을 만들려 했는데 통과 → 버림
        if kind == "correct" and not passed:
            continue
        truth = "오류" if not passed else ("의도와 다름" if kind == "intent" else "정답")
        rows.append({"kind": "subtle" if kind == "intent" else kind, "src": src, "submission": sub.strip() if blank else sub,
                     "run_result": rr, "truth": truth})
    return rows


# ---------------------------------------------------------------- 4. 교사 채점

def pick_for_grading(cands):
    """종류별 목표 수 + 여유 2개씩. 교사 판정이 확정 판정과 다르면 버려지므로 넉넉히 채점한다"""
    rnd = random.Random(11)
    out = []
    for k, n in MIX.items():
        xs = [c for c in cands if c["kind"] == k]
        if k == "subtle":           # 의도와 다름 답은 1개 이상 들어가게 앞에 둔다
            xs = [c for c in xs if c["truth"] == "의도와 다름"][:1] + [c for c in xs if c["truth"] != "의도와 다름"]
        else:
            rnd.shuffle(xs)
        if k == "correct":          # 출제 정답은 항상 넣는다
            xs.sort(key=lambda c: c["src"] != "given")
        out += xs[:n + 2]
    return out


def grade_request(p, criteria, c):
    r = {"step": "grade", "level": p["level"], "form": p["form"], "problem": p["problem"], "criteria": criteria,
         "concept_list": p["concept_list"], "submission": c["submission"], "run_result": c["run_result"]}
    if p["form"] == "blank":
        r.update(blank_code=p["blank_code"], blank_line=p["blank_line"])
    return r


def stage_grade():
    probs = {p["id"]: p for p in problems()}
    crit = {r["id"]: r["criteria"] for r in load("rubric") if r["criteria"]}
    done = {(r["id"], r["n"]) for r in load("grade")}
    jobs = []
    for a in load("answers"):
        for n, c in enumerate(pick_for_grading(a["cands"])):
            if (a["id"], n) not in done:
                jobs.append((probs[a["id"]], crit[a["id"]], n, c))

    def one(job):
        p, criteria, n, c = job
        r = grade_request(p, criteria, c)
        t0 = time.time()
        o, why = ask(r)
        append("grade", {"id": p["id"], "n": n, "kind": c["kind"], "src": c["src"], "truth": c["truth"],
                         "req": r, "out": o, "why": why, "sec": round(time.time() - t0, 1)})

    pool(one, jobs, "채점")


def stage_more():
    """쓸 수 있는 답(교사 판정 = 확정 판정)이 PER+2 개 안 되는 문제를 채운다.
    채점 안 한 후보를 먼저 채점하고, 다 써도 모자라면 교사에게 답을 더 받는다 (최대 ROUNDS 번). 추가 채점은 n 100번부터"""
    rounds = int(os.environ.get("ROUNDS", "3"))
    probs = {p["id"]: p for p in problems()}
    crit = {r["id"]: r["criteria"] for r in load("rubric") if r["criteria"]}
    graded = {}
    for g in load("grade"):
        graded.setdefault(g["id"], []).append(g)
    cands = {a["id"]: a["cands"] for a in load("answers")}
    need = PER + 2

    def good(gs):
        return sum(1 for g in gs if g["out"] and g["out"]["verdict"] == g["truth"])

    def one(pid):
        p, gs = probs[pid], list(graded.get(pid, []))
        blank = p["form"] == "blank"
        seen = {norm(g["req"]["submission"]) for g in gs}
        queue = [c for c in cands[pid] if norm(c["submission"]) not in seen]
        n = max([g["n"] for g in gs if g["n"] >= 100] + [99]) + 1
        for _ in range(rounds + 1):
            while queue and good(gs) < need:
                c = queue.pop(0)
                r = grade_request(p, crit[pid], c)
                o, why = ask(r)
                g = {"id": pid, "n": n, "kind": c["kind"], "src": c["src"], "truth": c["truth"],
                     "req": r, "out": o, "why": why}
                append("grade", g)
                gs.append(g)
                n += 1
            if good(gs) >= need:
                break
            text = problem_text(p)
            new = [("correct", "alt", a) for a in ask_list(ALT_BLANK if blank else ALT_FUNC, text, temp=1.0)]
            new += [("subtle", "learner", a) for a in ask_list(BUG_BLANK if blank else BUG_FUNC, text, temp=1.0)]
            seen |= {norm(c["submission"]) for c in queue}
            queue += check_cands(p, new, seen)
        return good(gs)

    todo = [pid for pid in cands if pid in crit and good(graded.get(pid, [])) < need]
    log("모자란 문제", len(todo))
    pool(one, todo, "보충")


# ---------------------------------------------------------------- 5. 학습 데이터

def stage_build():
    probs = problems()
    graded = {}
    for g in load("grade"):
        graded.setdefault(g["id"], []).append(g)
    rnd = random.Random(3)
    chosen = {}
    stat = {"교사 실패": 0, "판정 불일치": 0}
    for p in probs:
        rows = sorted(graded.get(p["id"], []), key=lambda g: g["n"])
        good = []
        for g in rows:
            if g["out"] is None:
                stat["교사 실패"] += 1
            elif g["out"]["verdict"] != g["truth"]:
                stat["판정 불일치"] += 1
            else:
                good.append(g)
        pick = []
        for k, n in MIX.items():
            pick += [g for g in good if g["kind"] == k][:n]
        rest = [g for g in good if g not in pick]
        rnd.shuffle(rest)
        pick += rest[:PER - len(pick)]          # 모자란 종류는 다른 종류로 채운다
        if len(pick) == PER:
            chosen[p["id"]] = pick
    # 수준별로 같은 수, 평가용은 수준별 N_EVAL/2 개를 맨 뒤에서
    half = N_PROBLEMS // 2
    ids = {lv: [p["id"] for p in probs if p["level"] == lv and p["id"] in chosen][:half] for lv in ("입문", "중급")}
    if any(len(v) < half for v in ids.values()):
        log("문제가 모자람:", {k: len(v) for k, v in ids.items()}, "→ gen/answers/grade 를 더 돌려야 함")
    ev = set(ids["입문"][-N_EVAL // 2:] + ids["중급"][-N_EVAL // 2:])
    counts = {"train": 0, "eval": 0}
    files = {k: open(os.path.join(OUT, k + ".jsonl"), "w", encoding="utf-8") for k in counts}
    for lv in ("입문", "중급"):
        for pid in ids[lv]:
            split = "eval" if pid in ev else "train"
            for g in chosen[pid]:
                messages, _, _ = sp.build(g["req"])
                row = {"messages": messages + [{"role": "assistant", "content": json.dumps(g["out"], ensure_ascii=False)}],
                       "meta": {"id": pid, "level": lv, "kind": g["kind"], "truth": g["truth"], "score": g["out"]["score"]},
                       "req": g["req"]}
                files[split].write(json.dumps(row, ensure_ascii=False) + "\n")
                counts[split] += 1
    for f in files.values():
        f.close()
    verdicts = {}
    for pid in chosen:
        if any(pid in v for v in ids.values()):
            for g in chosen[pid]:
                verdicts[g["truth"]] = verdicts.get(g["truth"], 0) + 1
    log("학습 데이터:", counts, "판정 분포:", verdicts, "버린 것:", stat)


STAGES = {"gen": stage_gen, "rubric": stage_rubric, "answers": stage_answers, "grade": stage_grade, "more": stage_more,
          "build": stage_build}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    names = list(STAGES) if sys.argv[1:] == ["all"] else sys.argv[1:]
    for s in names:
        log("==", s)
        STAGES[s]()
