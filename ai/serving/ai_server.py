# 코드깡 AI 대기 프로그램 (학과 서버, CPU 상주)
#
# AWS 백엔드의 요청을 팀 포트 18080 에서 받아 Qwen3.8-27B 로 처리하고 JSON 으로 돌려준다.
# 요청·응답 형식은 코드깡_AWS_학과서버_요청형식.docx 와 같다. 프롬프트 조립·형식 검사는 service_prompts.py.
#
#   POST /ai       요청 처리 (X-API-Key 헤더 필요)
#   GET  /health   대기 프로그램이 살아 있는지, 모델이 올라와 있는지
#
# GPU 사용 (학과서버 이용가이드 15·16·30쪽):
#   - 평소에는 CPU 만 쓴다. 요청이 오면 그때 GPU 에 llama-server 를 띄우고, IDLE_SEC 동안 요청이 없으면 내린다.
#   - 띄우기 전에 nvidia-smi 로 GPU 를 확인해 다른 팀이 쓰고 있으면 띄우지 않고 gpu_busy 를 돌려준다.
#   - llama-server 는 TCP 포트를 열지 않고 유닉스 소켓(run/llama.sock)으로만 받는다. 외부에 열린 포트는 18080 하나다.
#
# 설정은 환경변수로 바꾼다 (아래 CONF). API 키는 CODEKKANG_API_KEY 또는 키 파일(.ai_key, 권한 600)에서 읽는다.
#
# 이 폴더(~/codekkang-ai)만으로 동작한다. llama.cpp/ 와 models/ 도 이 폴더 안에 있다 (벤치 폴더 ~/bench 와 무관).
#
# 사용: ./start.sh / ./stop.sh   (모델을 띄울 때마다 GPU 0번을 먼저 보고, 못 쓰면 1번을 본다. pid 는 logs/ai_server.pid)
#       ./start.sh --fake          GPU·모델 없이 가짜 AI(fake_ai.py)로 AWS 통신 시험.
#                                  응답 meta 에 "fake": true 가 붙는다
# 받은 요청과 돌려준 응답은 모드와 상관없이 logs/received/ 에 한 건씩 남는다 (최근 3000건)
import hmac, http.client, json, os, re, signal, socket, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import service_prompts as sp

HERE = os.path.dirname(os.path.abspath(__file__))
env = os.environ.get

MODEL_NAME = "qwen3.8-27b-UD-Q4_K_M"
CONF = {
    "port": int(env("CODEKKANG_PORT", "18080")),           # example-user 팀 포트
    "gpu": env("CODEKKANG_GPU", "0,1"),                      # 확인할 GPU 순서. 앞에서부터 비어 있는 GPU 에 띄운다 (가이드 16쪽: example-user -> 0번이 먼저)
    "gpu_policy": env("CODEKKANG_GPU_POLICY", "strict"),     # strict: 다른 프로세스가 하나라도 있으면 안 띄움 (가이드 규칙, 사용자 결정) / memory: 여유 메모리만 봄
    "need_mb": int(env("CODEKKANG_NEED_MB", "20000")),       # 27B, CTX 32768 기준 여유
    "idle_sec": int(env("CODEKKANG_IDLE_SEC", "60")),        # 이만큼 요청이 없으면 GPU 에서 내림 (1분. 가이드 30쪽 "사용 즉시 GPU 해제".
                                                            #  0 이 아닌 건 generate->rubric 처럼 연달아 오는 요청을 한 번 올린 모델로 받으려고)
    "deadline_sec": int(env("CODEKKANG_DEADLINE_SEC", "110")),  # 요청 하나의 처리 제한 (AWS 제한시간 120초보다 짧게)
    "ctx": 32768, "slots": 4,                               # 채점 벤치마크와 같음 (슬롯당 8192 토큰)
}
SERVER_BIN = os.path.join(HERE, "llama.cpp", "build", "bin", "llama-server")
MODEL_PATH = os.path.join(HERE, "models", MODEL_NAME, "Qwen3.8-27B-UD-Q4_K_M.gguf")
RUN_DIR = os.path.join(HERE, "run")                         # 소켓 폴더. 권한 700 이라 다른 계정은 소켓에 접근 못 함
SOCK = os.path.join(RUN_DIR, "llama.sock")
LOG_DIR = os.path.join(HERE, "logs")
KEY_FILE = os.path.join(HERE, ".ai_key")
MAX_BODY = 512 * 1024                                       # 요청 본문 상한 (바이트)
MAX_CODE = 30000                                            # submission·answer 글자 수 상한
EXTRA_BODY = {"chat_template_kwargs": {"enable_thinking": False}}   # Qwen3 계열 thinking 끔 (벤치마크와 같음)
FAKE = "--fake" in sys.argv
if FAKE:
    import fake_ai


