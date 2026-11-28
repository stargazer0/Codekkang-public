import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
from typing import Dict, Any, Optional, List

# 동시에 실행할 수 있는 사용자 코드 수 (서버 과부하 방지)
_EXEC_SLOTS = threading.BoundedSemaphore(4)
# 출력은 이 크기까지만 읽어서 돌려줌 (무한 print로 인한 메모리 폭주 방지)
MAX_OUTPUT_BYTES = 64 * 1024
# 트레이스백: File "main.py", line 3, in <module>
_FRAME_RE = re.compile(r'File "main\.py", line (\d+)')
_LAST_LINE_RE = re.compile(r"^(\w+(?:Error|Exception|Interrupt|Exit)?)(?::\s*(.*))?$")


def _child_env(workdir: str) -> Dict[str, str]:
    """사용자 코드에는 서버 환경변수(비밀키 등)를 넘기지 않고 최소한만 전달."""
    env = {"TEMP": workdir, "TMP": workdir, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    if os.name == "nt" and os.environ.get("SYSTEMROOT"):
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return env


def _read_capped(path: str) -> str:
    with open(path, "rb") as f:
        data = f.read(MAX_OUTPUT_BYTES + 1)
    text = data[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace").replace("\r\n", "\n")
    if len(data) > MAX_OUTPUT_BYTES:
        text += "\n... (출력이 너무 길어 64KB 이후는 생략되었어요)"
    return text


def _fail(stage: str, concept: str, message: str, raw: str, line: Optional[int] = None, output: str = "") -> Dict[str, Any]:
    return {"success": False, "error_stage": stage, "line": line, "concept": concept,
            "message": message, "raw_error": raw, "output": output}


def explain_python_error(stderr: str, user_line_count: int) -> Dict[str, Any]:
    """파이썬 트레이스백의 마지막 예외를 학생 눈높이의 한국어 설명으로 바꾼다."""
    lines = [l for l in stderr.strip().splitlines() if l.strip()]
    last = lines[-1].strip() if lines else ""
    m = _LAST_LINE_RE.match(last)
    etype, msg = (m.group(1), (m.group(2) or "")) if m else ("Error", last)
    low = msg.lower()

    # 채점용 코드가 뒤에 붙어 있으므로, 사용자가 쓴 줄 범위 안의 마지막 위치를 에러 줄로 본다
    frames = [int(n) for n in _FRAME_RE.findall(stderr)]
    user_frames = [n for n in frames if n <= user_line_count]
    line = user_frames[-1] if user_frames else None
    at = f"{line}번째 줄" if line else "코드"

    concept, friendly = "파이썬 기초 문법", f"{at}에서 오류가 났어요: {etype}: {msg}"
    if etype == "IndentationError" or etype == "TabError":
        concept = "들여쓰기"
        if "expected an indented block" in low:
            friendly = f"{at}: 콜론(:) 다음 줄이라 안쪽으로 들여써야 해요. 스페이스 4칸을 넣어보세요."
        elif "unexpected indent" in low:
            friendly = f"{at}: 이유 없이 안쪽으로 들어가 있어요. 윗줄과 시작 위치를 맞춰주세요."
        elif "unindent does not match" in low:
            friendly = f"{at}의 들여쓰기 칸 수가 위쪽 블록과 맞지 않아요. 같은 블록은 같은 칸 수(보통 4칸)로 맞춰주세요."
        else:
            friendly = f"{at}의 들여쓰기가 섞여 있어요. 탭과 스페이스를 섞지 말고 스페이스 4칸으로 통일해주세요."
    elif etype == "SyntaxError":
        concept = "문법 구조 오류"
        if "expected ':'" in low:
            concept, friendly = "콜론(:) 누락", f"{at} 끝에 콜론(:)이 빠졌어요. if / for / while / def 줄은 항상 ':'로 끝나요."
        elif "unterminated string" in low or "eol while scanning" in low or "unterminated triple" in low:
            concept, friendly = "따옴표 닫기", f"{at}에서 시작한 문자열의 닫는 따옴표가 빠졌어요."
        elif "was never closed" in low:
            concept, friendly = "괄호 짝 맞추기", f"{at}에서 연 괄호가 닫히지 않았어요. ( ) [ ] {{ }} 의 개수를 세어보세요."
        elif "unmatched" in low or "does not match opening" in low:
            concept, friendly = "괄호 짝 맞추기", f"{at}에 짝이 없는 닫는 괄호가 있어요."
        elif "invalid character" in low or "invalid non-printable" in low:
            concept, friendly = "잘못된 문자", f"{at}에 파이썬이 모르는 문자가 있어요. 한글 따옴표(“ ”)나 전각 기호를 영문 기호로 바꿔보세요."
        elif "forgot a comma" in low:
            concept, friendly = "쉼표 누락", f"{at}에서 값 사이에 쉼표(,)가 빠진 것 같아요."
        elif "cannot assign" in low or "maybe you meant '=='" in low:
            concept, friendly = "대입과 비교", f"{at}에서 '='를 잘못 썼어요. 같은지 비교하려면 '=='를 쓰세요."
        elif "'return' outside function" in low:
            concept, friendly = "return 위치", f"{at}의 return은 함수(def) 안에서만 쓸 수 있어요. 들여쓰기를 확인해보세요."
        elif "'break' outside loop" in low or "'continue' not properly in loop" in low:
            concept, friendly = "반복문 제어", f"{at}의 break/continue는 for나 while 안에서만 쓸 수 있어요."
        else:
            friendly = f"{at} 근처의 문법이 맞지 않아요. 콜론(:), 괄호, 따옴표를 차례로 확인해보세요. ({msg})"
    elif etype in ("NameError", "UnboundLocalError"):
        name = re.search(r"'(\w+)'", msg)
        name = name.group(1) if name else "이름"
        if etype == "UnboundLocalError":
            concept, friendly = "지역 변수", f"{at}에서 함수 안의 변수 '{name}'을(를) 값을 넣기 전에 읽었어요. 함수 안에서 먼저 값을 만들어주세요."
        else:
            concept, friendly = "정의되지 않은 이름", f"{at}에서 아직 만들지 않은 이름 '{name}'을(를) 썼어요. 철자·대소문자를 확인하고, 변수라면 먼저 값을 넣어주세요."
    elif etype == "TypeError":
        concept = "자료형 불일치"
        if "can only concatenate str" in low or ("unsupported operand" in low and "str" in low):
            friendly = f"{at}에서 글자(str)와 숫자를 바로 더했어요. str(숫자)로 바꾸거나 f-string(f\"{{값}}\")을 써보세요."
        elif "not callable" in low:
            friendly = f"{at}에서 함수가 아닌 값 뒤에 ( )를 붙였어요. 변수 이름이 함수 이름과 겹치지 않는지 확인해보세요."
        elif "positional argument" in low or "required positional" in low or "takes" in low:
            concept, friendly = "함수 인자 개수", f"{at}에서 함수에 넘긴 값의 개수가 def에 적은 매개변수 개수와 달라요."
        elif "not subscriptable" in low:
            friendly = f"{at}에서 [ ]로 꺼낼 수 없는 값(숫자, None 등)에 인덱스를 썼어요."
        elif "not iterable" in low:
            friendly = f"{at}에서 반복할 수 없는 값을 for문에 넣었어요. 숫자 n번 반복은 range(n)을 쓰세요."
        elif "nonetype" in low:
            friendly = f"{at}에서 None 값을 계산에 썼어요. 함수가 return으로 값을 돌려주는지 확인해보세요."
        else:
            friendly = f"{at}에서 서로 맞지 않는 자료형끼리 계산했어요. ({msg})"
    elif etype == "ValueError":
        concept = "값 변환 오류"
        friendly = (f"{at}에서 숫자로 바꿀 수 없는 글자를 int()/float()에 넣었어요."
                    if "invalid literal" in low or "could not convert" in low
                    else f"{at}에서 올바르지 않은 값을 썼어요. ({msg})")
    elif etype == "ZeroDivisionError":
        concept, friendly = "0으로 나누기", f"{at}에서 0으로 나눴어요. 나누기(/, //, %) 오른쪽 값이 0이 될 수 있는지 확인해보세요."
    elif etype == "IndexError":
        concept, friendly = "인덱스 범위", f"{at}에서 리스트 범위를 벗어났어요. 길이가 n이면 인덱스는 0부터 n-1까지예요."
    elif etype == "KeyError":
        concept, friendly = "딕셔너리 키 없음", f"{at}에서 딕셔너리에 없는 키 {msg}를 꺼냈어요. in으로 먼저 확인하거나 .get(키, 기본값)을 써보세요."
    elif etype == "AttributeError":
        concept, friendly = "없는 메서드/속성", f"{at}에서 그 자료형에 없는 기능을 불렀어요. ({msg}) 메서드 철자를 확인해보세요."
    elif etype == "RecursionError":
        concept, friendly = "재귀 종료 조건", "함수가 자기 자신을 끝없이 호출했어요. 재귀 함수에 멈추는 조건(base case)이 있는지 확인해보세요."
    elif etype in ("ModuleNotFoundError", "ImportError"):
        concept, friendly = "모듈 가져오기", f"{at}에서 가져올 수 없는 모듈을 import했어요. 이 연습장에서는 파이썬 기본 모듈만 쓸 수 있어요."
    elif etype == "EOFError":
        concept, friendly = "input() 사용", "이 연습장에서는 input()으로 키보드 입력을 받을 수 없어요. 값을 변수에 직접 넣어서 연습해보세요."

    return {"line": line, "concept": concept, "message": friendly, "raw_error": stderr.strip(),
            "error_type": etype}


def _execute(source: str, user_line_count: int, timeout_sec: float) -> Dict[str, Any]:
    """
    파이썬 코드를 별도 프로세스(-I: 격리 모드)에서 시간 제한을 두고 실행한다.
    NOTE: 임시 폴더 격리 + 시간 제한 정도의 기본 보호만 합니다. 외부 공개 서비스라면 Docker 등 별도 샌드박스가 필요합니다.
    """
    if not _EXEC_SLOTS.acquire(timeout=5):
        return _fail("system", "서버 혼잡", "지금 실행 요청이 많아요. 잠시 후 다시 실행해주세요.", "Execution slots exhausted")
    try:
        with tempfile.TemporaryDirectory(prefix="pystep_run_", ignore_cleanup_errors=True) as workdir:
            src = os.path.join(workdir, "main.py")
            out_path = os.path.join(workdir, "stdout.txt")
            err_path = os.path.join(workdir, "stderr.txt")
            with open(src, "w", encoding="utf-8", newline="\n") as f:
                f.write(source)
            try:
                with open(out_path, "wb") as out_f, open(err_path, "wb") as err_f:
                    proc = subprocess.run([sys.executable, "-I", "-X", "utf8", "main.py"],
                                          stdin=subprocess.DEVNULL, stdout=out_f, stderr=err_f,
                                          cwd=workdir, env=_child_env(workdir), timeout=timeout_sec)
            except subprocess.TimeoutExpired:
                return _fail("timeout", "무한 루프(Infinite Loop) 주의",
                             "코드가 끝나지 않고 너무 오래 실행되었어요 (시간 초과). while문의 탈출 조건이나 "
                             "재귀 함수의 종료 조건을 확인해보세요!",
                             f"TimeoutExpired: Execution exceeded {timeout_sec} seconds")
            output = _read_capped(out_path)
            stderr = _read_capped(err_path).replace(src, "main.py")
    except Exception as e:
        return _fail("system", "실행 시스템 오류", f"실행 중 예기치 못한 문제가 발생했습니다: {e}", str(e))
    finally:
        _EXEC_SLOTS.release()

    if proc.returncode != 0:
        err = explain_python_error(stderr, user_line_count)
        stage = "syntax" if err["error_type"] in ("SyntaxError", "IndentationError", "TabError") else "runtime"
        return _fail(stage, err["concept"], err["message"], err["raw_error"], err["line"], output)
    return {"success": True, "error_stage": None, "output": output}


def run_code_safely(code: str, timeout_sec: float = 3.0) -> Dict[str, Any]:
    return _execute(code, code.count("\n") + 1, timeout_sec)


# 채점용 코드: 사용자 코드 뒤에 붙여서 각 테스트를 실행하고, 결과를 표식 줄 하나로 출력한다
_HARNESS = '''

def __pystep_grade():
    import json as _j
    _res = []
    for _call, _exp in __PYSTEP_TESTS:
        try:
            _val = eval(_call)
            _res.append([_val == _exp, repr(_val)])
        except Exception as _e:
            _res.append([False, type(_e).__name__ + ": " + str(_e)])
    print({marker!r} + _j.dumps(_res, ensure_ascii=False))

__PYSTEP_TESTS = {tests}
__pystep_grade()
'''


def grade_function_task(code: str, tests: List[Dict[str, Any]], timeout_sec: float = 4.0) -> Dict[str, Any]:
    """
    tests: [{"call": "add(2, 3)", "expected": 5}, ...]
    사용자가 만든 함수를 테스트 호출로 채점한다. 표식은 매번 무작위라서 사용자 출력과 섞이지 않는다.
    """
    marker = f"@@PYSTEP_{secrets.token_hex(8)}@@"
    pairs = "[" + ", ".join(f"({t['call']!r}, {t['expected']!r})" for t in tests) + "]"
    source = code.rstrip("\n") + "\n" + _HARNESS.format(marker=marker, tests=pairs)
    run = _execute(source, code.count("\n") + 1, timeout_sec)
    if not run["success"]:
        return {**run, "passed": 0, "total": len(tests), "results": []}

    printed, raw = [], None
    for line in run["output"].split("\n"):
        if line.startswith(marker):
            raw = line[len(marker):]
        else:
            printed.append(line)
    if raw is None:
        return {**_fail("runtime", "채점 실패", "채점 결과를 받지 못했어요. 코드 중간에 exit()나 quit()를 쓰지 않았는지 확인해보세요.",
                        "grading marker missing"), "passed": 0, "total": len(tests), "results": []}
    try:
        outcome = json.loads(raw)
    except ValueError:
        outcome = []
    results = []
    for t, row in zip(tests, outcome):
        ok, got = (bool(row[0]), str(row[1])) if isinstance(row, list) and len(row) == 2 else (False, "?")
        results.append({"call": t["call"], "expected": repr(t["expected"]), "got": got[:300], "ok": ok,
                        "hidden": bool(t.get("hidden"))})
    passed = sum(1 for r in results if r["ok"])
    return {"success": True, "error_stage": None, "output": "\n".join(printed).strip(),
            "passed": passed, "total": len(tests), "results": results}
