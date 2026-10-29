import glob
import os
import re
import shutil
import subprocess
import tempfile
import threading
from typing import Dict, Any, Optional, List

# 동시에 컴파일/실행할 수 있는 사용자 코드 수 (서버 과부하 방지)
_EXEC_SLOTS = threading.BoundedSemaphore(4)
# 출력은 이 크기까지만 읽어서 돌려줌 (무한 printf로 인한 메모리 폭주 방지)
MAX_OUTPUT_BYTES = 64 * 1024
COMPILE_TIMEOUT_SEC = 15
# gcc 진단 메시지: main.c:3:5: error: expected ';' before 'return'
_DIAG_RE = re.compile(r"main\.c:(\d+):(?:\d+:)?\s*(fatal error|error|warning):\s*(.*)")

# Windows 예외 코드 / POSIX 시그널 → 학생용 설명
_CRASH_CODES = {
    0xC0000005: ("메모리 접근 오류 (Segmentation Fault)",
                 "허락되지 않은 메모리에 접근해서 프로그램이 멈췄어요. 배열 범위를 벗어났거나, scanf에 &를 빠뜨렸거나, printf 서식 지정자(%d, %s)가 변수와 맞지 않는지 확인해보세요."),
    0xC0000094: ("0으로 나누기 (Division by Zero)",
                 "정수를 0으로 나눴어요. 나눗셈(/)이나 나머지(%) 연산의 오른쪽 값을 점검해보세요."),
    0xC00000FD: ("스택 오버플로 (Stack Overflow)",
                 "함수가 자기 자신을 끝없이 호출했거나, 너무 큰 배열을 함수 안에 만들었어요. 재귀 함수의 종료 조건을 확인해보세요."),
}
_SIGNALS = {-11: 0xC0000005, -8: 0xC0000094}


def find_gcc() -> Optional[str]:
    """gcc 위치 찾기: CSTEP_GCC 환경변수 → PATH → winget(WinLibs)/MSYS2 기본 설치 경로."""
    override = os.environ.get("CSTEP_GCC")
    if override and os.path.isfile(override):
        return override
    found = shutil.which("gcc")
    if found:
        return found
    candidates: List[str] = []
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        candidates += glob.glob(os.path.join(local, "Microsoft", "WinGet", "Packages",
                                             "BrechtSanders.WinLibs*", "mingw64", "bin", "gcc.exe"))
    candidates += [r"C:\msys64\ucrt64\bin\gcc.exe", r"C:\msys64\mingw64\bin\gcc.exe", r"C:\MinGW\bin\gcc.exe"]
    return next((c for c in candidates if os.path.isfile(c)), None)


def _child_env(workdir: str, extra_path: str = "") -> Dict[str, str]:
    """사용자 코드에는 서버 환경변수(비밀키 등)를 넘기지 않고 최소한만 전달."""
    env = {"TEMP": workdir, "TMP": workdir, "LANG": "C", "LC_ALL": "C"}
    if extra_path:
        env["PATH"] = extra_path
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


