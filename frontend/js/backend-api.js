// src/js/backend-api.js - 실제 백엔드(FastAPI)에 연결한 API
//
// 프론트는 docs/API_명세서.md 형식으로 요청한다. 이 파일은 그 요청 중 백엔드에 이미 있는 기능만
// 실제 백엔드 API 로 바꿔 보내고, 응답을 다시 명세서 형식으로 바꿔 돌려준다.
// 여기 없는 API 는 api-client.js 가 임시 값(mock)으로 처리한다. 빠진 API 목록은 D:\REQUIRE_API.md.
//
//   명세서 API                  →  실제 백엔드 API
//   POST /api/auth/register     →  POST /api/auth/register  (+ GET /api/auth/me, GET /api/projects/interest)
//   POST /api/auth/login        →  POST /api/auth/login     (+ 같은 두 API 로 User 객체 구성)
//   POST /api/auth/logout       →  POST /api/auth/logout
//   GET  /api/user/me, /api/user →  GET /api/auth/me + GET /api/projects/interest
//   GET  /api/placement         →  GET /api/placement
//   POST /api/placement         →  POST /api/placement/attempts
//   POST /api/user/interest     →  PUT /api/projects/interest
//
// 백엔드 인증 방식: 로그인하면 서버가 httpOnly 쿠키(codekkang_session)로 세션을 준다. 토큰을 응답하지 않으므로
// 프론트에는 로그인 여부 표시용 값(SESSION_TOKEN)만 저장한다. 같은 주소(127.0.0.1:8000)에서 열어야 쿠키가 붙는다.
// 값을 바꾸는 요청(POST/PUT)에는 백엔드가 요구하는 X-Codekkang-Request: 1 과 JSON Content-Type 을 붙인다.
//
// User 객체 중 백엔드에 없는 값(닉네임 · 코인 · 경험치 · 스트릭 · 아이템 등)은 mock 사용자에 저장된 임시 값을 쓴다.

