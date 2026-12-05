"""OpenAI-compatible test double for an isolated network and synthetic answers."""
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Lock
from time import sleep


class Handler(BaseHTTPRequestHandler):
    attempts = Counter()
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
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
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