def log(*a):
    print(time.strftime("%m-%d %H:%M:%S"), *a, flush=True)


class AIError(Exception):
    """응답의 error 값과 HTTP 상태 코드"""
    STATUS = {"bad_request": 400, "unauthorized": 401, "not_found": 404, "invalid_json": 502,
              "gpu_busy": 503, "model_load_failed": 503, "timeout": 504, "internal": 500}

    def __init__(self, code, detail=""):
        super().__init__(detail)
        self.code, self.detail = code, detail


# ---------------------------------------------------------------- llama-server 관리

class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, path, timeout):
        super().__init__("localhost", timeout=timeout)
        self.sock_path = path

    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self.timeout)
        s.connect(self.sock_path)
        self.sock = s


def llama_request(method, path, body=None, timeout=10):
    conn = UnixHTTPConnection(SOCK, timeout)
    try:
        data = json.dumps(body).encode() if body is not None else None
        conn.request(method, path, body=data, headers={"Content-Type": "application/json"})
        r = conn.getresponse()
        return r.status, r.read()
    finally:
        conn.close()


GPUS = [g.strip() for g in CONF["gpu"].split(",") if g.strip()]


def gpu_state(gpu):
    """(다른 프로세스 [(pid, MB)], 여유 MB). 우리 llama-server 는 뺀다"""
    apps = subprocess.check_output(["nvidia-smi", "-i", gpu, "--query-compute-apps=pid,used_memory",
                                    "--format=csv,noheader,nounits"], timeout=15).decode()
    mine = llama.pid()
    others = []
    for line in apps.strip().splitlines():
        p, mem = [x.strip() for x in line.split(",")]
        if p != str(mine):
            others.append((int(p), int(mem) if mem.isdigit() else 0))
    mem = subprocess.check_output(["nvidia-smi", "-i", gpu, "--query-gpu=memory.used,memory.total",
                                   "--format=csv,noheader,nounits"], timeout=15).decode()
    used, total = [int(x) for x in mem.strip().split(",")]
    return others, total - used