(function () {
  const SESSION_TOKEN = "cookie-session";
  // 백엔드 수준(beginner/basic/intermediate) → 프론트 난이도 1~3 (하/중/상)
  const LEVELS = {
    beginner: { num: 1, label: "하", key: "low" },
    basic: { num: 2, label: "중", key: "mid" },
    intermediate: { num: 3, label: "상", key: "high" }
  };
  // 수준별 추천 학습법. 백엔드에 추천 API가 없어 화면에서 정한다 (REQUIRE_API.md · 코치 추천)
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
    if (res.status === 503) return fail(503, "서버 DB에 연결하지 못했어요. 잠시 후 다시 시도해주세요.");
    if (res.status === 422) return fail(400, "입력값을 다시 확인해주세요.");
    const detail = res.data && typeof res.data.detail === "string" ? res.data.detail : "";
    return fail(res.status, detail || `요청에 실패했어요. (${res.status})`);
  }

  // 백엔드 계정 + 관심사 → 명세서의 User 객체 (나머지 필드는 mock 사용자의 임시 값)
  async function loadUser() {
    const me = await call("GET", "/api/auth/me");
    if (me.status !== 200) return { error: backendError(me) };
    const interest = await call("GET", "/api/projects/interest");
    if (interest.status !== 200) return { error: backendError(interest) };
    const account = me.data;
    const text = interest.data.interest || null;
    const local = MockApi.syncUser(account.username);
    const placed = !!account.projectSlug;
    return {
      user: MockApi.patchUser({
        username: account.username,
        // 백엔드에 관리자 권한이 아직 없어서, 화면 확인용으로 아이디가 admin 이면 관리자 화면을 보여준다
        // (관리자 API 는 임시 데이터로 동작. 실제 권한은 백엔드와 협의: D:\API_명세서.md)
        is_admin: account.username === "admin",
        // 레벨 테스트를 보면 프로젝트가 배정된다. 테스트를 건너뛰고 수준을 직접 고른 경우(level_chosen)는 임시 값으로 기억한다
        placement_done: placed || !!local.level_chosen,
        skill_level: placed || local.level_chosen ? (local.skill_level || 1) : 0,
        has_interest: !!text,
        interest_text: text,
        project_slug: account.projectSlug
      })
    };
  }

  async function withUser(build) {
    const r = await loadUser();
    return r.error || ok(build(r.user));
  }

  const HANDLERS = {
    "POST /api/auth/register": async (b) => {
      const res = await call("POST", "/api/auth/register", { username: b.username, password: b.password });
      if (res.status !== 201) {
        return backendError(res, {
          409: "이미 사용 중인 아이디예요.",
          422: "아이디는 영문 · 숫자 · _ · - 로 3~32자, 비밀번호는 8자 이상으로 입력해주세요."
        });
      }
      MockApi.syncUser(res.data.username, b.nickname || res.data.username, true);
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
      await call("POST", "/api/auth/logout");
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
          level: null,                       // 백엔드 문항에는 난이도 표시가 없다
          question: q.prompt,
          code: "",
          options: q.choices,
          attribution: q.attribution || null
        })),
        experience: EXPERIENCE,
        done: !!me.data.projectSlug,
        allow_skip: true                     // '모르겠어요'(-1)는 아래 제출에서 처리
      });
    },

    "POST /api/placement": async (b) => {
      const form = placementForm;
      if (!form) return fail(400, "레벨 테스트를 다시 열어주세요.");
      const answers = {};
      for (const [i, q] of form.questions.entries()) {
        const pick = Array.isArray(b.answers) ? b.answers[i] : undefined;
        if (!Number.isInteger(pick) || pick < -1) return fail(400, "모든 문항에 답을 골라주세요.");
        // '모르겠어요'(-1): 백엔드는 0 이상의 보기 번호만 받아서, 협의 전까지 첫 번째 보기로 보낸다.
        // (첫 보기가 정답이면 맞힌 것으로 채점될 수 있다 → API 명세서 4장 '레벨 테스트 모르겠어요')
        answers[q.id] = pick === -1 ? 0 : pick;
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
      const user = MockApi.patchUser({ placement_done: true, skill_level: L.num, project_slug: result.projectSlug });
      // 추천 학습법(recommend)은 백엔드에 없어 임시 값을 쓰고, 수준만 실제 결과로 맞춘다
      const dummy = (await MockApi.request("/api/placement", { method: "POST", body: b })).data || {};
      const recommend = { ...(dummy.recommend || {}), method: METHODS[L.num], level: L.label, level_num: L.num, level_key: L.key };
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
      const saved = res.data.interest || null;
      return ok(MockApi.patchUser({ has_interest: !!saved, interest_text: saved }));
    }
  };


  /* ------------------------------------------------------------------
     개념 단어장 · 오답 노트 · 가상 프로젝트 (2단계 연결)

     명세서 API                         →  실제 백엔드 API
     GET  /api/vocab                     →  GET /api/concept-dictionary + GET /api/vocabulary + GET /api/review
     POST /api/vocab/{id}/review         →  PUT /api/vocabulary/{id} (담기) + PATCH /api/vocabulary/{id} (REVIEW/MEMORIZED)
     GET  /api/vocab/{id}/quiz           →  (백엔드 없음) 사전 단어로 프론트에서 문제 생성
     POST /api/quiz/check (vocab:id)     →  (백엔드 없음) 위 문제를 프론트에서 채점
     GET  /api/wrong-notes               →  GET /api/review (최근 오답 20건)
     POST /api/wrong-notes/{id}/memo     →  (백엔드 없음) 이 브라우저에만 저장
     GET  /api/projects                  →  GET /api/auth/me + GET /api/projects/{slug} + GET /api/my-projects/previous
                                            (체험용 Top-down 프로젝트 목록은 임시 값 그대로 함께 보냄)
     GET  /api/projects/bk:{slug}:{v}    →  GET /api/projects/{slug}?version=&stepId=
     프론트 전용 경로 (명세서에 없음, 실제 백엔드 프로젝트 화면용)
     POST /api/projects/bk:{slug}:{v}/quiz →  POST /api/quiz-attempts
     PUT  /api/vocab/{id}                →  PUT /api/vocabulary/{id}  (단계의 개념을 단어장에 담기)
     POST /api/projects/bk:…/hint        →  POST /api/hints
     GET/POST /api/projects/bk:…/explain →  GET/POST /api/explanation-attempts (+ /{id}, /{id}/retry)
     GET  /api/health                    →  GET /api/health + GET /api/ready  (명세서 형식 { ok, db, ai })
     /api/recommendations · /api/studio · /api/coursework  →  같은 경로 그대로 (오류 문구만 한국어로)
                                            화면은 backend-features.js
     ------------------------------------------------------------------ */
  const SECTION_LABEL = {
    python: "파이썬 기초", structures: "자료구조", algorithms: "알고리즘",
    techniques: "문제 풀이 기법", other: "기타", mine: "내 단어"
  };
  const MASTERED_BOX = 3;
  const FAR_FUTURE = "9999-12-31";
  const COURSE_PREFIX = "bk:";
  const realWords = new Map();      // 단어 id → 단어 (마지막 GET /api/vocab 기준)
  const vocabQuiz = new Map();      // "vocab:id" → 정답 번호 · 해설
  let savedStatus = new Map();      // 단어 id → REVIEW / MEMORIZED (내 단어장에 담긴 것)

  const today = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  };
  // UTC 일시 → 명세서 형식(서버 로컬 시각, YYYY-MM-DDTHH:MM:SS)
  const localTime = (iso) => {
    if (!iso) return "";
    const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + "Z");
    if (isNaN(d)) return "";
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
  };
  const progressOf = (status) => status === "MEMORIZED" ? { box: MASTERED_BOX, next_review: FAR_FUTURE }
    : status === "REVIEW" ? { box: 1, next_review: today() } : null;
  const mockData = async (path, opts) => (await MockApi.request(path, opts || {})).data;

  async function getAll(paths) {
    const results = await Promise.all(paths.map(path => call("GET", path)));
    const bad = results.find(r => r.status !== 200);
    return bad ? { error: backendError(bad) } : { data: results.map(r => r.data) };
  }

  async function loadVocab() {
    const r = await getAll(["/api/concept-dictionary", "/api/vocabulary", "/api/review"]);
    if (r.error) return r.error;
    const [dictionary, mine, review] = r.data;
    savedStatus = new Map(mine.items.map(card => [card.id, card.status]));
    const words = new Map();
    const add = (id, term, cat, meaning, concept) => {
      if (!words.has(id)) words.set(id, { id, term, cat, meaning, concept: concept || "", example: "", output: "", progress: progressOf(savedStatus.get(id)) });
      return words.get(id);
    };
    for (const e of dictionary.items) add(e.id, e.name, e.section, e.summary || e.description, e.summary ? e.description : "");
    for (const c of mine.items) add(c.id, c.term, c.section, c.definition, "");
    // 가상 프로젝트에서 틀린 개념 → 틀린 개념 (백엔드 오답 복습 기준)
    for (const g of review.groups) {
      const w = add(g.concept.id, g.concept.term, "other", g.concept.definition, "");
      const last = g.items.map(it => localTime(it.attemptedAt)).sort().pop() || "";
      w.wrong = { count: g.wrongCount, last_at: last, sources: ["가상 프로젝트"] };
    }
    realWords.clear();
    words.forEach((w, id) => realWords.set(id, w));
    // 백엔드에 없는 기능의 단어(내가 추가한 단어 · 체험용 학습에서 틀린 개념)는 임시 값에서 가져온다
    const dummy = await mockData("/api/vocab");
    const extra = ((dummy && dummy.words) || []).filter(w => (w.custom || w.wrong) && !words.has(w.id));
    const used = new Set([...words.values()].map(w => w.cat));
    if (extra.some(w => w.custom)) used.add("mine");
    const categories = {};
    for (const [k, label] of Object.entries(SECTION_LABEL)) if (used.has(k)) categories[k] = label;
    for (const w of extra) if (!categories[w.cat] && dummy.categories && dummy.categories[w.cat]) categories[w.cat] = dummy.categories[w.cat];
    return ok({ categories, words: [...extra.filter(w => w.custom), ...words.values(), ...extra.filter(w => !w.custom)],
      mastered_box: MASTERED_BOX, today: today() });
  }

  async function saveWord(id) {
    const res = await call("PUT", `/api/vocabulary/${encodeURIComponent(id)}`, {});
    if (res.status !== 200) return { error: backendError(res, { 404: "단어장에 담을 수 없는 단어예요." }) };
    if (!savedStatus.has(id)) savedStatus.set(id, "REVIEW");
    return { data: res.data };
  }

  async function reviewWord(id, b) {
    const before = savedStatus.get(id);
    if (!before) { const s = await saveWord(id); if (s.error) return s.error; }
    const status = b.known ? "MEMORIZED" : "REVIEW";
    const res = await call("PATCH", `/api/vocabulary/${encodeURIComponent(id)}`, { status });
    if (res.status !== 200) return backendError(res, { 404: "단어장에서 단어를 찾지 못했어요." });
    savedStatus.set(id, status);
    const progress = progressOf(status);
    const w = realWords.get(id);
    if (w) w.progress = progress;
    return ok({ success: true, message: "", rewards: {}, new_badges: [], user: MockApi.patchUser({}),
      word_id: id, box: progress.box, next_review: progress.next_review, first_mastered: b.known && before !== "MEMORIZED" });
  }

  // 단어 퀴즈: 백엔드에 없어서 사전 단어로 4지선다를 만든다 (같은 분류의 다른 단어가 오답 보기)
  function wordQuiz(id) {
    const w = realWords.get(id);
    if (!w) return fail(404, "단어를 찾지 못했어요.");
    const others = [...realWords.values()].filter(x => x.id !== id && x.term !== w.term);
    const pool = others.filter(x => x.cat === w.cat).length >= 3 ? others.filter(x => x.cat === w.cat) : others;
    const wrong = [];
    while (wrong.length < 3 && wrong.length < pool.length) {
      const pick = pool[Math.floor(Math.random() * pool.length)].term;
      if (!wrong.includes(pick)) wrong.push(pick);
    }
    const options = [...wrong];
    const answer = Math.floor(Math.random() * (options.length + 1));
    options.splice(answer, 0, w.term);
    const ref = `vocab:${id}`;
    vocabQuiz.set(ref, { answer, explain: [w.meaning, w.concept].filter(Boolean).join("\n\n") });
    return ok({ ref, question: `다음 뜻에 맞는 것은? — "${w.meaning}"`, options, title: `단어장 · ${w.term}`, code: "" });
  }

  function checkWordQuiz(b) {
    const q = vocabQuiz.get(b.ref);
    return ok({ correct: b.choice === q.answer, answer: q.answer, explain: q.explain,
      first_clear: false, rewards: {}, new_badges: [], user: MockApi.patchUser({}) });
  }

  // 반반 선택권: 소모품 개수는 임시 값에서 줄이고, 지울 보기는 실제 정답을 피해서 고른다
  async function useFifty(b) {
    const q = vocabQuiz.get(b.ref);
    const res = await MockApi.request("/api/items/use", { method: "POST", body: b });
    if (res.status >= 400) return res;
    const wrong = [0, 1, 2, 3].filter(i => i !== q.answer).sort(() => Math.random() - 0.5).slice(0, 2);
    return ok({ ...res.data, removed_options: wrong });
  }

  /* ---- 오답 노트 ---- */
  const MEMO_KEY = "backend_note_memos_v1";
  const memos = () => { try { return JSON.parse(localStorage.getItem(MEMO_KEY)) || {}; } catch (e) { return {}; } };
  const noteId = (it) => {
    const text = `${it.projectSlug}|${it.version}|${it.questionId}|${it.attemptedAt || ""}|${it.submittedAnswer}`;
    let h = 0;
    for (let i = 0; i < text.length; i++) h = (h * 31 + text.charCodeAt(i)) | 0;
    return `bk-${(h >>> 0).toString(36)}`;
  };
  const memoScope = () => (MockApi.patchUser({}).username || "");

  async function wrongNotes() {
    const res = await call("GET", "/api/review");
    if (res.status !== 200) return backendError(res);
    const saved = memos()[memoScope()] || {};
    const notes = [];
    for (const g of res.data.groups) {
      for (const it of g.items) {
        const id = noteId(it);
        const when = localTime(it.attemptedAt);
        notes.push({
          id, problem_id: `project:${it.projectSlug}:${it.version}:${it.questionId}`,
          problem_title: `${it.projectTitle} · ${it.stepTitle}`,
          concept_tag: g.concept.term,
          failed_code: `Q. ${it.prompt}\n\n내 답: ${it.submittedAnswer}`,
          error_line: null, error_concept: "프로젝트 퀴즈",
          memo: saved[id] || "", is_resolved: it.recovered ? 1 : 0, attempt_count: 1,
          created_at: when, updated_at: when, explain: null,
          detail: { kind: "project", question: it.prompt, picked: it.submittedAnswer, hint: it.hint,
            concept: g.concept.term, definition: g.concept.definition, recovered: it.recovered, attribution: it.attribution || null },
          kind: "quiz",
          open: { kind: "project", id: `${COURSE_PREFIX}${it.projectSlug}:${it.version}`, step: it.stepId }
        });
      }
    }
    // 하루 3제처럼 아직 백엔드가 없는 곳의 오답 (이 브라우저에 임시 저장)
    notes.push(...MockApi.localWrongNotes());
    notes.sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || ""));
    return ok(notes);
  }

  function saveMemo(id, b) {
    const memo = typeof b.memo === "string" ? b.memo : "";
    if (memo.length > 2000) return fail(400, "메모는 2000자까지 쓸 수 있어요.");
    const all = memos();
    const mine = all[memoScope()] = all[memoScope()] || {};
    if (memo) mine[id] = memo; else delete mine[id];
    try { localStorage.setItem(MEMO_KEY, JSON.stringify(all)); } catch (e) { return fail(400, "브라우저에 메모를 저장하지 못했어요."); }
    return ok({ success: true });
  }

  /* ---- 가상 프로젝트 ---- */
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
    const dummy = await mockData("/api/projects");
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
    const user = MockApi.patchUser({});
    return ok({ ...dummy, my_level: user.skill_level || 0, courses, placement_done: !!me.data.projectSlug });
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
    const res = await call("POST", "/api/quiz-attempts", body);
    if (res.status !== 200) {
      return backendError(res, {
        409: "앞 단계를 먼저 끝내야 이 문제를 풀 수 있어요.",
        422: "답을 다시 확인해주세요. (빈칸은 한 칸, 순서는 모든 항목, 함수는 def 로 시작하는 코드)"
      });
    }
    // 출석 · 연속 일수는 백엔드에 아직 없어서 임시 값으로 센다 (하루 첫 문제 풀이 = 출석)
    const attendance = MockApi.markStudy ? MockApi.markStudy() : null;
    // 난이도 조정 제안용 정답 기록 (백엔드 협의 전 임시)
    if (MockApi.recordAnswer && typeof res.data.correct === "boolean") MockApi.recordAnswer(res.data.correct);
    const streakUpdate = MockApi.checkQuestStreak ? MockApi.checkQuestStreak() : null;
    return ok({ ...res.data, user: MockApi.patchUser({}), ...(attendance ? { attendance } : {}), ...(streakUpdate ? { streak_update: streakUpdate } : {}) });
  }

  // 배정 프로젝트 단계의 AI 힌트 (AI 서버가 없으면 백엔드가 기본 힌트를 준다)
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
      422: "관심사를 먼저 정해주세요. 가상 프로젝트 > 새 의뢰 탭의 [관심사 변경]에서 고를 수 있어요.",
      503: "AI 프로젝트 서버가 꺼져 있어서 지금은 사용할 수 없어요."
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
    if (res.status === 200) return ok(res.data);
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

  const keyOf = (method, path) => `${method} ${path.split("?")[0]}`;

  // 경로에 id 가 들어가는 API. guard 가 false 면 이 파일이 처리하지 않는다(임시 값으로 넘어감)
  const PATTERNS = [
    ["GET", /^\/api\/vocab$/, () => loadVocab()],
    ["POST", /^\/api\/vocab\/([^/]+)\/review$/, (m, b) => reviewWord(decodeURIComponent(m[1]), b), (m) => realWords.has(decodeURIComponent(m[1]))],
    ["GET", /^\/api\/vocab\/([^/]+)\/quiz$/, (m) => wordQuiz(decodeURIComponent(m[1])), (m) => realWords.has(decodeURIComponent(m[1]))],
    ["PUT", /^\/api\/vocab\/([^/]+)$/, async (m) => { const r = await saveWord(decodeURIComponent(m[1])); return r.error || ok(r.data); }],
    ["POST", /^\/api\/quiz\/check$/, (m, b) => checkWordQuiz(b), (m, b) => vocabQuiz.has(b && b.ref)],
    ["POST", /^\/api\/items\/use$/, (m, b) => useFifty(b), (m, b) => b && b.item === "fifty" && vocabQuiz.has(b.ref)],
    ["GET", /^\/api\/wrong-notes$/, () => wrongNotes()],
    ["POST", /^\/api\/wrong-notes\/(bk-[a-z0-9]+)\/memo$/, (m, b) => saveMemo(m[1], b)],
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
    return null;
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
