"""Test-only department AI protocols for isolated Compose learner flows."""
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Event, Lock
from time import sleep


EXERCISE = {
    "title": "학습 시간 합계", "story": "기록한 학습 시간을 더하세요.",
    "intent": "합계를 반환하고 빈 목록이면 0을 반환합니다.",
    "signature": "def total(minutes):",
    "solution": "def total(minutes):\n    return sum(minutes)", "blank_line": 2,
    "tests": ["assert total([]) == 0", "assert total([5]) == 5", "assert total([2, 3, 6]) == 11"],
}
CRITERIA = [{"item": "입력별 합계", "points": 100}]
RANKING = {
    "title": "경기 기록 정렬", "story": "세션의 경기 기록을 오름차순으로 정리합니다.",
    "intent": "가장 작은 기록부터 나열한 새 목록을 반환하세요.", "signature": "def rank_records(records):",
    "solution": "def rank_records(records):\n    return sorted(records)", "blank_line": 2,
    "tests": ["assert rank_records([7, 2, 4, 1]) == [1, 2, 4, 7]", "assert rank_records([]) == []",
              "assert rank_records([3, 3]) == [3, 3]"],
}


def coursework_result(data):
    step = data["step"]
    if step == "define":
        if set(data) != {"step", "request_id", "term"}:
            raise ValueError("Only the lookup term should reach the model")
        return {"is_term": True, "name": data["term"], "section": "structures",
                "summary": "양끝에서 값을 넣거나 빼는 자료구조예요.",
                "description": "앞뒤 양쪽에서 값을 다룹니다.", "example": ""}
    if step == "quiz":
        if not data["checklist"] or not data["prompt"] or not data["explanation"]:
            raise ValueError("Expected the explanation and checklist")
        return {"covered": [0], "structure": 15, "accuracy": 10, "delivery": 10,
                "strength": "핵심을 설명했어요.", "improvement": "예시를 들어 보세요."}
    if step == "generate":
        concepts = data["concept_list"]
        choice = data["concept"]
        if not isinstance(concepts, list) or not concepts or (choice != "auto" and choice not in concepts):
            raise ValueError("Expected auto or a supplied vocabulary concept")
        concept = concepts[0] if choice == "auto" else choice
        exercise = RANKING if data["level"] == "입문" and choice != "auto" else EXERCISE
        return {**exercise, "concept": concept, "concepts": [concept],
                "hints": ["입력 목록에서 처리할 값을 먼저 찾아보세요."]}
    if step == "topic" and data["level"] == "고급":
        return {"title": "방문 기록 분석", "concept": "리스트", "description": "방문자 수를 집계해 보세요.",
                "intent": "리스트에서 중복된 이름을 제거한다.", "concepts": ["리스트"],
                "requirements": [{"id": 1, "feature": "서로 다른 방문자 수를 출력하세요."}],
                "examples": [{"input": "a, b, a", "output": "2"}], "constraints": ["내장 함수 사용 가능"],
                "hints": ["같은 사람을 한 번만 세세요.", "집합을 활용해 보세요.", "집합의 크기를 구하세요."]}
    if step == "rubric" and data.get("answer") == EXERCISE["solution"]:
        return {"criteria": CRITERIA}
    if step == "grade" and data["criteria"][0]["item"] in ("제목과 결과의 일치", "제목이 약속한 산출물"):
        return studio_review_result(data)
    if (step != "grade" or data.get("criteria") != CRITERIA
            or {"answer", "solution"}.intersection(data) or not isinstance(data.get("submission"), str)):
        raise ValueError("Unexpected coursework request")
    evidence = data["run_result"]
    passed, total = evidence["passed"], evidence["total"]
    if (evidence["type"] != "tests" or total != len(EXERCISE["tests"]) or type(passed) is not int
            or not 0 <= passed <= total or len(evidence["failures"]) != total - passed):
        raise ValueError("Unexpected test evidence")
    points = 100 * passed // total
    feedback = f"테스트 {total}개 중 {passed}개 통과 (시험용 채점)."
    return {"score": points, "verdict": "정답" if passed == total else "오류", "feedback": feedback,
            "items": [{"item": CRITERIA[0]["item"], "earned": points, "max": 100, "reason": feedback}],
            "errors": [], "improvements": [], "concepts_to_review": [], "fixed_code": ""}


def studio_review_result(data):
    return {"score": 100, "verdict": "정답", "feedback": "일치합니다.",
            "items": [{"item": c["item"], "earned": c["points"], "max": c["points"], "reason": "일치"}
                      for c in data["criteria"]],
            "errors": [], "improvements": [], "concepts_to_review": [], "fixed_code": ""}


class Handler(BaseHTTPRequestHandler):
    attempts = Counter()
    coursework_waiters = {}
    lock = Lock()

    def respond(self, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path == "/health":
            self.respond({"status": "ok"})
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path not in ("/ai", "/v1/chat/completions"):
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/ai":
            if self.headers.get("X-API-Key") != "coursework-ci-fixture":
                self.send_error(401)
                return
            try:
                result = coursework_result(data)
            except (ValueError, TypeError, KeyError, IndexError):
                self.send_error(422)
                return
            if data["step"] == "grade" and "# M_GRADE_REPAIR " in data["submission"]:
                with self.lock:
                    self.attempts[data["submission"]] += 1
                    first = self.attempts[data["submission"]] == 1
                if first:
                    result["score"] += 1  # Deliberately break the item sum on the first response.
            if data["step"] == "grade" and "# M6_EXPIRED" in data["submission"]:
                submission = data["submission"]
                with self.lock:
                    waiting = self.coursework_waiters.pop(submission, None)
                    if waiting is None:
                        first = self.coursework_waiters[submission] = Event()
                if waiting is None:
                    first.wait(8)
                else:
                    waiting.set()
            self.respond({"request_id": data["request_id"], "step": data["step"], "ok": True, "result": result,
                          "meta": {"model": "coursework-ci-stub", "elapsed_sec": 0, "cold_start": False, "retried": 0}})
            return
        if data["model"] != "m5-test-double" or not self.headers.get("X-Request-ID"):
            self.send_error(422)
            return
        payload = json.loads(data["messages"][1]["content"])
        answer = payload.get("answer")
        if not answer:
            output = {"hint": "처음 가진 돈과 사용한 돈의 역할을 나누어 보세요."}
        else:
            with self.lock:
                self.attempts[answer] += 1
                count = self.attempts[answer]
            rubric = payload["rubric"]["criteria"]
            output = {"scores": {c["id"]: c["maxPoints"] for c in rubric},
                      "feedback": "사용한 연산과 두 값의 역할을 설명했습니다. (테스트 응답)"}
            if count == 1:
                if "M5_TIMEOUT" in answer or "M5_RESTART" in answer:
                    sleep(4)
                if "M5_EXPIRED" in answer:
                    sleep(1.3)
                    output["scores"] = {c["id"]: 0 for c in rubric}
                if "M5_RANGE" in answer:
                    output["scores"][rubric[0]["id"]] = rubric[0]["maxPoints"] + 1
        content = "{invalid" if answer and count == 1 and "M5_JSON" in answer else json.dumps(output)
        self.respond({"model": "m5-test-double", "choices": [{"message": {"content": content}, "finish_reason": "stop"}]})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
