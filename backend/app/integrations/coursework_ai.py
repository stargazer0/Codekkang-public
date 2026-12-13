"""Department coursework client, learner workflow, and standalone contract probe."""

import argparse
import ast
import asyncio
from dataclasses import dataclass, field
from functools import lru_cache
from hashlib import sha256
import getpass
import ipaddress
import json
import os
from pathlib import PurePosixPath
import sys
from urllib.parse import urlsplit
from uuid import uuid4
import warnings

import httpx

from .. import ai_failures
from ..coursework_store import enabled as _live_enabled
from .department_ai import _object
from . import coursework_cpython as cpython
from . import coursework_runner as runner


UPSTREAM_ERRORS = {"bad_request", "unauthorized", "gpu_busy", "model_load_failed", "invalid_json", "timeout"}
CAMPUS_HTTP_ENDPOINT = "http://campus.example.invalid:18080/ai"
CONCEPTS = ["변수", "연산", "함수", "리스트", "반복문"]
PROBLEM = {
    "story": "학습 기록 목록의 합계를 계산합니다.",
    "signature": "def total_minutes(minutes: list[int]) -> int:",
    "intent": "목록의 정수 값을 더하고 빈 목록에는 0을 반환합니다.",
}
REFERENCE_CODE = "def total_minutes(minutes: list[int]) -> int:\n    return sum(minutes)"
TEST_CASES = [([], 0), ([4], 4), ([2, 3, 5], 10)]
TEXT_BYTES = 65_535
QUEUE_SECONDS = 110
GPU_SLOTS = 4
_sent_requests = set()


@lru_cache(maxsize=1)
def _slots(loop):
    # The web container runs one Uvicorn event loop, including its pool worker.
    # Standalone probes and tests may start a new loop after the last one closes.
    return asyncio.BoundedSemaphore(GPU_SLOTS)


async def _dispatch(step, send):
    slots = _slots(asyncio.get_running_loop())
    try:
        async with asyncio.timeout(QUEUE_SECONDS):
            await slots.acquire()
    except TimeoutError:
        raise CourseworkError(f"{step}: queue_timeout") from None

    def finished(task):
        slots.release()
        _sent_requests.discard(task)
        if not task.cancelled():
            task.exception()  # Observe failures even if a speculative draft was discarded.

    # Cancelling an HTTP caller does not stop inference. Drain the already sent
    # response before reusing this slot. A cancelled waiter sends nothing.
    task = asyncio.create_task(send())
    _sent_requests.add(task)
    task.add_done_callback(finished)
    return await asyncio.shield(task)


class CourseworkError(Exception):
    """A controlled error suitable for diagnostic output."""


class RejectedExercise(CourseworkError):
    def __init__(self, feedback, reason="unusable_tests"):
        super().__init__(f"generate: {reason}")
        self.feedback = feedback


class RejectedRunnerSyntax(RejectedExercise):
    """The generated exercise cannot be parsed or represented by the bounded runner."""

    def __init__(self, feedback, reason="runner_syntax"):
        super().__init__(feedback, reason)


class RejectedGrade(CourseworkError):
    def __init__(self, feedback, reason="invalid_response", *, validated_item_score=None):
        super().__init__(f"grade: {reason}")
        self.feedback = feedback
        self.validated_item_score = validated_item_score


# The department's generate prompt forwards interest, but ignores additional JSON keys.
RUNNER_INSTRUCTIONS = """CcleCcle Python 실행기 출제 조건:
선택한 개념을 한 개의 짧은 순수 함수로 연습시킨다. 자동 선택이면 아래 문법으로 풀 수 있는 개념을 목록에서 고른다.
입력과 출력은 작은 정수 또는 평평한 정수 리스트 위주다. 단순 변수 대입, 산술, 비교, if/else, for, return을 사용한다.
호출이 필요하면 sum, len, min, max, abs, range 또는 리스트의 append만 사용하고 인자는 위치로 전달한다.
import, 입출력, 문자열 메서드, round, enumerate, 컴프리헨션, 제너레이터, 슬라이싱, 재귀, 사전, 집합, 중첩 리스트를 쓰지 않는다.
while, break, continue, for-else, 다중 대입을 쓰지 않는다. 건너뛸 항목은 if 조건으로 처리하고 for가 끝난 후 결과를 반환한다.
signature와 solution의 함수명·인자를 일치시키고 blank_line은 solution에서 실행문이 시작되는 실제 줄 번호(1부터)로 정한다.
tests는 서로 다른 작은 리터럴 입력의 단일 문자열 assert 5개를 작성한다. 형태 예: assert total([2, 3]) == 5
각 assert에 실제 함수명과 손으로 계산한 기댓값을 사용한다. 제목·설명에는 출제 규칙이나 정답 코드를 넣지 않는다."""