class Llama:
    """llama-server 프로세스 하나. 띄우기·내리기는 lock 안에서만 한다"""

    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()
        self.inflight = 0                   # 모델을 쓰고 있는 요청 수
        self.last_used = time.time()

    def pid(self):
        return self.proc.pid if self.proc and self.proc.poll() is None else None

    def running(self):
        return self.pid() is not None

    def acquire(self, deadline):
        """요청 시작. 모델이 없으면 띄운다. 반환: 이번에 새로 띄웠는지"""
        with self.lock:
            cold = False
            if not self.running():
                self._start(deadline)
                cold = True
            self.inflight += 1
            return cold

    def release(self):
        with self.lock:
            self.inflight -= 1
            self.last_used = time.time()

    def _start(self, deadline):
        if self.proc is not None:           # 죽어 있던 프로세스 정리
            log("llama-server 가 꺼져 있음 (종료 코드 %s), 다시 띄움" % self.proc.poll())
            self.proc = None
        gpu = self._pick_gpu()

        os.makedirs(RUN_DIR, mode=0o700, exist_ok=True)
        os.chmod(RUN_DIR, 0o700)
        if os.path.exists(SOCK):
            os.remove(SOCK)
        cmd = [SERVER_BIN, "-m", MODEL_PATH, "-ngl", "99", "-c", str(CONF["ctx"]), "-np", str(CONF["slots"]),
               "--host", SOCK, "--jinja"]
        logf = open(os.path.join(LOG_DIR, "llama-server.log"), "a")
        t0 = time.time()
        # llama-server 는 ~/bench 에서 빌드해 라이브러리 경로(RPATH)가 그 폴더로 박혀 있다. 이 폴더의 라이브러리를 쓰게 한다
        lib = os.path.dirname(SERVER_BIN)
        env_ = dict(os.environ, CUDA_VISIBLE_DEVICES=gpu,
                    LD_LIBRARY_PATH=lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else ""))
        self.proc = subprocess.Popen(cmd, env=env_,
                                     stdout=logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        logf.close()
        log("llama-server 시작 pid %d (GPU %s)" % (self.proc.pid, gpu))
        while True:
            if self.proc.poll() is not None:
                code, self.proc = self.proc.returncode, None
                raise AIError("model_load_failed", "llama-server 종료 코드 %s (logs/llama-server.log)" % code)
            try:
                if llama_request("GET", "/health", timeout=2)[0] == 200:
                    log("llama-server 준비 %.1f초" % (time.time() - t0))
                    return
            except (OSError, http.client.HTTPException):
                pass
            if time.time() > deadline:
                self._stop("로딩 제한시간 초과")
                raise AIError("timeout", "모델 로딩이 제한시간 안에 끝나지 않음")
            time.sleep(0.3)

    def _pick_gpu(self):
        """GPUS 순서대로 확인해 처음으로 쓸 수 있는 GPU 번호. 모두 안 되면 gpu_busy (2026-12-12 사용자 결정: 0번 먼저, 안 되면 1번)"""
        busy = []
        for gpu in GPUS:
            try:
                others, free = gpu_state(gpu)
            except Exception as e:
                busy.append("GPU %s nvidia-smi 실패 %r" % (gpu, e))
                continue
            if CONF["gpu_policy"] == "strict" and others:
                busy.append("GPU %s 다른 프로세스 사용 중 (%s)" % (gpu, ", ".join("pid %d %dMB" % o for o in others)))
            elif free < CONF["need_mb"]:
                busy.append("GPU %s 여유 %dMB < 필요 %dMB" % (gpu, free, CONF["need_mb"]))
            else:
                if busy:
                    log("다른 GPU 사용: " + " / ".join(busy))
                return gpu
        raise AIError("gpu_busy", " / ".join(busy))

    def _stop(self, why):
        if self.proc is None:
            return
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        log("llama-server 종료 pid %d (%s)" % (self.proc.pid, why))
        self.proc = None

    def stop(self, why):
        with self.lock:
            self._stop(why)

    def idle_loop(self):
        """요청이 없는 채로 idle_sec 이 지나면 GPU 에서 내린다"""
        while True:
            time.sleep(10)
            with self.lock:
                if self.proc is not None and self.inflight == 0 and time.time() - self.last_used > CONF["idle_sec"]:
                    self._stop("%d초 동안 요청 없음" % CONF["idle_sec"])


llama = Llama()


# ---------------------------------------------------------------- 요청 검사

def _is_str(x):
    return isinstance(x, str) and x.strip() != ""


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _str_list(x, empty_ok=True):
    return isinstance(x, list) and (empty_ok or x) and all(isinstance(v, str) for v in x)


def validate(r):
    """요청이 형식에 맞으면 None, 아니면 이유"""
    step = r.get("step")
    if step not in sp.STEPS:
        return "step 은 %s 중 하나" % " | ".join(sp.STEPS)
    if step in ("define", "quiz") and r.get("level") is not None and r["level"] not in ("입문", "중급", "고급"):
        return "level 은 입문 | 중급 | 고급 또는 생략"
    if step == "define":
        if not (isinstance(r.get("term"), str) and 1 <= len(r["term"].strip()) <= 40):
            return "term 은 1~40자 문자열"
        if r.get("context") is not None and not (isinstance(r["context"], str) and len(r["context"]) <= 300):
            return "context 는 300자 이하 문자열 또는 생략"
        kn = r.get("known_names")
        if kn is not None and not (_str_list(kn) and len(kn) <= 300 and all(len(n) <= 60 for n in kn)):
            return "known_names 는 60자 이하 문자열 300개 이하의 목록 또는 생략"
        return None
    if step == "quiz":
        if not (_is_str(r.get("prompt")) and len(r["prompt"]) <= 500):
            return "prompt 는 1~500자 문자열"
        cl = r.get("checklist")
        if not (_str_list(cl, empty_ok=False) and len(cl) <= 10 and all(_is_str(c) and len(c) <= 200 for c in cl)):
            return "checklist 는 1~200자 문자열 1~10개의 목록"
        if r.get("model_answer") is not None and not (isinstance(r["model_answer"], str) and len(r["model_answer"]) <= 2000):
            return "model_answer 는 2000자 이하 문자열 또는 생략"
        if not (isinstance(r.get("explanation"), str) and len(r["explanation"]) <= 4000):
            return "explanation 은 4000자 이하 문자열"
        return None
    if step in ("generate", "topic"):
        levels = ("입문", "중급") if step == "generate" else ("고급",)
        if r.get("level") not in levels:
            return "%s 의 level 은 %s" % (step, " | ".join(levels))
        if r.get("interest") is not None and not isinstance(r["interest"], str):
            return "interest 는 문자열 또는 null"
        if step == "generate" and "repair_feedback" in r:
            feedback = r["repair_feedback"]
            if not isinstance(feedback, str) or not feedback.strip() or len(feedback) > 700:
                return "repair_feedback 은 1~700자의 비어 있지 않은 문자열"
        if not _str_list(r.get("concept_list"), empty_ok=False):
            return "concept_list 는 비어 있지 않은 문자열 목록"
        if r.get("concept") != sp.AUTO and r.get("concept") not in r["concept_list"]:
            return "concept 는 \"auto\" 또는 concept_list 안의 개념 이름"
        for k in ("recent_wrong_concepts", "recent_practiced_concepts"):
            if r.get(k) is not None and not _str_list(r[k]):
                return "%s 는 문자열 목록" % k
        return None

    if r.get("level") not in ("입문", "중급", "고급"):
        return "level 은 입문 | 중급 | 고급"
    form = r.get("form")
    if form not in ("blank", "function", "project"):
        return "form 은 blank | function | project"
    if form == "project":
        p = r.get("project")
        if not isinstance(p, dict) or not all(_is_str(p.get(k)) for k in ("title", "description", "intent")):
            return "project 에 title, description, intent 필요"
        reqs = p.get("requirements")
        if not (isinstance(reqs, list) and reqs and all(isinstance(q, dict) and _is_str(q.get("feature")) for q in reqs)):
            return "project.requirements 는 {id, feature} 목록"
        for k in ("examples", "constraints"):
            if p.get(k) is not None and not isinstance(p[k], list):
                return "project.%s 는 목록" % k
        if not all(isinstance(e, dict) and "input" in e and "output" in e for e in p.get("examples") or []):
            return "project.examples 는 {input, output} 목록"
    else:
        p = r.get("problem")
        if not isinstance(p, dict) or not all(_is_str(p.get(k)) for k in ("story", "signature", "intent")):
            return "problem 에 story, signature, intent 필요"
        if form == "blank" and not (_is_str(r.get("blank_code")) and _is_int(r.get("blank_line"))):
            return "blank 는 blank_code, blank_line 필요"

    if step == "rubric":
        if form != "project" and not _is_str(r.get("answer")):
            return "rubric 의 %s 는 answer 필요" % form
        if len(r.get("answer") or "") > MAX_CODE:
            return "answer 가 %d자를 넘음" % MAX_CODE
        return None

    # grade
    cr = r.get("criteria")
    if not (isinstance(cr, list) and cr and all(isinstance(c, dict) and _is_str(c.get("item")) and _is_int(c.get("points"))
                                                  for c in cr)):
        return "criteria 는 {item, points} 목록 (rubric 결과 그대로)"
    if not _str_list(r.get("concept_list"), empty_ok=False):
        return "concept_list 는 비어 있지 않은 문자열 목록"
    if not isinstance(r.get("submission"), str):
        return "submission 필요"
    if len(r["submission"]) > MAX_CODE:
        return "submission 이 %d자를 넘음" % MAX_CODE
    rr = r.get("run_result")
    if not isinstance(rr, dict):
        return "run_result 필요"
    if rr.get("type") == "tests":
        if not (_is_int(rr.get("passed")) and _is_int(rr.get("total"))):
            return "run_result(tests) 에 passed, total 필요"
        if not all(isinstance(f, dict) and "test" in f and "error" in f for f in rr.get("failures") or []):
            return "run_result.failures 는 {test, error} 목록"
    elif rr.get("type") == "run":
        if rr.get("status") not in ("ok", "error", "timeout"):
            return "run_result(run) 의 status 는 ok | error | timeout"
    else:
        return "run_result.type 은 tests | run"
    return None


# ---------------------------------------------------------------- 모델 호출

def parse_json(text):
    try:
        return json.loads(text.strip())
    except ValueError:
        pass
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    i, j = s.find("{"), s.rfind("}")
    if i >= 0 and j > i:
        try:
            return json.loads(s[i:j + 1])
        except ValueError:
            pass
    return None


def chat(messages, temp, max_tokens, deadline):
    left = deadline - time.time()
    if left <= 1:
        raise AIError("timeout", "제한시간 %d초 초과" % CONF["deadline_sec"])
    body = dict(messages=messages, temperature=temp, max_tokens=max_tokens,
                response_format={"type": "json_object"}, **EXTRA_BODY)
    try:
        status, data = llama_request("POST", "/v1/chat/completions", body, timeout=left)
    except socket.timeout:
        raise AIError("timeout", "모델 응답이 제한시간 %d초 안에 오지 않음" % CONF["deadline_sec"])
    except (OSError, http.client.HTTPException) as e:
        raise AIError("model_load_failed", "llama-server 연결 실패: %r" % e)
    if status != 200:
        msg = data.decode("utf-8", "replace")[:300]
        if "context" in msg or "exceed" in msg:     # 입력이 슬롯 길이(8192 토큰)를 넘음
            raise AIError("bad_request", "입력이 너무 길다: " + msg)
        raise AIError("internal", "llama-server HTTP %d: %s" % (status, msg))
    d = json.loads(data)
    c = d["choices"][0]
    return c["message"].get("content") or "", c.get("finish_reason")


def handle(r, t0):
    """요청 JSON -> (result, meta). 실패는 AIError"""
    why = validate(r)
    if why:
        raise AIError("bad_request", why)
    try:
        messages, temp, max_tokens = sp.build(r)
    except (KeyError, TypeError, ValueError) as e:
        raise AIError("bad_request", "요청 값으로 프롬프트를 만들 수 없음: %r" % e)
    deadline = t0 + CONF["deadline_sec"]

    if FAKE:
        return fake_ai.result(r), {"cold_start": False, "retried": 0, "fake": True}

    cold = llama.acquire(deadline)
    try:
        reasons = []
        for attempt in range(2):            # 형식이 어긋나면 한 번 다시 요청
            content, finish = chat(messages, temp, max_tokens, deadline)
            o = parse_json(content)
            why = "출력이 max_tokens 에서 잘림" if finish == "length" else sp.check(r["step"], o, r)
            if why is None:
                return o, {"cold_start": cold, "retried": attempt}
            reasons.append(why)
            save_invalid(r, content, why)
        raise AIError("invalid_json", "형식 검사 2회 실패: " + " / ".join(reasons))
    finally:
        llama.release()


def log_request(r):
    if "repair_feedback" not in r:
        return r
    logged = r.copy()
    del logged["repair_feedback"]
    logged["repair_feedback_supplied"] = True
    return logged


def save_invalid(r, content, why):
    """형식이 어긋난 모델 출력은 프롬프트 개선용으로 남긴다"""
    try:
        d = os.path.join(LOG_DIR, "invalid")
        os.makedirs(d, exist_ok=True)
        name = "%s_%s_%s.json" % (time.strftime("%m%d-%H%M%S"), r["step"], re.sub(r"[^\w-]", "", str(r.get("request_id")))[:40])
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            json.dump({"why": why, "request": log_request(r), "content": content}, f, ensure_ascii=False, indent=1)
    except OSError as e:
        log("invalid 저장 실패: %r" % e)


KEEP_RECEIVED = 3000     # logs/received/ 에 남기는 최근 요청 수


def save_received(r, out):
    """AWS 가 보낸 요청과 돌려준 응답을 한 파일로 남긴다 (실제·가짜 모드 모두).
    화면에 보인 문제가 AI 가 낸 그대로인지 확인하려고 (2026-12-06). 최근 KEEP_RECEIVED 건만 둔다"""
    try:
        d = os.path.join(LOG_DIR, "received")
        os.makedirs(d, exist_ok=True)
        name = "%s_%s_%s.json" % (time.strftime("%m%d-%H%M%S"), r.get("step"), re.sub(r"[^\w-]", "", str(r.get("request_id")))[:40])
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            json.dump({"request": log_request(r), "response": out}, f, ensure_ascii=False, indent=1)
        files = sorted(os.listdir(d))
        for old in files[:-KEEP_RECEIVED]:
            os.remove(os.path.join(d, old))
    except OSError as e:
        log("received 저장 실패: %r" % e)


# ---------------------------------------------------------------- HTTP

def load_key():
    k = env("CODEKKANG_API_KEY")
    if not k and os.path.exists(KEY_FILE):
        k = open(KEY_FILE, encoding="utf-8").read().strip()
    if not k:
        sys.exit("API 키가 없음: CODEKKANG_API_KEY 환경변수나 %s 에 넣는다" % KEY_FILE)
    return k


API_KEY = None


class Handler(BaseHTTPRequestHandler):
    server_version = "codekkang-ai"
    sys_version = ""

    def log_message(self, fmt, *a):     # 기본 접근 로그 끔 (handle 결과를 한 줄로 따로 남긴다)
        pass

    def send_json(self, status, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != "/health":
            return self.send_json(404, {"ok": False, "error": "not_found"})
        self.send_json(200, {"ok": True, "model": MODEL_NAME, "model_loaded": FAKE or llama.running(), "fake": FAKE})

    def do_POST(self):
        t0 = time.time()
        r, rid, step = {}, None, None
        try:
            if self.path != "/ai":
                raise AIError("not_found", "주소는 POST /ai")
            if not hmac.compare_digest(self.headers.get("X-API-Key", ""), API_KEY):
                raise AIError("unauthorized", "X-API-Key 가 맞지 않음")
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                raise AIError("bad_request", "본문 크기 %d바이트 (1 ~ %d)" % (n, MAX_BODY))
            try:
                r = json.loads(self.rfile.read(n).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                raise AIError("bad_request", "본문이 UTF-8 JSON 이 아님")
            if not isinstance(r, dict):
                raise AIError("bad_request", "본문은 JSON 객체")
            rid, step = r.get("request_id"), r.get("step")
            result, meta = handle(r, t0)
            meta.update(elapsed_sec=round(time.time() - t0, 1), model=MODEL_NAME)
            out, status = {"request_id": rid, "step": step, "ok": True, "result": result, "meta": meta}, 200
            log("ok   %-8s %5.1fs cold=%d retried=%d id=%s" % (step, meta["elapsed_sec"], meta["cold_start"],
                                                               meta["retried"], rid))
        except AIError as e:
            out = {"request_id": rid, "step": step, "ok": False, "error": e.code, "detail": e.detail}
            status = AIError.STATUS[e.code]
            log("FAIL %-8s %5.1fs %s: %s id=%s" % (step, time.time() - t0, e.code, e.detail, rid))
        except Exception as e:              # 예상 못 한 오류도 형식에 맞춰 돌려준다
            out = {"request_id": rid, "step": step, "ok": False, "error": "internal", "detail": repr(e)}
            status = 500
            log("FAIL %-8s internal %r id=%s" % (step, e, rid))
        if r:
            save_received(r, out)
        try:
            self.send_json(status, out)
        except OSError:                     # AWS 가 먼저 끊음
            log("응답 전송 실패 id=%s" % rid)


def main():
    global API_KEY
    API_KEY = load_key()
    os.makedirs(LOG_DIR, exist_ok=True)
    sp.use_bag_file(os.path.join(LOG_DIR, "shape_bag.json"))     # 아직 안 나온 문제 유형 (재시작해도 이어서)
    if not FAKE:
        for p in (SERVER_BIN, MODEL_PATH):
            if not os.path.exists(p):
                sys.exit("파일이 없음: " + p)
        threading.Thread(target=llama.idle_loop, daemon=True).start()

    def bye(sig, frame):
        raise SystemExit(0)
    for name in ("SIGTERM", "SIGHUP", "SIGINT"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), bye)

    httpd = ThreadingHTTPServer(("0.0.0.0", CONF["port"]), Handler)
    httpd.daemon_threads = True
    log("대기 시작 :%d  모델 %s  %s" % (CONF["port"], MODEL_NAME, "FAKE" if FAKE else json.dumps(CONF)))
    try:
        httpd.serve_forever()
    finally:
        llama.stop("대기 프로그램 종료")
        httpd.server_close()
        log("대기 종료")


if __name__ == "__main__":
    main()
