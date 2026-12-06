"""Department coursework client, learner workflow, and standalone contract probe."""

import argparse
import ast
import asyncio
from dataclasses import dataclass, field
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

from .department_ai import _object
from . import coursework_runner as runner


UPSTREAM_ERRORS = {"bad_request", "unauthorized", "gpu_busy", "model_load_failed", "invalid_json", "timeout"}
CONCEPTS = ["변수", "연산", "함수", "리스트", "반복문"]
PROBLEM = {
    "story": "학습 기록 목록의 합계를 계산합니다.",
    "signature": "def total_minutes(minutes: list[int]) -> int:",
    "intent": "목록의 정수 값을 더하고 빈 목록에는 0을 반환합니다.",
}
REFERENCE_CODE = "def total_minutes(minutes: list[int]) -> int:\n    return sum(minutes)"
TEST_CASES = [([], 0), ([4], 4), ([2, 3, 5], 10)]


class CourseworkError(Exception):
    """A controlled error suitable for diagnostic output."""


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

    async def request(self, step, payload):
        if step in ("generate", "topic"):
            _validate_selection(step, payload)
        request_id = str(uuid4())
        body = {**payload, "request_id": request_id, "step": step}
        if step == "grade" and not set(payload).isdisjoint({"answer", "solution"}):
            raise CourseworkError("grade: invalid_request")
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
    try:
        return CourseworkClient(endpoint, key,
                                allow_private_http=os.getenv("COURSEWORK_AI_PRIVATE_HTTP", "").lower() == "true",
                                uds=os.getenv("COURSEWORK_AI_UDS") or None)
    except ValueError:
        raise CourseworkError("coursework: unconfigured") from None


def _decode(data, status, step, request_id):
    body = _object(data)
    if body.get("request_id") != request_id or body.get("step") != step:
        raise ValueError("Response does not match the request")
    if body.get("ok") is False:
        error = body.get("error")
        if isinstance(error, str) and error in UPSTREAM_ERRORS:
            raise CourseworkError(f"{step}: {error}")
        raise ValueError("Unknown upstream error")
    result, meta = body.get("result"), body.get("meta")
    if status != 200 or body.get("ok") is not True or not isinstance(result, dict) or not isinstance(meta, dict):
        raise ValueError("Invalid success envelope")
    if "fake" in meta and meta["fake"] is not False:
        raise CourseworkError(f"{step}: fake_provider")
    # The accepted payload is subsequently written to a UTF-8 JSON column.
    # Reject invalid Unicode and non-finite JSON numbers at the wire boundary.
    json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
    elapsed = meta.get("elapsed_sec")
    if (not isinstance(meta.get("model"), str) or not 0 < len(meta["model"]) <= 150
            or type(elapsed) not in (int, float) or not 0 <= elapsed < float("inf")
            or type(meta.get("cold_start")) is not bool
            or type(meta.get("retried")) is not int or meta["retried"] < 0):
        raise ValueError("Invalid metadata")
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
        raise CourseworkError("grade: invalid_response")
    seen = set()
    score = 0
    for row in items:
        label = row.get("item") if isinstance(row, dict) else None
        if (not isinstance(label, str) or label not in points or label in seen or type(row.get("max")) is not int
                or row["max"] != points[label] or type(row.get("earned")) is not int
                or not 0 <= row["earned"] <= row["max"] or not isinstance(row.get("reason"), str)):
            raise CourseworkError("grade: invalid_response")
        seen.add(label)
        score += row["earned"]
    if (type(result.get("score")) is not int or result["score"] != score
            or result.get("verdict") not in ("정답", "오류", "의도와 다름")
            or not all(isinstance(result.get(k), list) for k in ("errors", "improvements", "concepts_to_review"))
            or not all(isinstance(result.get(k), str) for k in ("feedback", "fixed_code"))):
        raise CourseworkError("grade: invalid_response")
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