REPAIR_EXAMPLE = """더 단순한 문제로 새로 출제해도 된다. 아래는 허용 문법의 예다. 선택한 개념에 맞게 문제와 함수를 작성한다.
```python
def count_positive(values):
    count = 0
    for value in values:
        if value > 0:
            count += 1
    return count
```
검사 예: assert count_positive([-1, 0, 2, 9]) == 2
최종 JSON을 내기 전 참조 풀이의 모든 줄과 서로 다른 다섯 입력의 기댓값을 다시 확인한다."""


def _validate_selection(step, payload):
    choices = payload.get("concept_list")
    selection = payload.get("concept")
    if (not isinstance(choices, list) or not choices
            or not all(isinstance(c, str) and c.strip() for c in choices)
            or not isinstance(selection, str) or (selection != "auto" and selection not in choices)
            or not all(isinstance(payload.get(k), list) and all(isinstance(c, str) for c in payload[k])
                       for k in ("recent_wrong_concepts", "recent_practiced_concepts"))):
        raise CourseworkError(f"{step}: bad_request")


@dataclass(frozen=True)
class CourseworkClient:
    endpoint: str
    key: str = field(repr=False)
    allow_private_http: bool = False
    transport: httpx.AsyncBaseTransport | None = field(default=None, repr=False)
    uds: str | None = None

    def __post_init__(self):
        url = urlsplit(self.endpoint)
        if (url.scheme not in ("https", "http") or not url.hostname or url.username is not None
                or url.query or url.fragment or url.path != "/ai"):
            raise ValueError("Supply the exact HTTP(S) endpoint ending in /ai.")
        if url.scheme == "http" and not self.allow_private_http and not _loopback(url.hostname):
            raise ValueError("Use HTTPS, a loopback tunnel, or --private-http on an approved private route.")
        if not self.key or any(not 33 <= ord(c) <= 126 for c in self.key):
            raise ValueError("A valid API key is required.")
        if self.uds and (not PurePosixPath(self.uds).is_absolute() or url.scheme != "http" or not _loopback(url.hostname)):
            raise ValueError("Use a loopback HTTP endpoint with an absolute Unix socket path.")

    async def request(self, step, payload, *, request_id=None):
        if step in ("generate", "topic"):
            _validate_selection(step, payload)
        request_id = request_id or str(uuid4())
        body = {**payload, "request_id": request_id, "step": step}
        if step == "grade" and not set(payload).isdisjoint({"answer", "solution"}):
            raise CourseworkError("grade: invalid_request")
        return await _dispatch(step, lambda: self._send(step, payload, request_id, body))

    async def _send(self, step, payload, request_id, body):
        try:
            async with asyncio.timeout(120):
                transport = httpx.AsyncHTTPTransport(uds=self.uds) if self.uds else self.transport
                async with httpx.AsyncClient(transport=transport, timeout=120, trust_env=False) as client:
                    async with client.stream(
                        "POST", self.endpoint, json=body, follow_redirects=False,
                        headers={"X-API-Key": self.key, "Accept-Encoding": "identity"},
                    ) as response:
                        status = response.status_code
                        if status in (401, 403):
                            raise CourseworkError(f"{step}: unauthorized")
                        if 300 <= status < 400:
                            raise CourseworkError(f"{step}: http_{status}")
                        data = bytearray()
                        if response.headers.get("content-encoding", "identity").lower() != "identity":
                            raise ValueError("Unexpected content encoding")
                        async for chunk in response.aiter_bytes():
                            if len(data) + len(chunk) > 256 * 1024:
                                raise ValueError("Response is too large")
                            data.extend(chunk)
            try:
                result, meta = _decode(data, status, step, request_id)
            except (ValueError, TypeError, RecursionError):
                if status >= 400:
                    raise CourseworkError(f"{step}: http_{status}") from None
                raise
        except (TimeoutError, httpx.TimeoutException):
            raise CourseworkError(f"{step}: timeout") from None
        except httpx.HTTPError:
            raise CourseworkError(f"{step}: network_error") from None
        except (ValueError, TypeError, RecursionError):
            raise CourseworkError(f"{step}: invalid_response") from None
        if step in ("generate", "topic"):
            selected = result.get("concept")
            if payload["concept"] == "auto":
                if selected == "auto" or selected not in payload["concept_list"]:
                    raise CourseworkError(f"{step}: unknown_concept")
            elif selected != payload["concept"]:
                raise CourseworkError(f"{step}: concept_mismatch")
        return result, meta