def explain_compile_error(stderr: str, code: str) -> Dict[str, Any]:
    """gcc 에러 메시지 중 첫 번째 error를 학생 눈높이의 한국어 설명으로 바꾼다."""
    first = None
    for m in _DIAG_RE.finditer(stderr):
        if m.group(2) != "warning":
            first = m
            break
    line = int(first.group(1)) if first else None
    msg = first.group(3).strip() if first else stderr.strip().splitlines()[-1] if stderr.strip() else ""
    # 링커 에러(undefined reference 등)는 줄 번호 형식이 아니므로 전체 메시지에서 찾는다
    low = (msg if first else stderr).lower()
    at = f"{line}번째 줄" if line else "코드"

    concept, friendly = "C언어 기초 문법", f"{at}에서 컴파일 에러가 발생했어요: {msg}"
    if "expected ';'" in low:
        concept, friendly = "세미콜론(;) 누락", f"{at} 끝에 세미콜론(;)이 빠졌어요! C언어에서는 문장이 끝날 때마다 ';'를 꼭 붙여야 해요."
    elif "missing terminating" in low:
        concept, friendly = "문자열 따옴표 닫기", f"{at}에서 시작한 문자열의 닫는 큰따옴표(\")가 빠졌어요."
    elif "no such file or directory" in low and ".h" in low:
        concept, friendly = "헤더 파일(#include) 이름", f"{at}의 #include에 적은 헤더 파일 이름이 잘못됐어요. 철자를 확인해보세요. (예: <stdio.h>)"
    elif "include '<" in low or ("implicit declaration of function" in low and any(f in low for f in ("printf", "scanf", "puts", "strlen", "strcpy", "malloc", "sqrt"))):
        concept, friendly = "#include 누락", f"{at}에서 쓴 함수를 사용하려면 맨 위에 알맞은 #include가 필요해요. printf라면 #include <stdio.h>를 넣어주세요."
    elif "implicit declaration of function" in low:
        concept, friendly = "선언되지 않은 함수", f"{at}에서 아직 만들지 않은(또는 철자가 틀린) 함수를 호출했어요. 함수는 호출하는 곳보다 위에 정의하거나 선언해야 해요."
    elif "undeclared" in low:
        concept, friendly = "선언되지 않은 변수", f"{at}에서 선언하지 않은 이름을 사용했어요. 'int 이름 = 값;'처럼 먼저 선언했는지, 철자와 대소문자가 맞는지 확인해보세요."
    elif "stray" in low:
        concept, friendly = "잘못된 문자", f"{at}에 C언어가 이해할 수 없는 문자가 있어요. 한글 따옴표(“ ”)나 전각 기호(；，)를 영문 기호로 바꿔보세요."
    elif "expected declaration or statement at end of input" in low or "expected '}'" in low:
        concept, friendly = "중괄호 { } 짝 맞추기", f"{at} 근처에서 열린 중괄호 '{{'가 제대로 닫히지 않았어요. 여는 괄호와 닫는 괄호의 개수를 세어보세요."
    elif re.search(r"expected '[\)\]]'", low) or "expected expression before ')'" in low:
        concept, friendly = "괄호 짝 맞추기", f"{at}에서 소괄호 ( ) 또는 대괄호 [ ]의 짝이 맞지 않아요."
    elif "lvalue required" in low:
        concept, friendly = "대입 규칙", f"{at}의 대입 방식이 올바르지 않아요. '=' 왼쪽에는 값을 넣을 변수가 와야 해요. 같은지 비교하려면 '=='를 쓰세요."
    elif "too few arguments" in low or "too many arguments" in low:
        concept, friendly = "함수 인자 개수", f"{at}에서 함수를 호출할 때 넘긴 값의 개수가 함수 정의와 달라요."
    elif "redefinition" in low or "redeclaration" in low or "conflicting types" in low:
        concept, friendly = "중복 선언", f"{at}에서 같은 이름의 변수나 함수를 두 번 만들었어요. 이름을 바꾸거나 하나를 지워주세요."
    elif "incompatible" in low:
        concept, friendly = "자료형 불일치", f"{at}에서 서로 맞지 않는 자료형을 대입하거나 넘겼어요. 변수의 자료형(int, char, 포인터 등)을 확인해보세요."
    elif "undefined reference to `winmain" in low or "undefined reference to `main" in low:
        concept, friendly = "main 함수 없음", "C 프로그램은 항상 main 함수에서 시작해요. int main(void) { ... } 를 만들어주세요."
    elif "undefined reference" in low:
        concept, friendly = "함수 정의 없음", "호출한 함수의 본문(정의)을 찾을 수 없어요. 함수 이름의 철자를 확인해보세요."
    elif "expected" in low:
        concept, friendly = "문법 구조 오류", f"{at} 근처의 문법이 맞지 않아요. 바로 윗줄의 세미콜론(;)이나 괄호도 함께 확인해보세요. ({msg})"

    lines = code.split("\n")
    return {
        "error_type": "CompileError",
        "line": line,
        "concept": concept,
        "message": friendly,
        "raw_error": stderr.strip(),
        "line_code": lines[line - 1].strip() if line and 0 < line <= len(lines) else "",
    }


