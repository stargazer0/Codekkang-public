// 같은 출처의 쿠키 세션으로 요청한다. 체험 모드는 api-client.js에서 별도로 선택한다.
(function () {
  const SESSION_TOKEN = "cookie-session";
  // 백엔드 수준(beginner/basic/intermediate) → 프론트 난이도 1~3 (하/중/상)
  const LEVELS = {
    beginner: { num: 1, label: "하", key: "low" },
    basic: { num: 2, label: "중", key: "mid" },
    intermediate: { num: 3, label: "상", key: "high" }
  };
  // 테스트 직후의 수준별 학습법
  const METHODS = {
    1: {
      title: "개념 → 따라 하기 (Bottom-up)",
      desc: "지금은 기초 개념을 탄탄히 다질 때예요. 작은 개념을 하나씩 익히고, 눈으로 따라간 뒤 직접 써보는 순서가 가장 빨라요.",
      steps: ["개념 단어장 카드로 명령어 뜻부터 외우기", "배정된 프로젝트를 힌트와 함께 한 단계씩 풀기", "틀린 문제는 오답 노트에서 다시 풀기"]
    },
    2: {
      title: "읽고 고쳐 보기 (Middle-out)",
      desc: "기본 문법은 익숙해요. 완성된 코드를 읽고 일부를 바꿔 보면서 왜 그렇게 짰는지 이해할 때예요.",
      steps: ["배정된 프로젝트의 코드를 먼저 읽고 결과 예상하기", "빈칸 · 순서 문제는 힌트 없이 먼저 도전하기", "틀린 개념은 단어장 틀린 개념에서 복습하기"]
    },
    3: {
      title: "큰 그림부터 (Top-down)",
      desc: "기초가 튼튼해요. 완성된 프로그램의 구조를 먼저 보고, 막히는 개념만 골라 채우는 방식이 가장 빨라요.",
      steps: ["배정된 프로젝트를 힌트 없이 끝까지 풀기", "함수 만들기 문제로 직접 구현해 보기", "체험용 Top-down 프로젝트로 설계부터 따라가 보기"]
    }
  };
  // 백엔드 레벨 테스트에는 코딩 경험 문항이 없어 화면 표시용으로만 쓴다 (제출하지 않음)
  const EXPERIENCE = ["코딩은 처음이에요", "조금 따라 해봤어요", "혼자 작은 프로그램을 만들 수 있어요"];

  let placementForm = null;   // 마지막으로 받은 레벨 테스트 (제출 때 version · 문항 id 가 필요)

  const ok = (data) => ({ status: 200, data });
  const fail = (status, detail) => ({ status, data: { detail } });

  async function call(method, path, body) {
    const headers = { "X-Codekkang-Request": "1" };
    const mutation = method !== "GET";
    if (mutation) headers["Content-Type"] = "application/json";
    const res = await fetch(path, {
      method,
      headers,
      credentials: "same-origin",
      body: mutation ? JSON.stringify(body === undefined ? {} : body) : undefined
    });
    let data = null;
    try { data = await res.json(); } catch (e) { /* 204 등 본문 없음 */ }
    return { status: res.status, data };
  }

  // 백엔드 오류를 명세서 형식({ detail: "한국어 문장" })으로 바꾼다
  // messages: 상태 코드별 안내 문구. 입력 오류(422) · 로그인 실패(401)는 명세서대로 400 으로 돌려준다
  function backendError(res, messages = {}, as400 = [422]) {
    if (messages[res.status]) return fail(as400.includes(res.status) ? 400 : res.status, messages[res.status]);
    if (res.status === 401) return fail(401, "로그인이 필요해요. 다시 로그인해주세요.");
    if (res.status === 503 && typeof res.data?.detail === "string" && /[가-힣]/.test(res.data.detail)) {
      return fail(503, res.data.detail);
    }
    if (res.status === 503) return fail(503, "지금은 요청을 처리하기 어려워요. 잠시 후 다시 시도해주세요.");
    if (res.status === 422) return fail(400, "입력값을 다시 확인해주세요.");
    const detail = res.data && typeof res.data.detail === "string" ? res.data.detail : "";
    return fail(res.status, detail || `요청에 실패했어요. (${res.status})`);
  }

  async function loadUser() {
    const me = await call("GET", "/api/user/me");
    return me.status === 200 ? { user: me.data } : { error: backendError(me) };
  }

  async function withUser(build) {
    const r = await loadUser();
    return r.error || ok(build(r.user));
  }

  const HANDLERS = {
    "POST /api/auth/register": async (b) => {
      const res = await call("POST", "/api/auth/register", { username: b.username, password: b.password, nickname: b.nickname || undefined });
      if (res.status !== 201) {
        return backendError(res, {
          409: "이미 사용 중인 아이디 또는 닉네임이에요.",
          422: "아이디는 영문 · 숫자 · _ · - 로 3~32자, 비밀번호는 8자 이상으로 입력해주세요."
        });
      }
      return withUser((user) => ({ token: SESSION_TOKEN, user }));
    },

    "POST /api/auth/login": async (b) => {
      if (!b.username || !b.password) return fail(400, "아이디와 비밀번호를 입력해주세요.");
      const res = await call("POST", "/api/auth/login", { username: b.username, password: b.password });
      if (res.status !== 200) {
        return backendError(res, {
          401: "아이디 또는 비밀번호가 맞지 않아요.",
          422: "아이디 또는 비밀번호가 맞지 않아요."
        }, [401, 422]);
      }
      return withUser((user) => ({ token: SESSION_TOKEN, user, password_initialized: false }));
    },

    "POST /api/auth/logout": async () => {
      const res = await call("POST", "/api/auth/logout");
      if (res.status !== 204) return backendError(res);
      placementForm = null;
      return ok({ success: true });
    },

    "GET /api/user/me": () => withUser((user) => user),
    "GET /api/user": () => withUser((user) => user),

    "GET /api/placement": async () => {
      const me = await call("GET", "/api/auth/me");
      if (me.status !== 200) return backendError(me);
      const res = await call("GET", "/api/placement");
      if (res.status !== 200) return backendError(res, { 404: "지금은 볼 수 있는 레벨 테스트가 없어요." });
      placementForm = { ...res.data, submissionKey: null };
      return ok({
        questions: res.data.questions.map((q, idx) => ({
          idx,
          level: q.level || null,
          question: q.prompt,
          code: q.code || "",
          options: q.choices,
          attribution: q.attribution || null
        })),
        experience: EXPERIENCE,
        done: !!me.data.projectSlug,
        allow_skip: true                     // '모르겠어요'(-1)도 그대로 백엔드에 보낸다
      });
    },

    "POST /api/placement": async (b) => {
      const form = placementForm;
      if (!form) return fail(400, "레벨 테스트를 다시 열어주세요.");
      const answers = {};
      for (const [i, q] of form.questions.entries()) {
        const pick = Array.isArray(b.answers) ? b.answers[i] : undefined;
        // -1은 '모르겠어요'를 직접 고른 경우다 (백엔드가 -1을 받아 오답으로 채점한다). 미응답은 제출하지 않는다.
        if (!Number.isInteger(pick) || pick < -1 || pick >= q.choices.length) {
          return fail(400, "모든 문항에 답을 골라주세요.");
        }
        answers[q.id] = pick;
      }
      // 같은 제출을 다시 보내면(네트워크 재시도) 백엔드가 같은 결과를 돌려주도록 키를 유지한다
      form.submissionKey = form.submissionKey || newKey();
      const res = await call("POST", "/api/placement/attempts", {
        version: form.version, answers, submissionKey: form.submissionKey
      });
      if (res.status !== 200) {
        return backendError(res, {
          409: "레벨 테스트는 계정마다 한 번만 볼 수 있어요. 이미 정해진 수준으로 학습을 이어가요."
        });
      }
      const result = res.data;
      const L = LEVELS[result.level] || LEVELS.beginner;
      const { user, error } = await loadUser();
      if (error) return error;
      const recommend = { method: METHODS[L.num], level: L.label, level_num: L.num, level_key: L.key };
      return ok({
        score: result.score,
        max: result.maxScore,
        ratio: result.maxScore ? Math.round(result.score / result.maxScore * 100) / 100 : 0,
        level: L.num,
        level_label: L.label,
        level_key: L.key,
        per_level: { "전체": { correct: result.score, total: result.maxScore } },
        review: [],                          // 백엔드는 문항별 정답을 알려주지 않는다
        recommend,
        project_slug: result.projectSlug,
        user
      });
    },

    "POST /api/user/interest": async (b) => {
      const text = typeof b.interest_text === "string" ? b.interest_text.trim() : "";
      if (text.length > 200) return fail(400, "관심사는 200자까지 입력할 수 있어요.");
      const res = await call("PUT", "/api/projects/interest", { interest: text || null });
      if (res.status !== 200) return backendError(res, { 422: "관심사에 쓸 수 없는 글자가 들어 있어요." });
      return withUser(user => user);
    }
  };

  const COURSE_PREFIX = "bk:";
  const courseId = (slug, version) => `${COURSE_PREFIX}${slug}:${version}`;
  function parseCourse(id) {
    const m = /^bk:([^:]+):(\d+)$/.exec(decodeURIComponent(id));
    return m ? { slug: m[1], version: Number(m[2]) } : null;
  }
  function courseSummary(doc, current) {
    return {
      id: courseId(doc.slug, doc.version), slug: doc.slug, version: doc.version, title: doc.title,
      overview: doc.overview || "", is_sample: !!doc.isSample, current,
      progress: doc.progress, completed: doc.progress.completed >= doc.progress.total,
      attribution: doc.attribution || null
    };
  }

  async function projectList() {
    const me = await call("GET", "/api/auth/me");
    if (me.status !== 200) return backendError(me);
    const trials = await call("GET", "/api/projects");
    if (trials.status !== 200) return backendError(trials);
    const courses = [];
    if (me.data.projectSlug) {
      const cur = await call("GET", `/api/projects/${encodeURIComponent(me.data.projectSlug)}`);
      if (cur.status !== 200) return backendError(cur);
      courses.push(courseSummary(cur.data, true));
      const prev = await call("GET", "/api/my-projects/previous");
      if (prev.status !== 200) return backendError(prev);
      const docs = await Promise.all(prev.data.map(p =>
        call("GET", `/api/projects/${encodeURIComponent(p.slug)}?version=${p.version}`)));
      docs.forEach((d, i) => {
        if (d.status === 200) courses.push(courseSummary(d.data, false));
        else courses.push({ id: courseId(prev.data[i].slug, prev.data[i].version), slug: prev.data[i].slug,
          version: prev.data[i].version, title: prev.data[i].title, current: false, progress: null, completed: false });
      });
    }
    return ok({ ...trials.data, courses, placement_done: !!me.data.projectSlug });
  }

  async function courseDetail(id, query) {
    const c = parseCourse(id);
    if (!c) return fail(404, "프로젝트를 찾을 수 없어요.");
    const step = new URLSearchParams(query || "").get("step");
    const params = new URLSearchParams({ version: String(c.version) });
    if (step) params.set("stepId", step);
    const [res, mine] = await Promise.all([
      call("GET", `/api/projects/${encodeURIComponent(c.slug)}?${params}`),
      call("GET", "/api/vocabulary")
    ]);
    if (res.status !== 200) return backendError(res, { 404: "프로젝트나 단계를 찾을 수 없어요. 앞 단계를 먼저 끝내야 열 수 있어요." });
    const data = { ...res.data, id: courseId(res.data.slug, res.data.version), source: "backend" };
    // 단계 개념이 이미 내 단어장에 있으면 '담기' 버튼 대신 표시만 한다
    const word = data.step && data.step.vocabulary;
    if (word && mine.status === 200) {
      data.step = { ...data.step, vocabulary: { ...word, saved: mine.data.items.some(card => card.id === word.id) } };
    }
    return ok(data);
  }

  async function courseQuiz(id, b) {
    const c = parseCourse(id);
    if (!c) return fail(404, "프로젝트를 찾을 수 없어요.");
    const body = { projectSlug: c.slug, version: c.version, questionId: b.questionId, submissionKey: newKey() };
    if (Number.isInteger(b.answer)) body.choiceIndex = b.answer; else body.answer = b.answer;
    const res = await call("POST", "/api/quiz-attempts?receipt=true", body);
    if (res.status !== 200) {
      return backendError(res, {
        409: "앞 단계를 먼저 끝내야 이 문제를 풀 수 있어요.",
        422: "답을 다시 확인해주세요. (빈칸은 한 칸, 순서는 모든 항목, 함수는 def 로 시작하는 코드)"
      });
    }
    return ok(res.data);
  }

  // 이전 클라이언트용 배정 프로젝트 힌트 조회 (저장된 내용만 반환)
  async function courseHint(id, b) {
    const c = parseCourse(id);
    if (!c) return fail(404, "프로젝트를 찾을 수 없어요.");
    const res = await call("POST", "/api/hints", { projectSlug: c.slug, version: c.version, questionId: b.questionId });
    if (res.status !== 200) return backendError(res, { 404: "아직 열리지 않은 문제예요." });
    return ok(res.data);
  }

  // 배정 프로젝트 단계의 '내 말로 설명하기' (AI 채점). 채점은 비동기라 상태(status)를 그대로 돌려준다
  //   received · grading: 채점 중 / retryable: 채점 실패·AI 미설정 (다시 채점 가능) / completed: 점수 있음
  const EXPLAIN_MESSAGES = {
    404: "아직 열리지 않은 설명 문제예요.",
    409: "같은 제출이 이미 처리됐어요. 새로고침 후 다시 시도해주세요.",
    422: "설명을 1~4000자로 써주세요."
  };
  async function courseExplainLatest(id, query) {
    const c = parseCourse(id);
    if (!c) return fail(404, "프로젝트를 찾을 수 없어요.");
    const questionId = new URLSearchParams(query || "").get("questionId") || "";
    const params = new URLSearchParams({ projectSlug: c.slug, version: String(c.version), questionId });
    const res = await call("GET", `/api/explanation-attempts?${params}`);
    if (res.status !== 200) return backendError(res, EXPLAIN_MESSAGES);
    return ok({ attempt: res.data });
  }
  async function courseExplain(id, b) {
    const c = parseCourse(id);
    if (!c) return fail(404, "프로젝트를 찾을 수 없어요.");
    const res = await call("POST", "/api/explanation-attempts", {
      projectSlug: c.slug, version: c.version, questionId: b.questionId, answer: b.answer, submissionKey: newKey()
    });
    if (res.status !== 200) return backendError(res, EXPLAIN_MESSAGES);
    return ok({ attempt: res.data });
  }
  async function explainAttempt(attemptId, retry) {
    const path = `/api/explanation-attempts/${encodeURIComponent(attemptId)}${retry ? "/retry" : ""}`;
    const res = await call(retry ? "POST" : "GET", path);
    if (res.status !== 200) return backendError(res, EXPLAIN_MESSAGES);
    return ok({ attempt: res.data });
  }

  // 명세서에 없는 백엔드 전용 기능은 경로를 그대로 넘기고, 오류 문구만 한국어로 바꾼다
  //   추천(/api/recommendations) · AI 맞춤 프로젝트(/api/studio) · 개념 연습 과제(/api/coursework)
  const BUSY = "다른 요청을 처리하는 중이에요. 잠시 후 다시 시도해주세요.";
  const PASS_MESSAGES = {
    "/api/recommendations": {
      404: "추천을 찾을 수 없어요. 새로고침 후 다시 시도해주세요.",
      409: "추천이 바뀌었거나 레벨 테스트가 먼저 필요해요. 새로고침 후 다시 시도해주세요.",
      // 실력 확인 채점기는 정해진 문법만 실행한다 (backend/app/integrations/coursework_runner.py)
      422: "채점할 수 없는 코드예요. 함수 하나 안에서 대입 · for · if · return 과 기본 내장 함수만 써주세요. (컴프리헨션 · while · import 는 안 돼요)"
    },
    "/api/studio": {
      404: "프로젝트나 단계를 찾을 수 없어요. 새로고침 후 다시 시도해주세요.",
      // 409: 만드는 중 · 리롤을 다 씀 · 이미 보관하거나 시작한 카드는 리롤 불가
      409: "지금은 할 수 없어요. 리롤을 모두 썼거나, 이미 보관 · 시작한 프로젝트이거나, 프로젝트를 만드는 중이에요.",
      // 422: 관심사가 없으면 후보를 만들 수 없다
      422: "관심사를 먼저 정해주세요. 가상 프로젝트 > 내 학습 > 고급의 [관심사 변경]에서 고를 수 있어요.",
      503: "프로젝트 생성이나 코드 실행이 잠시 지연되고 있어요. 잠시 후 다시 시도해 주세요."
    },
    "/api/coursework": {
      404: "과제를 찾을 수 없어요.",
      409: "이미 만들고 있거나, 끝내지 않은 다른 개념 과제가 있어요.",
      422: "입력값을 다시 확인해주세요.",
      503: "AI 과제 서버가 꺼져 있어서 지금은 사용할 수 없어요."
    }
  };
  async function passThrough(method, pathname, query, body) {
    const res = await call(method, pathname + (query ? `?${query}` : ""), method === "GET" ? undefined : body);
    if (res.status >= 200 && res.status < 300) return ok(res.data);
    const group = Object.keys(PASS_MESSAGES).find(prefix => pathname.startsWith(prefix));
    return backendError(res, PASS_MESSAGES[group] || {});
  }

  // GET /api/health → 명세서 형식 { ok, db, ai } (백엔드 health + ready)
  async function health() {
    const [live, ready] = await Promise.all([call("GET", "/api/health"), call("GET", "/api/ready")]);
    return ok({
      ok: live.status === 200,
      db: ready.status === 200 ? "mariadb" : "unavailable",
      ai: "unknown"        // 백엔드는 AI 서버 상태를 알려주지 않는다 (REQUIRE_API.md)
    });
  }

  function newKey() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    const b = crypto.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 0x0f) | 0x40;
    b[8] = (b[8] & 0x3f) | 0x80;
    const h = [...b].map(x => x.toString(16).padStart(2, "0")).join("");
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  }

  const PATTERNS = [
    ["PUT", /^\/api\/vocab\/([^/]+)$/, (m) => passThrough("PUT", '/api/vocabulary/' + m[1], '', {})],
    ["GET", /^\/api\/projects$/, () => projectList()],
    ["GET", /^\/api\/projects\/(bk(?::|%3A)[^/]+)$/i, (m, b, q) => courseDetail(m[1], q)],
    ["POST", /^\/api\/projects\/(bk(?::|%3A)[^/]+)\/quiz$/i, (m, b) => courseQuiz(m[1], b)],
    ["POST", /^\/api\/projects\/(bk(?::|%3A)[^/]+)\/hint$/i, (m, b) => courseHint(m[1], b)],
    ["GET", /^\/api\/projects\/(bk(?::|%3A)[^/]+)\/explain$/i, (m, b, q) => courseExplainLatest(m[1], q)],
    ["POST", /^\/api\/projects\/(bk(?::|%3A)[^/]+)\/explain$/i, (m, b) => courseExplain(m[1], b)],
    ["GET", /^\/api\/explanation-attempts\/([0-9a-f-]{36})$/, (m) => explainAttempt(m[1], false)],
    ["POST", /^\/api\/explanation-attempts\/([0-9a-f-]{36})\/retry$/, (m) => explainAttempt(m[1], true)],
    ["GET", /^\/api\/health$/, () => health()],
    ["GET", /^\/api\/(?:recommendations|studio|coursework)(?:\/.*)?$/, (m, b, q) => passThrough("GET", m[0], q)],
    ["POST", /^\/api\/(?:recommendations|studio|coursework)(?:\/.*)?$/, (m, b, q) => passThrough("POST", m[0], q, b)]
  ];

  function route(method, path, body) {
    const [pathname, query] = path.split("?");
    if (HANDLERS[`${method} ${pathname}`]) return () => HANDLERS[`${method} ${pathname}`](body || {});
    for (const [m, re, fn, guard] of PATTERNS) {
      if (m !== method) continue;
      const match = re.exec(pathname);
      if (match && (!guard || guard(match, body))) return () => fn(match, body || {}, query);
    }
    if (method === "GET" && /^\/api\/projects\/[^/]+$/.test(pathname)) {
      return () => passThrough(method, pathname.replace("/projects/", "/trial/"), query);
    }
    return pathname.startsWith("/api/") ? () => passThrough(method, pathname, query, body) : null;
  }

  async function request(path, { method = "GET", body } = {}) {
    const run = route(method, path, body);
    try {
      return await run();
    } catch (err) {
      console.error("[backend]", method, path, err);
      return fail(503, "서버에 연결하지 못했어요. 백엔드가 켜져 있는지 확인해주세요.");
    }
  }

  window.BackendApi = {
    handles: (method, path, body) => !!route(method, path, body),
    request,
    routes: [...Object.keys(HANDLERS), ...PATTERNS.map(([m, re]) => `${m} ${re.source}`)]
  };
})();