def _loopback(host):
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def configured_client():
    endpoint = os.getenv("COURSEWORK_AI_ENDPOINT", "")
    key = os.getenv("COURSEWORK_AI_API_KEY", "")
    allow_private = os.getenv("COURSEWORK_AI_PRIVATE_HTTP", "").lower() == "true"
    allow_campus = (endpoint == CAMPUS_HTTP_ENDPOINT
                    and os.getenv("COURSEWORK_AI_ALLOW_CAMPUS_HTTP", "").lower() == "true")
    try:
        return CourseworkClient(endpoint, key, allow_private_http=allow_private or allow_campus,
                                uds=os.getenv("COURSEWORK_AI_UDS") or None)
    except ValueError:
        raise CourseworkError("coursework: unconfigured") from None


def _check_utf8_json(value):
    # MariaDB stores the accepted response as UTF-8 JSON with finite numbers.
    json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")


def _decode(data, status, step, request_id):
    try:
        body = _object(data)
    except (ValueError, RecursionError):
        if step == "grade" and status == 200:
            raise RejectedGrade("채점 응답을 중복 키가 없는 완전한 JSON 객체 하나로 반환하세요.") from None
        raise
    if body.get("request_id") != request_id or body.get("step") != step:
        raise ValueError("Response does not match the request")
    meta = body.get("meta")
    if isinstance(meta, dict) and "fake" in meta and meta["fake"] is not False:
        raise CourseworkError(f"{step}: fake_provider")
    if body.get("ok") is False:
        error = body.get("error")
        if step == "grade" and error == "invalid_json":
            raise RejectedGrade("학과 서버의 JSON 형식 검사가 실패했습니다. 필수 필드와 자료형을 확인하세요.", "invalid_json")
        if isinstance(error, str) and error in UPSTREAM_ERRORS:
            raise CourseworkError(f"{step}: {error}")
        raise ValueError("Unknown upstream error")
    result = body.get("result")
    if status != 200 or body.get("ok") is not True or not isinstance(meta, dict):
        raise ValueError("Invalid success envelope")
    elapsed = meta.get("elapsed_sec")
    if (not isinstance(meta.get("model"), str) or not 0 < len(meta["model"]) <= 150
            or type(elapsed) not in (int, float) or not 0 <= elapsed < float("inf")
            or type(meta.get("cold_start")) is not bool
            or type(meta.get("retried")) is not int or meta["retried"] < 0):
        raise ValueError("Invalid metadata")
    if step == "grade":
        _check_utf8_json({k: v for k, v in body.items() if k != "result"})
        if not isinstance(result, dict):
            raise RejectedGrade("result에 채점 필드가 담긴 JSON 객체를 반환하세요.")
        try:
            _check_utf8_json(result)
        except (ValueError, RecursionError):
            raise RejectedGrade("result를 올바른 UTF-8 JSON으로 반환하세요. 모든 숫자는 유한해야 합니다.") from None
    else:
        if not isinstance(result, dict):
            raise ValueError("Expected a result object")
        _check_utf8_json(body)
    return result, {"request_id": request_id, **{k: meta[k] for k in ("model", "elapsed_sec", "cold_start", "retried")}}