def explain_runtime_error(returncode: int, output: str) -> Dict[str, Any]:
    code = _SIGNALS.get(returncode, returncode & 0xFFFFFFFF)
    if code in _CRASH_CODES:
        concept, message = _CRASH_CODES[code]
        return _fail("runtime", concept, message, f"Process crashed (exit code 0x{code:08X})", output=output)
    return _fail("runtime", "프로그램 비정상 종료",
                 f"프로그램이 0이 아닌 값({returncode})으로 끝났어요. main 함수 마지막에 'return 0;'을 썼는지 확인해보세요.",
                 f"Exit code {returncode}", output=output)


def run_code_safely(code: str, timeout_sec: float = 2.5) -> Dict[str, Any]:
    """
    C 코드를 gcc로 컴파일한 뒤 별도 프로세스에서 시간 제한을 두고 실행한다.
    NOTE: 임시 폴더 격리 + 시간 제한 정도의 기본 보호만 합니다. 외부 공개 서비스라면 Docker 등 별도 샌드박스가 필요합니다.
    """
    gcc = find_gcc()
    if not gcc:
        return _fail("system", "C 컴파일러 없음",
                     "서버에 C 컴파일러(gcc)가 설치되어 있지 않아요. 관리자에게 MinGW-w64 gcc 설치를 요청해주세요.",
                     "gcc not found")

    if not _EXEC_SLOTS.acquire(timeout=5):
        return _fail("system", "서버 혼잡", "지금 실행 요청이 많아요. 잠시 후 다시 실행해주세요.", "Execution slots exhausted")
    try:
        with tempfile.TemporaryDirectory(prefix="cstep_run_", ignore_cleanup_errors=True) as workdir:
            src = os.path.join(workdir, "main.c")
            exe = os.path.join(workdir, "main.exe" if os.name == "nt" else "main")
            out_path = os.path.join(workdir, "stdout.txt")
            err_path = os.path.join(workdir, "stderr.txt")
            with open(src, "w", encoding="utf-8", newline="\n") as f:
                f.write(code)

            # 1. 컴파일 (gcc가 자기 bin 폴더의 도구를 찾을 수 있도록 PATH에 넣어줌)
            gcc_bin = os.path.dirname(gcc)
            try:
                comp = subprocess.run(
                    [gcc, "main.c", "-o", os.path.basename(exe), "-std=c11", "-O0", "-Wall",
                     "-fdiagnostics-color=never", "-Werror=implicit-function-declaration", "-lm"],
                    stdin=subprocess.DEVNULL, capture_output=True, cwd=workdir,
                    env=_child_env(workdir, gcc_bin), timeout=COMPILE_TIMEOUT_SEC,
                )
            except subprocess.TimeoutExpired:
                return _fail("system", "컴파일 시간 초과", "코드를 컴파일하는 데 너무 오래 걸렸어요. 잠시 후 다시 시도해주세요.",
                             "Compile timeout")
            if comp.returncode != 0 or not os.path.isfile(exe):
                stderr = comp.stderr.decode("utf-8", errors="replace").replace(src, "main.c")
                err = explain_compile_error(stderr, code)
                return _fail("syntax", err["concept"], err["message"], err["raw_error"], err["line"])

            # 2. 실행
            try:
                with open(out_path, "wb") as out_f, open(err_path, "wb") as err_f:
                    proc = subprocess.run([exe], stdin=subprocess.DEVNULL, stdout=out_f, stderr=err_f,
                                          cwd=workdir, env=_child_env(workdir, gcc_bin), timeout=timeout_sec)
            except subprocess.TimeoutExpired:
                return _fail("timeout", "무한 루프(Infinite Loop) 주의",
                             "코드가 끝나지 않고 너무 오래 실행되었어요 (시간 초과). while문이나 for문의 탈출 조건(증감식 i++ 등)을 확인해보세요! "
                             "scanf로 입력을 기다리는 코드도 이 연습장에서는 멈춰버려요.",
                             f"TimeoutExpired: Execution exceeded {timeout_sec} seconds")
            output = _read_capped(out_path)
    except Exception as e:
        return _fail("system", "실행 시스템 오류", f"실행 중 예기치 못한 문제가 발생했습니다: {e}", str(e))
    finally:
        _EXEC_SLOTS.release()

    if proc.returncode != 0:
        return explain_runtime_error(proc.returncode, output)
    return {"success": True, "error_stage": None, "output": output}