def _prepare_exercise(result, concepts):
    # The full function, original tests and rubric are private task state. Build
    # the starter from the declaration so an upstream implementation accidentally
    # included in the signature field cannot become initial learner code.
    if (not all(
            isinstance(result.get(k), str) and result[k].strip()
            for k in ("title", "story", "intent", "signature", "solution"))
            or not isinstance(result.get("concepts"), list)
            or not all(isinstance(c, str) for c in result["concepts"])
            or not isinstance(result.get("tests"), list) or not 3 <= len(result["tests"]) <= runner.MAX_TESTS):
        raise CourseworkError("generate: invalid_response")
    if any(result["solution"].strip() in result[k] for k in ("title", "story", "intent")):
        raise CourseworkError("generate: invalid_response")
    try:
        fn = runner.function(result["solution"])
        sig = runner.signature(fn)
        # Signature may be followed by a generated docstring. Its function and
        # parameters must describe the reference that actually passed the tests.
        declared = runner.parse(result["signature"].strip() + "\n    pass", runner.MAX_SOURCE).body
        runner.require(len(declared) == 1 and isinstance(declared[0], ast.FunctionDef))
        runner.require(declared[0].name == fn.name
                       and [a.arg for a in declared[0].args.args] == [a.arg for a in fn.args.args])
        blank_line = result.get("blank_line")
        runner.require(type(blank_line) is int and any(
            isinstance(n, ast.stmt) and not isinstance(n, ast.FunctionDef)
            and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
            and n.lineno == blank_line for n in ast.walk(fn)))
        cases = {}
        for source in result["tests"]:
            try:
                name, args, _ = runner.test_case(source)
                if name == fn.name:
                    cases[source] = repr(args)
            except (runner.UnsupportedProgram, SyntaxError):
                continue
        runner.require(len(cases) >= 3)
        proof = runner.run_tests(result["solution"], list(cases))
        failed = {f["test"] for f in proof["failures"]}
        tests_by_input = {args: test for test, args in cases.items() if test not in failed}
        tests = list(tests_by_input.values())
        runner.require(len(tests) >= 3)
    except (runner.UnsupportedProgram, SyntaxError, RecursionError, OverflowError):
        raise CourseworkError("generate: unusable_tests") from None
    problem = {k: result[k] for k in ("title", "story", "intent", "concept")}
    problem["signature"] = sig
    return {"level": "중급", "form": "function", "concept_list": list(concepts),
            "problem": problem, "starter_code": sig + "\n    pass", "tests": tests,
            "solution": result["solution"], "generation": result}


def _problem_request(snapshot):
    return {"level": snapshot["level"], "form": snapshot["form"],
            "problem": {k: snapshot["problem"][k] for k in ("story", "signature", "intent")}}


async def _request_generation(client, step, payload, *, prepare_exercise=False):
    # Allow one replacement for an unknown automatic choice or unusable exercise.
    # A response that changed the learner's explicit choice fails immediately.
    for attempt in range(2):
        try:
            result, meta = await client.request(step, payload)
        except CourseworkError as error:
            if not attempt and str(error) == f"{step}: unknown_concept":
                continue
            raise
        try:
            if prepare_exercise:
                result = await asyncio.to_thread(_prepare_exercise, result, payload["concept_list"])
            else:
                _generation(result, step)
            return result, meta
        except CourseworkError:
            if attempt:
                raise


async def generate_coursework(*, concept, concept_list, interest=None, recent_wrong_concepts=(), recent_practiced_concepts=()):
    payload = {"level": "중급", "interest": interest, "concept": concept, "concept_list": list(concept_list),
               "recent_wrong_concepts": list(recent_wrong_concepts),
               "recent_practiced_concepts": list(recent_practiced_concepts)}
    _validate_selection("generate", payload)
    client = configured_client()
    snapshot, generation_meta = await _request_generation(client, "generate", payload, prepare_exercise=True)
    rubric, rubric_meta = await client.request("rubric", {**_problem_request(snapshot), "answer": snapshot["solution"]})
    _rubric(rubric)
    snapshot["rubric"] = {"criteria": [{"item": c["item"], "points": c["points"]} for c in rubric["criteria"]]}
    snapshot["metadata"] = {"generate": generation_meta, "rubric": rubric_meta}
    return snapshot


async def grade_coursework(snapshot, code):
    client = configured_client()
    try:
        evidence = await asyncio.to_thread(runner.run_tests, code, snapshot["tests"])
    except (runner.UnsupportedProgram, RecursionError):
        raise CourseworkError("grade: unsupported_submission") from None
    rubric = snapshot["rubric"]
    result, meta = await client.request("grade", {
        **_problem_request(snapshot), "criteria": rubric["criteria"], "concept_list": snapshot["concept_list"],
        "run_result": evidence, "submission": code,
    })
    _grade(result, _rubric(rubric))
    graded = {k: result[k] for k in ("score", "verdict", "feedback", "items", "errors", "improvements")}
    if evidence["passed"] != evidence["total"] and graded["verdict"] == "정답":
        graded["verdict"] = "오류"
    graded["concepts_to_review"] = [x for x in result["concepts_to_review"]
                                    if isinstance(x, dict) and x.get("concept") in snapshot["concept_list"]]
    if snapshot["solution"].strip() in graded["feedback"]:
        graded["feedback"] = graded["feedback"].replace(snapshot["solution"].strip(), "[풀이 코드 생략]")
    graded["fixed_code"] = ""
    if result["fixed_code"].strip():
        try:
            fixed = await asyncio.to_thread(runner.run_tests, result["fixed_code"], snapshot["tests"])
            if fixed["passed"] == fixed["total"]:
                graded["fixed_code"] = result["fixed_code"]
        except (runner.UnsupportedProgram, RecursionError):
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