def _rubric(result):
    items = result.get("criteria")
    if not isinstance(items, list) or not items:
        raise CourseworkError("rubric: invalid_response")
    points = {}
    for row in items:
        label = row.get("item") if isinstance(row, dict) else None
        if (not isinstance(label, str) or not label.strip() or label in points
                or type(row.get("points")) is not int or not 0 < row["points"] <= 100):
            raise CourseworkError("rubric: invalid_response")
        points[label] = row["points"]
    if sum(points.values()) != 100:
        raise CourseworkError("rubric: invalid_response")
    return points


def _grade(result, points):
    items = result.get("items")
    if not isinstance(items, list) or len(items) != len(points):
        raise RejectedGrade(f"items에는 0점 항목을 포함해 기준표의 {len(points)}개 항목을 모두 한 번씩 넣으세요.")
    seen = set()
    score = 0
    for index, row in enumerate(items):
        label = row.get("item") if isinstance(row, dict) else None
        if not isinstance(label, str) or label not in points or label in seen:
            raise RejectedGrade(f"items[{index}].item에 아직 사용하지 않은 criteria의 항목명을 정확하게 복사하세요.")
        if type(row.get("max")) is not int or row["max"] != points[label]:
            raise RejectedGrade(f"items[{index}].max에 해당 항목의 원래 배점 {points[label]}을 정수로 넣으세요.")
        if type(row.get("earned")) is not int or not 0 <= row["earned"] <= points[label]:
            raise RejectedGrade(f"items[{index}].earned에 0부터 해당 배점 {points[label]} 사이의 정수를 넣으세요.")
        if not isinstance(row.get("reason"), str):
            raise RejectedGrade(f"items[{index}].reason에 해당 항목의 채점 이유를 문자열로 넣으세요.")
        seen.add(label)
        score += row["earned"]
    if result.get("verdict") not in ("정답", "오류", "의도와 다름"):
        raise RejectedGrade("verdict에는 정답, 오류, 의도와 다름 중 하나만 넣으세요.")
    for key in ("errors", "improvements", "concepts_to_review"):
        if not isinstance(result.get(key), list):
            raise RejectedGrade(f"{key}를 JSON 배열로 반환하세요. 해당 내용이 없으면 []를 쓰세요.")
    if not isinstance(result.get("feedback"), str) or not result["feedback"].strip():
        raise RejectedGrade("feedback에 학습자가 읽을 수 있는 채점 피드백을 문자열로 넣으세요.")
    if not isinstance(result.get("fixed_code"), str):
        raise RejectedGrade("fixed_code를 문자열로 반환하세요. 수정 코드가 없으면 빈 문자열을 쓰세요.")
    reported = result.get("score")
    if type(reported) is not int or reported != score:
        previous = f"score={reported}" if type(reported) is int and 0 <= reported <= 100 else "score가 유효한 정수가 아님"
        raise RejectedGrade(f"이전 응답의 {previous}, 검증된 items[].earned 합계={score}. "
                            "기준별 득점이 그대로면 이 합계를, 득점을 수정하면 다시 더한 값을 score에 쓰세요.",
                            validated_item_score=score)
    return {"score": score, "verdict": result["verdict"], "criteria_count": len(points)}


def _generation(result, step):
    simple = step == "generate"
    texts = ("title", "story", "intent", "signature", "solution") if simple else ("title", "description", "intent")
    lists = ("tests", "concepts") if simple else ("requirements", "examples", "constraints", "concepts", "hints")
    if (not all(isinstance(result.get(k), str) and result[k].strip() for k in texts)
            or not all(isinstance(result.get(k), list) for k in lists)):
        raise CourseworkError(f"{step}: invalid_response")
    if simple and (len(result["tests"]) < 3 or not all(isinstance(t, str) and t.strip() for t in result["tests"])
                   or type(result.get("blank_line")) is not int
                   or not 1 <= result["blank_line"] <= len(result["solution"].splitlines())):
        raise CourseworkError(f"{step}: invalid_response")


