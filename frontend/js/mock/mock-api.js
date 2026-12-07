// src/js/mock/mock-api.js - 백엔드 없이 프론트를 개발하기 위한 가짜 API
//
// config.js 에서 USE_MOCK = true 일 때 app.js / admin.js 의 api() 가 fetch 대신 이 함수를 부른다.
// 응답 값은 모두 임시 값(mock-data.js)이다. 실제 API 형식이 확정되면 mock-data.js 를 갱신하거나
// USE_MOCK = false 로 바꿔 실제 서버에 연결한다.
//
// 동작 규칙
//   1) 경로 + 메서드가 같은 예시 응답(MOCK_FIXTURES)이 있으면 그 값을 돌려준다.
//   2) 없으면 같은 경로 패턴(예: /api/lessons/{id})의 예시 응답을 돌려준다.
//   3) 아래 HANDLERS 에 있는 주소는 요청 값에 맞춰 응답을 살짝 바꾼다 (닉네임 변경 등).
//   4) 그래도 없으면 404 를 돌려준다.

(function () {
  const DELAY_MS = 150;                 // 네트워크 지연 흉내
  const AI_DELAY_MS = [1500, 2800];     // AI 작업(생성·채점·분석)은 실제처럼 오래 걸리게 (로딩 모션 확인용)
  const TOKEN = "mock-token";
  const ADMIN_USERNAME = "admin";        // mock 에서 관리자 권한을 주는 아이디 (실서버는 DB users.role 로 판단)

  // 프론트가 호출하는 API 경로 패턴 (docs/API_명세서.md 와 같은 목록)
  const ROUTES = [
    "/api/health", "/api/system/status",
    "/api/auth/register", "/api/auth/login", "/api/auth/logout",
    "/api/user", "/api/user/me", "/api/user/profile", "/api/user/password", "/api/user/avatar",
    "/api/user/buddy", "/api/user/title", "/api/user/equip", "/api/user/attendance", "/api/user/interest", "/api/interests/topics",
    "/api/room", "/api/items/use", "/api/quests", "/api/quests/claim", "/api/shop/buy", "/api/league", "/api/home",
    "/api/run", "/api/quiz/check", "/api/tasks/{task_id}/submit",
    "/api/hints/unlock", "/api/hints/unlocked", "/api/ai/hint", "/api/mentor",
    "/api/wrong-notes", "/api/wrong-notes/{note_id}/memo",
    "/api/vocab", "/api/vocab/lookup", "/api/vocab/custom", "/api/vocab/custom/{word_id}",
    "/api/vocab/{word_id}/review", "/api/vocab/{word_id}/quiz",
    "/api/lessons", "/api/lessons/{lesson_id}",
    "/api/design", "/api/design/{scenario_id}", "/api/design/{scenario_id}/grade",
    "/api/projects", "/api/projects/generate", "/api/projects/{project_id}",
    "/api/projects/{project_id}/explain", "/api/projects/{project_id}/step", "/api/projects/{project_id}/final",
    "/api/placement", "/api/coach/recommend", "/api/speech/topics", "/api/speech/evaluate",
    "/api/daily", "/api/daily/answer",
    "/api/admin/users", "/api/admin/users/{target_id}",
    "/api/admin/users/{target_id}/admin", "/api/admin/users/{target_id}/reset-password"
  ];

  // 관심사가 없을 때 고를 추천/랜덤 주제 (DB seeds/001_interest_topics.sql 과 같은 목록)
  const INTEREST_TOPICS = ["게임", "지하철 길찾기", "음악 플레이리스트", "가계부", "날씨 알림", "도서관 대출 관리", "식당 웨이팅 줄",
    "영화 추천", "운동 기록", "쇼핑몰 장바구니", "메신저 채팅", "학점 계산기", "택배 배송 추적", "일정 관리", "주식 차트"];

  // 고급 프로젝트 요구사항 (실제로는 AI 가 주제에 맞춰 생성) · 프로젝트 id → { topic, requirements }
  const GEN_REQS = {};
  function mockRequirements(topic) {
    const t = topic || "프로그램";
    return [
      `'${t}'에서 다룰 데이터(이름 · 값 · 상태 등)를 정하고, 알맞은 자료구조에 담아 관리해요.`,
      `새 항목을 추가하고, 필요 없는 항목은 삭제할 수 있어야 해요.`,
      `조건(이름 · 범위 등)에 맞는 항목을 찾아 보여주는 검색 기능이 있어야 해요.`,
      `결과를 기준에 따라 정렬하거나 순위를 매겨 출력해요.`,
      `잘못된 입력이 들어와도 프로그램이 멈추지 않고 안내 문구를 보여줘요.`
    ];
  }

  const clone = (v) => (v === undefined ? v : JSON.parse(JSON.stringify(v)));
  const fixtures = () => window.MOCK_FIXTURES || [];

  // 경로를 패턴으로 바꾼다: "/api/lessons/algo_max" → "/api/lessons/{lesson_id}"
  // 고정 경로("/api/vocab/lookup")가 변수 경로("/api/vocab/{word_id}/...")보다 먼저 맞도록 비교한다.
  function toRoute(pathname) {
    if (ROUTES.includes(pathname)) return pathname;
    const parts = pathname.split("/");
    for (const r of ROUTES) {
      const rp = r.split("/");
      if (rp.length !== parts.length) continue;
      if (rp.every((seg, i) => seg.startsWith("{") || seg === parts[i])) return r;
    }
    return null;
  }

  function findFixture(method, path) {
    const pathname = path.split("?")[0];
    const route = toRoute(pathname);
    const all = fixtures().filter(f => f.method === method);
    const ok = (f) => f.status < 400;
    return all.find(f => f.path === path && ok(f))
      || all.find(f => f.path === path)
      || all.find(f => f.path.split("?")[0] === pathname && ok(f))
      || (route && all.find(f => toRoute(f.path.split("?")[0]) === route && ok(f)))
      || (route && all.find(f => toRoute(f.path.split("?")[0]) === route))
      || null;
  }

  // ---- 화면에서 바꾼 값이 유지되도록 하는 최소한의 상태 ----
  // 새로고침 · 관리자 페이지 이동 뒤에도 로그인한 mock 사용자와 단어장이 유지되도록 브라우저에 저장한다
  const STORE_KEY = "mock_state_v1";
  const state = (() => {
    try { return JSON.parse(localStorage.getItem(STORE_KEY)) || { user: null, vocab: null }; } catch (e) { return { user: null, vocab: null }; }
  })();
  function saveState() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch (e) { /* 저장 못 해도 이번 화면에서는 동작 */ }
  }
  function freshUser(username, nickname) {
    const f = fixtures().find(x => x.path === "/api/user/me");
    const u = f ? clone(f.data) : {};
    u.username = username || u.username || "demo";
    u.nickname = nickname || username || u.nickname;
    u.is_admin = u.username === ADMIN_USERNAME;   // mock: 아이디가 admin 일 때만 관리자
    // 관심사 (중간보고서 3.3) — 새 필드라 예시 데이터에 없으면 기본값
    if (!("has_interest" in u)) { u.has_interest = false; u.interest_text = null; }
    return u;
  }
  function user() {
    if (!state.user) state.user = freshUser();
    return state.user;
  }

  const ok = (data) => ({ status: 200, data });
  const fail = (status, detail) => ({ status, data: { detail } });
  const fixtureData = (path) => { const f = fixtures().find(x => x.path === path && x.status < 400); return f ? f.data : null; };

  // ---- 개념 단어장 (틀린 개념이 자동으로 쌓인다) ----
  function vocab() {
    if (!state.vocab) state.vocab = clone(fixtureData("/api/vocab")) || { categories: {}, words: [], mastered_box: 4, today: "" };
    return state.vocab;
  }
  const SOURCE_LABEL = { lesson: "알고리즘·자료구조 퀴즈", vocab: "단어 퀴즈", design: "설계 퀴즈", task: "코드 과제", daily: "하루 3제" };
  // 틀린 문제 → 어떤 개념인지 찾는다 (실서버: 문제에 연결된 개념 / AI가 뽑은 '새로 틀린 개념')
  function conceptFromRef(ref) {
    const [kind, id] = String(ref || "").split(":");
    if (kind === "vocab") {
      const w = vocab().words.find(x => x.id === id);
      return w ? { id: w.id } : null;
    }
    if (kind === "lesson") {
      const l = fixtureData(`/api/lessons/${id}`);
      if (l) return { id: `c_${id}`, term: l.title, meaning: l.summary || "", concept: typeof l.concept === "string" ? l.concept : "" };
    }
    if (kind === "design") {
      const d = fixtureData(`/api/design/${id}`);
      if (d) return { id: `c_${id}`, term: d.title || id, meaning: d.summary || d.goal || "설계 시뮬레이터에서 틀린 설계 개념", concept: "" };
    }
    return null;
  }
  function conceptFromTask(taskId) {
    const lessons = fixtures().filter(x => /^\/api\/lessons\/[^/?]+$/.test(x.path) && x.data && x.data.task);
    const l = lessons.map(x => x.data).find(d => d.task.id === taskId);
    return l ? { id: `c_${l.id}`, term: l.title, meaning: l.summary || "", concept: typeof l.concept === "string" ? l.concept : "" } : null;
  }
  function addWrongConcept(c, sourceKind) {
    if (!c) return null;
    const v = vocab();
    let w = v.words.find(x => x.id === c.id);
    const isNew = !w;
    if (!w) {
      w = { id: c.id, term: c.term, cat: "concept", meaning: c.meaning, concept: c.concept, example: "", output: "", progress: null };
      v.words.unshift(w);
    }
    const now = new Date().toISOString().slice(0, 19);
    const source = SOURCE_LABEL[sourceKind] || "퀴즈";
    w.wrong = { count: ((w.wrong && w.wrong.count) || 0) + 1, last_at: now,
      sources: [...new Set([source, ...((w.wrong && w.wrong.sources) || [])])] };
    w.progress = null;   // 다시 '오늘 복습'에 나오도록 처음 상자로
    return { id: w.id, term: w.term, is_new: isNew, wrong_count: w.wrong.count };
  }
  // 채점 응답에 vocab_added 를 붙인다 (틀렸을 때만)
  function attachWrongConcepts(key, path, body, data) {
    if (!data || typeof data !== "object") return;
    let added = null;
    if (key === "POST /api/quiz/check" && !data.correct) added = addWrongConcept(conceptFromRef(body.ref), String(body.ref).split(":")[0]);
    else if (key === "POST /api/daily/answer" && !data.correct) added = addWrongConcept(conceptFromRef(data.ref), "daily");
    else if (key === "POST /api/tasks/{task_id}/submit" && data.passed === false) added = addWrongConcept(conceptFromTask(decodeURIComponent(path.split("/")[3])), "task");
    if (added) data.vocab_added = [added];
  }

  // 요청 값에 따라 응답을 바꾸는 주소들 (나머지는 예시 응답 그대로)
  const HANDLERS = {
    // 새 회원: 레벨 테스트 · 관심사 · 단어장이 모두 처음 상태
    "POST /api/auth/register": (b) => {
      state.user = freshUser(b.username, b.nickname || b.username);
      state.user.placement_done = false;
      state.user.skill_level = 0;
      state.user.has_interest = false;
      state.user.interest_text = null;
      state.vocab = null;
      return ok({ token: TOKEN, user: user() });
    },
    // 로그인: 아무 아이디/비밀번호나 통과 (같은 아이디면 이전 mock 상태를 이어서 사용)
    "POST /api/auth/login": (b) => {
      if (!b.username || !b.password) return fail(400, "아이디와 비밀번호를 입력해주세요.");
      if (!state.user || state.user.username !== b.username) { state.user = freshUser(b.username); state.vocab = null; }
      return ok({ token: TOKEN, user: user() });
    },
    "POST /api/auth/logout": () => ok({ success: true }),
    "GET /api/user": () => ok(user()),
    "GET /api/user/me": () => ok(user()),
    "POST /api/user/profile": (b) => { user().nickname = b.nickname; return ok(user()); },
    "POST /api/user/password": () => ok({ success: true, message: "비밀번호를 변경했어요." }),
    "POST /api/user/avatar": (b) => { user().avatar_url = b.image_data; return ok(user()); },
    "DELETE /api/user/avatar": () => { user().avatar_url = ""; return ok(user()); },
    "POST /api/user/buddy": (b) => { user().buddy_color = b.color; return ok(user()); },
    "POST /api/user/title": (b) => { user().title = b.title_id || null; return ok(user()); },
    "POST /api/user/equip": (b) => {
      user().equipped_items = { ...(user().equipped_items || {}), [b.category]: b.item_id };
      return ok(user());
    },
    // 관심사: interest_text 가 비면 null + has_interest false (랜덤 주제)
    "GET /api/interests/topics": () => ok({ topics: INTEREST_TOPICS }),
    "POST /api/user/interest": (b) => {
      const t = typeof b.interest_text === "string" ? b.interest_text.trim() : "";
      if (t.length > 200) return fail(400, "관심사는 200자까지 입력할 수 있어요.");
      user().interest_text = t || null;
      user().has_interest = !!t;
      return ok(user());
    },
    "POST /api/placement": (b, f) => { user().placement_done = true; return f ? ok(f.data) : ok({}); },
    // 개념 단어장: 틀린 개념(wrong)이 붙은 단어 포함
    "GET /api/vocab": () => ok(vocab()),
    // 가상 프로젝트 생성: 관심사가 있으면 그중 하나, 없으면 랜덤 주제
    // 초급(1) · 중급(2) = 기존 그대로 / 고급(3) = 주제 + 주제에 맞는 요구사항(requirements)
    "POST /api/projects/generate": (b, f) => {
      const data = f ? clone(f.data) : {};
      const mine = user().has_interest && user().interest_text ? user().interest_text.split(",").map(s => s.trim()).filter(Boolean) : [];
      data.topic = mine.length
        ? { text: mine[Math.floor(Math.random() * mine.length)], source: "interest" }
        : { text: INTEREST_TOPICS[Math.floor(Math.random() * INTEREST_TOPICS.length)], source: "random" };
      if (Number(b.level) === 3) {
        const list = fixtures().find(x => x.method === "GET" && x.path === "/api/projects");
        const adv = list && list.data.projects.find(p => p.level === 3);
        if (adv) { data.project = clone(adv); data.project_id = adv.id; }
        data.requirements = mockRequirements(data.topic.text);
        GEN_REQS[data.project_id] = { topic: data.topic, requirements: data.requirements };
      } else {
        data.requirements = null;
      }
      return ok(data);
    },
    // 프로젝트 상세: 고급 프로젝트는 생성 때 받은 요구사항을 함께 돌려준다 (없으면 null)
    "GET /api/projects/{project_id}": (b, f) => {
      if (!f) return fail(404, "프로젝트를 찾을 수 없어요.");
      const data = clone(f.data);
      const g = GEN_REQS[data.id];
      data.topic = g ? g.topic : null;
      data.requirements = g ? g.requirements : null;
      return ok(data);
    },
    "POST /api/quests/claim": () => ok({
      success: true, message: "보상 상자를 열었어요! 코인 보너스 +30!",
      rewards: { exp: 20, coins: 60, hint: 2 }, new_badges: [], user: user()
    }),
    // 퀴즈: 같은 문제(ref)의 예시면 그 정답으로 채점, 아니면 무조건 정답 처리
    "POST /api/quiz/check": (b, f) => {
      const base = f ? clone(f.data) : { explain: "임시 해설입니다." };
      const known = fixtures().find(x => x.path === "/api/quiz/check" && x.body && x.body.ref === b.ref);
      const answer = known ? known.data.answer : b.choice;
      return ok({ ...base, correct: b.choice === answer, answer, new_badges: [] });
    },
    "POST /api/daily/answer": (b, f) => {
      const base = f ? clone(f.data) : {};
      return ok({ ...base, correct: b.choice === base.answer, new_badges: [] });
    },
    // 코드 실행: 비어 있으면 오류 예시, 아니면 print("...") 안의 문자열을 출력으로 흉내
    "POST /api/run": (b) => {
      const runs = fixtures().filter(x => x.path === "/api/run");
      const code = (b.code || "").trim();
      if (!code || /^\s*(if|for|while|def)\b[^:\n]*$/m.test(code)) return ok(clone((runs[1] || runs[0]).data));
      const printed = [...code.matchAll(/print\(\s*(['"])(.*?)\1\s*\)/g)].map(m => m[2]);
      return ok({ success: true, error_stage: null, output: printed.length ? printed.join("\n") + "\n" : "(mock) 실행 완료\n" });
    }
  };

  async function request(path, { method = "GET", body } = {}) {
    const isAi = window.AiLoading && AiLoading.isAiRequest(path, method);
    const delay = isAi ? AI_DELAY_MS[0] + Math.random() * (AI_DELAY_MS[1] - AI_DELAY_MS[0]) : DELAY_MS;
    await new Promise(r => setTimeout(r, delay));
    const pathname = path.split("?")[0];
    const key = `${method} ${toRoute(pathname) || pathname}`;
    const fixture = findFixture(method, path);
    let res;
    if (HANDLERS[key]) res = HANDLERS[key](body || {}, fixture);
    else if (fixture) res = { status: fixture.status, data: clone(fixture.data) };
    else res = fail(404, `[mock] ${method} ${pathname} 에 대한 임시 응답이 없어요.`);
    if (res.status < 400) attachWrongConcepts(key, pathname, body || {}, res.data);
    if (method !== "GET") saveState();

    // 응답 안의 user 는 현재 mock 사용자로 맞춘다 (닉네임 등 화면에서 바꾼 값 유지)
    if (res.data && typeof res.data === "object" && res.data.user && !key.startsWith("GET /api/admin")) {
      res.data.user = user();
    }
    if (window.APP_CONFIG && APP_CONFIG.MOCK_LOG) console.debug("[mock]", method, path, body || "", "→", res.status, res.data);
    return clone(res);
  }

  // 실제 백엔드에 연결한 API(backend-api.js)가 쓰는 함수: 서버에 없는 사용자 값(닉네임 · 코인 등)을 여기 보관한다
  // syncUser: 이 아이디의 임시 사용자로 맞춘다 (fresh = 새로 가입한 계정이라 처음 상태로)
  function syncUser(username, nickname, fresh = false) {
    if (fresh || !state.user || state.user.username !== username) {
      state.user = freshUser(username, nickname);
      state.vocab = null;
    } else if (nickname) {
      state.user.nickname = nickname;
    }
    saveState();
    return clone(state.user);
  }
  // patchUser: 서버에서 받은 실제 값으로 임시 사용자를 덮어쓴다
  function patchUser(fields) {
    Object.assign(user(), fields);
    saveState();
    return clone(user());
  }

  window.MockApi = { request, routes: ROUTES, syncUser, patchUser };
})();