def _reference_tests(code, tests):
    proof = cpython.run_tests(code, tests)
    if proof["failures"]:
        first = proof["failures"][0]
        raise RejectedExercise(
            f"{proof['passed']}/{proof['total']} passed. {first['test']}: {first['error']}. "
            "Check the reference solution and expected return values."
        )


def _prepare_exercise(result, concepts, *, use_cpython=False, verify_cases=None):
    # The full function, original tests and rubric are private task state. Build
    # the starter from the declaration so an upstream implementation accidentally
    # included in the signature field cannot become initial learner code.
    if (not all(
            isinstance(result.get(k), str) and result[k].strip()
            for k in ("title", "story", "intent", "signature", "solution"))
            or not isinstance(result.get("concepts"), list)
            or not all(isinstance(c, str) for c in result["concepts"])
            or not isinstance(result.get("tests"), list) or not 3 <= len(result["tests"]) <= runner.MAX_TESTS):
        raise RejectedExercise("Supply title, story, intent, signature, solution, concepts and 5 short tests.", "invalid_response")
    if any(result["solution"].strip() in result[k] for k in ("title", "story", "intent")):
        raise RejectedExercise("Keep the reference solution out of the title, story and intent.", "invalid_response")
    try:
        fn = None if use_cpython else runner.function(result["solution"])
        # A generated declaration may include its docstring.
        declared = runner.parse(result["signature"].strip() + "\n    pass", runner.MAX_SOURCE).body
        if len(declared) != 1 or not isinstance(declared[0], ast.FunctionDef):
            raise RejectedExercise("Use the same function name and parameters in signature, solution and tests.",
                                   "signature_mismatch")
        if use_cpython:
            fn = cpython.reference_function(result["solution"], declared[0].name)
        sig = runner.signature(fn)
        if (declared[0].name != fn.name
                or [a.arg for a in declared[0].args.args] != [a.arg for a in fn.args.args]
                or use_cpython and runner.signature(declared[0]) != sig):
            raise RejectedExercise("Use the same function name and parameters in signature, solution and tests.",
                                   "signature_mismatch")
        blank_line = result.get("blank_line")
        if type(blank_line) is not int or not any(
            isinstance(n, ast.stmt) and not isinstance(n, ast.FunctionDef)
            and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
            and n.lineno == blank_line for n in ast.walk(fn)):
            raise RejectedExercise("blank_line must point to the first line of an executable statement inside solution, counting from 1.",
                                   "invalid_blank_line")
        if use_cpython:
            sig = cpython.starter_signature(declared[0])
            tests = result["tests"]
            parsed = [cpython.literal_case(test) for test in tests]
            if (any(name != fn.name for name, _, _ in parsed)
                    or len({tuple(map(repr, args)) for _, args, _ in parsed}) < 3):
                raise RejectedExercise("Provide distinct literal inputs in at least 3 valid tests for the declared function.")
            if verify_cases is None:
                _reference_tests(result["solution"], tests)
            else:
                # Studio also checks JSON persistence and needs the observed
                # values for repairs. It runs the same sandbox batch only once.
                verify_cases(result["solution"], fn, parsed)
        else:
            cases = {}
            for source in result["tests"]:
                try:
                    name, args, _ = runner.test_case(source)
                    if name == fn.name:
                        cases[source] = repr(args)
                except (runner.UnsupportedProgram, SyntaxError):
                    continue
            if len(set(cases.values())) < 3:
                raise RejectedExercise("Provide distinct literal inputs in at least 3 valid tests: assert your_function(...) == literal.")
            proof = runner.run_tests(result["solution"], list(cases))
            failed = {f["test"] for f in proof["failures"]}
            tests_by_input = {args: test for test, args in cases.items() if test not in failed}
            tests = list(tests_by_input.values())
            if len(tests) < 3:
                raise RejectedExercise(f"Only {len(tests)} distinct inputs passed. Recalculate the expected values against the solution.")
    except runner.UnsupportedProgram as error:
        raise RejectedRunnerSyntax(str(error) or "Simplify the solution and inputs to fit the runner's size and execution limits.") from None
    except SyntaxError:
        raise RejectedRunnerSyntax("Fix the Python syntax in signature and solution. Begin with a valid def ending in a colon.") from None
    except (RecursionError, OverflowError):
        raise RejectedExercise("Use small literal inputs and a short, non-recursive function.") from None
    problem = {k: result[k] for k in ("title", "story", "intent", "concept")}
    problem["signature"] = sig
    if _live_enabled():
        for field, limit in (("title", 150), ("concept", 200), ("intent", 300), ("signature", 300)):
            if len(problem[field]) > limit:
                raise RejectedExercise(f"Keep {field} within {limit} characters.", "invalid_response")
        if len(problem["story"].encode("utf-8")) > TEXT_BYTES:
            raise RejectedExercise("Shorten the story to fit the exercise description.", "invalid_response")
    snapshot = {"level": "중급", "form": "function", "concept_list": list(concepts),
                "problem": problem, "starter_code": sig + "\n    pass", "tests": tests,
                "solution": result["solution"], "generation": result}
    if use_cpython:
        snapshot["runner_version"] = cpython.VERSION
    return snapshot


def _problem_request(snapshot):
    return {"level": snapshot["level"], "form": snapshot["form"],
            "problem": {k: snapshot["problem"][k] for k in ("story", "signature", "intent")}}


async def _request_generation(client, step, payload):
    # Allow one replacement for an unknown automatic choice or unusable exercise.
    # A response that changed the learner's explicit choice fails immediately.
    for attempt in range(2):
        request_id = str(uuid4())
        try:
            result, meta = await client.request(step, payload, request_id=request_id)
        except CourseworkError as error:
            await ai_failures.record(request_id, "coursework_generate", str(error), attempt=attempt+1)
            if not attempt and str(error) == f"{step}: unknown_concept":
                continue
            raise
        try:
            _generation(result, step)
            return result, meta
        except CourseworkError as error:
            await ai_failures.record(request_id, "coursework_generate", str(error), attempt=attempt+1)
            if attempt:
                raise


async def generate_topic(interest):
    from ..learning_hints import safe_hints

    result, _ = await _request_generation(configured_client(), "topic", {
        "level": "고급", "interest": interest, "concept": "auto", "concept_list": CONCEPTS,
        "recent_wrong_concepts": [], "recent_practiced_concepts": [],
    })
    features = [v.get("feature") if isinstance(v, dict) else None for v in result["requirements"]]
    constraints = result["constraints"]
    examples = result["examples"]
    if (not 1 <= len(features) <= 12 or len(constraints) > 12 or len(examples) > 5
            or len(result["title"]) > 150 or len(result["description"]) > 3000
            or not all(isinstance(v, str) and v.strip() and len(v) <= 800 for v in features + constraints)
            or not all(isinstance(e, dict) and all(isinstance(e.get(k), str) and len(e[k]) <= 1000
                       for k in ("input", "output")) for e in examples)):
        raise CourseworkError("topic: invalid_response")
    return {"title": result["title"], "description": result["description"], "requirements": features,
            "constraints": constraints, "examples": [{"input": e["input"], "output": e["output"]} for e in examples],
            "hints": safe_hints(result["hints"], count=3)}


async def _generate_exercise(client, payload):
    instructions = RUNNER_INSTRUCTIONS
    if payload["interest"]:
        instructions = f"학습자 관심 주제: {payload['interest']}\n\n{instructions}"
    use_cpython = cpython.enabled()
    request = payload if use_cpython else {**payload, "interest": instructions}
    for attempt in (1, 2):
        request_id = str(uuid4())
        try:
            result, meta = await client.request("generate", request, request_id=request_id)
            snapshot = await asyncio.to_thread(
                _prepare_exercise, result, payload["concept_list"], use_cpython=use_cpython,
            )
            return snapshot, {**meta, "runner_attempts": attempt}
        except cpython.RunnerUnavailable:
            await ai_failures.record(request_id, "coursework_generate", "generate: runner_unavailable", attempt=attempt)
            raise CourseworkError("generate: runner_unavailable") from None
        except CourseworkError as error:
            await ai_failures.record(request_id, "coursework_generate", str(error), attempt=attempt)
            if attempt == 2:
                raise
            if isinstance(error, RejectedExercise):
                feedback = error.feedback
            else:
                feedback = {
                    "generate: unknown_concept": "Set concept to one exact entry in concept_list.",
                    "generate: concept_mismatch": "Use the learner's selected concept exactly as given.",
                    "generate: invalid_json": "Return a complete, valid JSON object following the generate schema.",
                    "generate: invalid_response": "Return all required generate fields with their expected types.",
                }.get(str(error))
                if feedback is None:
                    raise
            if use_cpython:
                request = {**payload, "repair_feedback": feedback[:700]}
            else:
                prompt = f"{instructions}\n\n이전 생성 결과의 검증 실패 사유: {feedback}\n{REPAIR_EXAMPLE}"
                request = {**payload, "interest": prompt}


async def generate_coursework(*, concept, concept_list, interest=None, recent_wrong_concepts=(), recent_practiced_concepts=()):
    payload = {"level": "중급", "interest": interest, "concept": concept, "concept_list": list(concept_list),
               "recent_wrong_concepts": list(recent_wrong_concepts),
               "recent_practiced_concepts": list(recent_practiced_concepts)}
    _validate_selection("generate", payload)
    client = configured_client()
    snapshot, generation_meta = await _generate_exercise(client, payload)
    rubric, rubric_meta = await client.request("rubric", {**_problem_request(snapshot), "answer": snapshot["solution"]})
    _rubric(rubric)
    snapshot["rubric"] = {"criteria": [{"item": c["item"], "points": c["points"]} for c in rubric["criteria"]]}
    snapshot["metadata"] = {"generate": generation_meta, "rubric": rubric_meta}
    return snapshot


async def _request_grade(client, snapshot, code, evidence, *, assignment_id=None):
    rubric = snapshot["rubric"]
    if isinstance(rubric, list):
        rubric = {"criteria": rubric}
    points = _rubric(rubric)
    payload = {**_problem_request(snapshot), "criteria": rubric["criteria"], "concept_list": snapshot["concept_list"],
               "run_result": evidence, "submission": code}
    # The department template forwards problem.intent verbatim; unknown wire fields are ignored.
    intent = (f"{payload['problem']['intent']}\n\n[채점 결과 작성 형식]\n"
              "JSON의 items를 먼저 작성하세요. 실제 criteria의 모든 항목을 각각 한 번씩, 0점 항목까지 포함합니다. "
              "item은 기준표의 이름과 정확히 같고 max는 원래 배점, earned는 0부터 max까지의 정수, reason은 문자열입니다. "
              "마지막 항목까지 쓴 뒤 earned 열만 더해 그 결과를 score에 씁니다. "
              "예를 들어 가상의 earned 값들이 0, 8, 5라면 score는 13입니다. 실제 배점과 득점은 주어진 기준표로 정하세요. "
              "실패한 테스트가 있으면 verdict는 오류이며 부분점수는 earned의 합계입니다. "
              "feedback에는 학습자가 읽을 피드백을 작성하세요.")
    payload["problem"]["intent"] = intent
    retry_metadata = {}
    for attempt in (1, 2):
        request_id = str(uuid4())
        try:
            result, meta = await client.request("grade", payload, request_id=request_id)
            _grade(result, points)
            result["feedback"] = result["feedback"].replace(snapshot["solution"].strip(), "[풀이 코드 생략]")
            if _live_enabled() and len(result["feedback"].encode("utf-8")) > TEXT_BYTES:
                raise RejectedGrade("feedback에 학습자가 읽을 짧은 피드백을 작성하세요.")
            return result, {**meta, **retry_metadata, "grade_attempts": attempt}
        except CourseworkError as error:
            await ai_failures.record(request_id, "coursework_grade", str(error), attempt=attempt,
                                     assignment_id=assignment_id, code_hash=sha256(code.encode()).digest())
            if attempt == 2 or not isinstance(error, RejectedGrade):
                raise
            retry_metadata["repair_feedback"] = error.feedback
            payload["problem"]["intent"] = (
                f"{intent}\n이전 응답 검증 실패: {error.feedback}\n같은 제출과 기준표로 다시 채점하세요. "
                "반환 직전 항목 개수와 이름, 각 max를 기준표와 대조하고 모든 earned의 합과 score가 같은지 검산하세요.")


def _execute_tests(snapshot, code):
    if "runner_version" not in snapshot:
        return runner.run_tests(code, snapshot["tests"])
    if snapshot["runner_version"] == cpython.VERSION:
        return cpython.run_tests(code, snapshot["tests"])
    raise cpython.RunnerUnavailable()


async def grade_coursework(snapshot, code, *, save_evidence=None, assignment_id=None):
    client = configured_client() if save_evidence is None else None
    try:
        evidence = await asyncio.to_thread(_execute_tests, snapshot, code)
    except cpython.RunnerUnavailable:
        raise CourseworkError("grade: runner_unavailable") from None
    except (runner.UnsupportedProgram, RecursionError):
        raise CourseworkError("grade: unsupported_submission") from None
    if save_evidence is not None:
        await asyncio.to_thread(save_evidence, evidence)
        client = configured_client()
    result, meta = await _request_grade(client, snapshot, code, evidence, assignment_id=assignment_id)
    graded = {k: result[k] for k in ("score", "verdict", "feedback", "items", "errors", "improvements")}
    if evidence["passed"] != evidence["total"] and graded["verdict"] == "정답":
        graded["verdict"] = "오류"
    graded["concepts_to_review"] = [x for x in result["concepts_to_review"]
                                    if isinstance(x, dict) and x.get("concept") in snapshot["concept_list"]]
    if isinstance(result.get("requirements"), list):
        graded["requirements"] = result["requirements"]
    graded["fixed_code"] = ""
    if result["fixed_code"].strip():
        try:
            fixed = await asyncio.to_thread(_execute_tests, snapshot, result["fixed_code"])
            if fixed["passed"] == fixed["total"]:
                graded["fixed_code"] = result["fixed_code"]
        except (runner.UnsupportedProgram, RecursionError, cpython.RunnerUnavailable):
            pass
    return {**graded, "run_result": evidence, "metadata": meta}


async def verify_coursework(client, *, concept="auto"):
    """Send synthetic inputs and return only validated metadata and scores."""
    context = {"interest": None, "concept": concept, "concept_list": CONCEPTS,
               "recent_wrong_concepts": [], "recent_practiced_concepts": []}
    _validate_selection("generate", context)
    problem = {"level": "중급", "form": "function", "problem": PROBLEM}
    rule, rubric_meta = await client.request("rubric", {**problem, "answer": REFERENCE_CODE})
    points = _rubric(rule)
    passed = sum(sum(minutes) == expected for minutes, expected in TEST_CASES)
    if passed != len(TEST_CASES):
        raise CourseworkError("grade: invalid_local_fixture")
    marked, grade_meta = await client.request("grade", {
        **problem, "criteria": rule["criteria"], "concept_list": CONCEPTS,
        "run_result": {"type": "tests", "passed": passed, "total": len(TEST_CASES), "failures": []},
        "submission": REFERENCE_CODE,
    })
    report = {"rubric": {**rubric_meta, "criteria_count": len(points)},
              "grade": {**grade_meta, **_grade(marked, points)}}
    for step, level in (("generate", "입문"), ("topic", "고급")):
        generated, meta = await _request_generation(client, step, {"level": level, **context})
        report[step] = {**meta, "concept": generated["concept"]}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--private-http", action="store_true", help="Use HTTP over an approved private route.")
    parser.add_argument("--concept", choices=["auto", *CONCEPTS], default="auto",
                        help="Practice concept for generate and topic (default: auto).")
    args = parser.parse_args()
    try:
        key = os.environ.get("COURSEWORK_AI_API_KEY")
        if not key:
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                key = getpass.getpass("Department API key: ")
        client = CourseworkClient(args.endpoint, key, allow_private_http=args.private_http)
        report = asyncio.run(verify_coursework(client, concept=args.concept))
        print(json.dumps(report, ensure_ascii=False, indent=2).replace(key, "[redacted]"))
    except (ValueError, CourseworkError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (EOFError, getpass.GetPassWarning):
        print("Use an interactive terminal or provide COURSEWORK_AI_API_KEY securely.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
