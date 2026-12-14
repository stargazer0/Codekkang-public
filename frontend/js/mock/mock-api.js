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
    "/api/user/buddy", "/api/user/title", "/api/user/attendance", "/api/user/interest", "/api/interests/topics",
    "/api/room", "/api/quests", "/api/quests/claim", "/api/league", "/api/home",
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
    "/api/admin/users/{target_id}/admin", "/api/admin/users/{target_id}/reset-password",
    "/api/admin/users/{target_id}/suspend", "/api/admin/users/{target_id}/unsuspend",
    "/api/admin/stats", "/api/admin/audit-logs",
    "/api/admin/studio-projects", "/api/admin/studio-projects/{project_id}", "/api/admin/studio-projects/{project_id}/hide",
    "/api/admin/content/{kind}", "/api/admin/content/{kind}/{item_id}",
    "/api/user/level", "/api/user/level/suggestion", "/api/speech/history"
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
  // 예전 브라우저의 임시 잔액만 정리하고 프로필과 단어장은 유지한다.
  if (state.user && Object.hasOwn(state.user, "coins")) {
    delete state.user.coins;
    saveState();
  }
  function freshUser(username, nickname) {
    const f = fixtures().find(x => x.path === "/api/user/me");
    const u = f ? clone(f.data) : {};
    u.username = username || u.username || "demo";
    u.nickname = nickname || username || u.nickname;
    u.is_admin = u.username === ADMIN_USERNAME;   // mock: 아이디가 admin 일 때만 관리자
    // 예시 사용자(demo)가 아니면 id 를 따로 준다 (관리자 목록에서 '나'를 구분)
    if (f && u.username !== f.data.username) u.id = 1000 + [...u.username].reduce((n, ch) => (n * 31 + ch.charCodeAt(0)) % 9000, 0);
    // 관심사 (중간보고서 3.3) — 새 필드라 예시 데이터에 없으면 기본값
    if (!("has_interest" in u)) { u.has_interest = false; u.interest_text = null; }
    return u;
  }
  function user() {
    if (!state.user) state.user = freshUser();
    try { normalizeStreak(state.user); } catch (e) { /* 초기화 중이면 다음 호출 때 맞춘다 */ }
    // 예전에 저장된 다른 아이디의 사용자가 demo 와 같은 id 를 쓰고 있으면 바로잡는다
    const f = fixtures().find(x => x.path === "/api/user/me");
    if (f && state.user.username !== f.data.username && state.user.id === f.data.id) {
      state.user.id = freshUser(state.user.username).id;
      saveState();
    }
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

  // ---- 관리자 (백엔드 협의 전 임시 데이터) ----
  // 회원 목록 = 예시 회원 + 임시 회원 몇 명 + 지금 로그인한 사람. 삭제 · 권한 · 정지 · 작업 기록이 이 브라우저에 유지된다
  const EXTRA_USERS = [
    ["kim_coder", "코딩하는김", 420, 4, 12, -40, 0], ["park_py", "파이썬박", 260, 3, 5, -21, -1], ["lee_algo", "알고리즘이", 880, 6, 31, -75, 0],
    ["choi_ds", "자료구조최", 150, 2, 0, -12, -3], ["jung_new", "새내기정", 30, 1, 1, -2, 0], ["han_rest", "쉬는중한", 95, 1, 0, -60, -25]
  ];
  const dayStr = (offset) => { const d = new Date(); d.setDate(d.getDate() + offset); return d.toISOString().slice(0, 10); };
  // 아이디마다 늘 같은 숫자가 나오도록 (새로고침해도 통계가 바뀌지 않게)
  const seeded = (key) => { let h = 2166136261; for (const ch of String(key)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return () => { h = Math.imul(h ^ (h >>> 15), 2246822507) >>> 0; return (h % 10000) / 10000; }; };
  function adminUsers() {
    if (!state.adminUsers) state.adminUsers = clone(fixtureData("/api/admin/users")) || [];
    // 임시 회원은 한 번만 넣는다 (예전에 저장된 목록에도 추가)
    if (!state.adminSeeded) {
      state.adminSeeded = true;
      EXTRA_USERS.forEach(([username, nickname, exp, level, streak, joined, active], i) => {
        if (state.adminUsers.some(u => u.username === username)) return;
        state.adminUsers.push({ id: 101 + i, username, nickname, exp, level, streak, created_at: `${dayStr(joined)}T09:00:00`, last_active_date: dayStr(active),
          is_admin: false, avatar_url: "", no_password: false, solved: Math.round(exp / 40), game_clears: Math.round(exp / 90) });
      });
      // han_rest 는 정지된 회원 예시
      const rest = state.adminUsers.find(u => u.username === "han_rest");
      if (rest && !rest.suspension) rest.suspension = { until: dayStr(6), reason: "다른 회원에게 욕설", by: "admin", at: `${dayStr(-1)}T18:20:00` };
      saveState();
    }
    const me = user();
    const today = dayStr(0);
    const row = {
      id: me.id, username: me.username, nickname: me.nickname, exp: me.exp || 0, level: me.level || 1, streak: me.streak || 0,
      created_at: me.created_at || `${today}T00:00:00`, last_active_date: today, is_admin: !!me.is_admin,
      avatar_url: me.avatar_url || "", no_password: false, solved: me.solved_count || 0, game_clears: 0
    };
    const i = state.adminUsers.findIndex(u => u.id === me.id || u.username === me.username);
    if (i >= 0) state.adminUsers[i] = { ...state.adminUsers[i], ...row };
    else state.adminUsers.unshift(row);
    // 정지 기한이 지났으면 자동으로 풀린다
    state.adminUsers.forEach(u => {
      if (u.suspension && u.suspension.until && u.suspension.until < today) u.suspension = null;
      u.status = u.suspension ? "suspended" : "active";
      u.accuracy = userQuiz(u).accuracy;
      u.suspended_until = u.suspension ? u.suspension.until : null;
    });
    return state.adminUsers;
  }
  const adminTarget = (path) => {
    const id = Number(path.split("/")[4]);
    return adminUsers().find(u => u.id === id) || null;
  };
  const adminOnly = () => (user().is_admin ? null : fail(403, "관리자만 할 수 있어요."));
  // 관리자 작업 기록: 누가 · 언제 · 누구에게 · 무엇을
  function adminLog(action, target, detail) {
    if (!state.adminLog) state.adminLog = seedAdminLog();
    state.adminLog.unshift({ id: Date.now(), at: new Date().toISOString().slice(0, 19), admin: user().username, action, target: target ? target.username : "-", detail: detail || "" });
    state.adminLog = state.adminLog.slice(0, 200);
  }
  function seedAdminLog() {
    return [
      { id: 3, at: `${dayStr(-1)}T18:20:00`, admin: "admin", action: "suspend", target: "han_rest", detail: "7일 정지 · 사유: 다른 회원에게 욕설" },
      { id: 2, at: `${dayStr(-3)}T10:05:00`, admin: "admin", action: "reset_password", target: "park_py", detail: "임시 비밀번호 발급" },
      { id: 1, at: `${dayStr(-6)}T14:40:00`, admin: "admin", action: "grant_admin", target: "lee_algo", detail: "관리자 지정 후 같은 날 해제" }
    ];
  }
  const WRONG_CONCEPTS = [
    ["리스트 인덱스", "알고리즘"], ["range 끝값", "하루 3제"], ["딕셔너리 키 찾기", "자료구조"], ["재귀 종료 조건", "알고리즘"],
    ["큐와 스택 차이", "자료구조"], ["문자열 슬라이싱", "가상 프로젝트"], ["이진 탐색 중간값", "알고리즘"], ["함수 return", "설계"]
  ];
  const WRONG_PROBLEMS = [
    ["algo_binary:q1", "이진 탐색: 다음에 볼 범위는?", "알고리즘"], ["algo_bubble:q2", "버블 정렬: 한 바퀴 뒤 리스트는?", "알고리즘"],
    ["ds_queue:q1", "큐: popleft 뒤 남은 값은?", "자료구조"], ["daily:range", "range(1, 5)가 만드는 수는?", "하루 3제"],
    ["design_library", "도서관 대출: 알맞은 자료구조 고르기", "설계"], ["algo_recursion:q1", "재귀: 몇 번 호출될까?", "알고리즘"],
    ["algo_selection:q1", "선택 정렬: 두 번째 바퀴 뒤 리스트는?", "알고리즘"], ["ds_dict:q2", "딕셔너리: 없는 키를 꺼내면?", "자료구조"],
    ["ds_stack:q1", "스택: pop 두 번 뒤 남는 값은?", "자료구조"], ["daily:slice", "\"python\"[1:4]의 결과는?", "하루 3제"],
    ["design_cafe", "카페 주문: 흐름도 순서 맞추기", "설계"], ["proj_grades:core", "성적 리포트: 평균 구하는 줄 고르기", "가상 프로젝트"],
    ["algo_linear:q2", "선형 탐색: 몇 번 비교할까?", "알고리즘"], ["ds_set:q1", "집합: 중복을 넣으면 길이는?", "자료구조"]
  ];
  function adminStats() {
    const users = adminUsers();
    const today = dayStr(0);
    const r = seeded(today.slice(0, 7));   // 한 달 동안은 같은 통계
    const wrongConcepts = WRONG_CONCEPTS.map(([concept, menu]) => ({ concept, menu, wrong_count: 8 + Math.round(r() * 60), users: 1 + Math.round(r() * users.length) }))
      .sort((a, b) => b.wrong_count - a.wrong_count);
    const wrongProblems = WRONG_PROBLEMS.map(([problem_id, title, menu]) => {
      const attempts = 20 + Math.round(r() * 120);
      return { problem_id, title, menu, attempts, wrong_rate: Math.round(25 + r() * 50) };
    }).sort((a, b) => b.wrong_rate - a.wrong_rate);
    const menu = [["daily", "하루 3제"], ["algo", "알고리즘"], ["ds", "자료구조"], ["design", "설계"], ["project", "가상 프로젝트"], ["vocab", "개념 단어장"]]
      .map(([key, label]) => ({ menu: key, label, attempts: 30 + Math.round(r() * 300) }));
    const daily = Array.from({ length: 7 }, (_, i) => {
      const date = dayStr(i - 6);
      return { date, active: date === today ? users.filter(u => u.last_active_date === today).length : 1 + Math.round(r() * Math.max(1, users.length - 1)) };
    });
    return {
      summary: {
        total_users: users.length,
        active_today: users.filter(u => u.last_active_date === today).length,
        new_this_week: users.filter(u => (u.created_at || "").slice(0, 10) >= dayStr(-6)).length,
        suspended: users.filter(u => u.status === "suspended").length,
        avg_accuracy: users.length ? Math.round(users.reduce((n, u) => n + (u.accuracy || 0), 0) / users.length) : 0,
        low_accuracy: users.filter(u => (u.accuracy || 0) < 60).length
      },
      daily_active: daily, menu_usage: menu, top_wrong_concepts: wrongConcepts.slice(0, 6), top_wrong_problems: wrongProblems.slice(0, 12)
    };
  }
  // ---- 관리자: AI가 만든 프로젝트 (회원들의 AI 맞춤 프로젝트 모음) ----
  const STUDIO_SAMPLES = [
    ["게임", "던전 횃불 원정표", "방마다 필요한 횃불 수로 끝까지 갈 수 있는 방 수와 남은 횃불을 계산", "누적 계산"],
    ["게임", "보스전 명장면 편집기", "연속 타격 기록에서 하이라이트 구간 수와 최고 기록 구간을 찾기", "조건 분기"],
    ["음악 플레이리스트", "플레이리스트 재생 시간표", "곡 길이를 더해 전체 재생 시간과 30분 안에 들을 곡 수 구하기", "반복과 누적"],
    ["가계부", "한 달 가계부 정리기", "지출을 분류별로 더하고 예산을 넘은 분류 알려주기", "딕셔너리"],
    ["지하철 길찾기", "환승 횟수 계산기", "노선 목록에서 환승이 가장 적은 경로 고르기", "리스트"],
    ["운동 기록", "주간 운동 목표 체크", "요일별 운동 시간으로 목표를 채운 날 수 세기", "조건 분기"],
    ["식당 웨이팅 줄", "웨이팅 순번 안내기", "도착 순서대로 입장시키고 예상 대기 시간 알려주기", "큐"],
    ["학점 계산기", "이번 학기 평점 계산", "과목별 학점과 성적으로 평점 평균 구하기", "반복과 누적"],
    ["영화 추천", "취향 영화 골라주기", "장르 점수로 상위 3편을 골라 추천하기", "정렬"],
    ["택배 배송 추적", "배송 단계 알림", "배송 기록에서 현재 단계와 걸린 날짜 계산", "문자열 나누기"],
    ["게임", "인벤토리 정리 도우미", "아이템 무게 합이 가방 한도를 넘지 않게 고르기", "리스트"],
    ["주식 차트", "가장 많이 오른 날 찾기", "하루 종가 목록에서 전날보다 가장 많이 오른 날 찾기", "최댓값 찾기"]
  ];
  const STUDIO_STATES = ["candidate", "saved", "active", "completed", "active", "saved"];
  function adminStudio() {
    if (!state.adminStudio) {
      const users = adminUsers().filter(u => u.username !== user().username);
      state.adminStudio = STUDIO_SAMPLES.map(([interest, title, summary, concept], i) => {
        const owner = users[i % users.length] || { username: "demo", nickname: "데모학생" };
        const status = STUDIO_STATES[i % STUDIO_STATES.length];
        const total = 3;
        const done = status === "completed" ? 3 : status === "active" ? 1 + (i % 2) : 0;
        return {
          id: `st-${1000 + i}`, title, summary, interest, concept, status,
          owner: owner.username, owner_nickname: owner.nickname,
          completed_steps: done, total_steps: total,
          source: i % 4 === 3 ? "fallback" : "ai",
          created_at: `${dayStr(-(i * 2 + 1))}T1${i % 10}:20:00`,
          hidden: null,
          steps: [
            { number: 1, title: "입력을 읽고 자료구조에 담기", passed: done >= 1 },
            { number: 2, title: `${concept}로 핵심 계산 만들기`, passed: done >= 2 },
            { number: 3, title: "결과를 형식에 맞게 출력하기", passed: done >= 3 }
          ]
        };
      });
      saveState();
    }
    return state.adminStudio;
  }
  const studioTarget = (path) => adminStudio().find(p => p.id === decodeURIComponent(path.split("/")[4])) || null;

  const SKILL = ["테스트 전", "하", "중", "상"];
  // 회원별 문제 풀이 수 · 정답 수 (아이디마다 늘 같은 값)
  function userQuiz(u) {
    const r = seeded(u.username);
    const quiz = Math.round(u.exp / 6 + r() * 20);
    const correct = Math.round(quiz * (0.45 + r() * 0.45));
    return { r, quiz, correct, accuracy: quiz ? Math.round(correct / quiz * 100) : 0 };
  }
  function adminUserDetail(u) {
    const { r, quiz, correct } = userQuiz(u);
    const concepts = WRONG_CONCEPTS.map(([c]) => c).sort(() => r() - 0.5).slice(0, 3);
    return {
      ...u,
      skill: SKILL[u.id === user().id ? (user().skill_level || 0) : 1 + Math.floor(r() * 3)],
      total_attendance: Math.max(u.streak, Math.round(u.exp / 25)),
      stats: { quiz_attempts: quiz, quiz_correct: correct, accuracy: quiz ? Math.round(correct / quiz * 100) : 0,
        tasks_passed: u.solved, designs_passed: Math.round(r() * 4), vocab_mastered: Math.round(u.exp / 15), projects_completed: Math.round(r() * 2) },
      weak_concepts: concepts,
      recent_wrong: WRONG_PROBLEMS.slice().sort(() => r() - 0.5).slice(0, 3).map(([id, title, menu], i) => ({ problem_id: id, title, menu, at: `${dayStr(-i - 1)}T2${i}:10:00` })),
      suspension: u.suspension || null,
      admin_log: (state.adminLog || seedAdminLog()).filter(l => l.target === u.username).slice(0, 5)
    };
  }

  // ---- 출석 · 연속 학습 · 출석 방어권 ----
  // 하루 첫 학습(문제 풀이 등)을 하면 출석이 인정되고 연속 일수가 오른다.
  // 그날 처음 한 문제를 풀면 출석 방어권 1개 (최대 2개). 하루를 빠졌을 때 방어권이 있으면 연속 기록을 지켜준다.
  const FREEZE_MAX = 2;
  const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  // 출석: 그날 처음 학습(문제 풀이)을 하면 인정 (+25 EXP). 연속 학습일은 여기서 바꾸지 않는다
  // 출석 방어권: 하루 한 번, 그날 첫 문제를 맞혔을 때만 +1 (최대 2개). 첫 문제를 틀리면 그날은 없음
  function markStudy(firstCorrect = false) {
    const u = user();
    const today = ymd(new Date());
    if (u.last_attend_date === today) return null;
    u.last_attend_date = today;
    u.attended_today = true;
    u.total_attendance = (u.total_attendance || 0) + 1;
    u.exp = (u.exp || 0) + 25;
    u.week_attendance = [...(u.week_attendance || []).filter(d => d.date !== today), { date: today, attended: true }];
    const freeze = firstCorrect && (u.streak_freezes || 0) < FREEZE_MAX ? 1 : 0;
    u.streak_freezes = (u.streak_freezes || 0) + freeze;
    saveState();
    return {
      message: "오늘 학습으로 출석 인정! 오늘의 퀘스트를 모두 끝내면 연속 학습일이 늘어나요.",
      streak: u.streak || 0, previous_streak: u.streak || 0, rewards: { exp: 25, streak_freeze: freeze }, new_badges: []
    };
  }

  // 연속 학습일: 오늘의 퀘스트(출석 · 하루 3제 완주 · 설계 채점)를 모두 끝낸 날만 +1.
  // 어제도 끝냈으면 이어지고, 하루를 빠졌으면 출석 방어권 1개로 지킨다. 그보다 오래 쉬면 1부터 다시
  function checkQuestStreak() {
    const u = user();
    const now = new Date();
    const today = ymd(now);
    if (u.streak_date === today || !questsToday().all_done) return null;
    const yesterday = ymd(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1));
    const dayBefore = ymd(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 2));
    const before = u.streak || 0;
    let usedFreeze = false;
    if (u.streak_date === yesterday) u.streak = before + 1;
    else if (u.streak_date === dayBefore && (u.streak_freezes || 0) > 0) { u.streak_freezes -= 1; u.streak = before + 1; usedFreeze = true; }
    else u.streak = 1;
    u.streak_date = today;
    u.streak_done_today = true;
    saveState();
    return {
      streak: u.streak, previous_streak: before, used_freeze: usedFreeze,
      message: `오늘의 퀘스트 완료! 오늘이 연속 학습일로 인정돼 ${u.streak}일 연속이에요.${usedFreeze ? " (출석 방어권으로 어제 빠진 날을 지켰어요)" : ""}`
    };
  }
  // 화면에 보여줄 연속 학습일: 이틀 이상 비었으면(방어권으로도 못 지키면) 0
  function normalizeStreak(u) {
    const now = new Date();
    const today = ymd(now);
    // 예전 규칙(첫 학습 = 연속 +1)으로 쌓인 값은 퀘스트 기준으로 다시 센다
    if (!u.streak_rule_v2) { u.streak_rule_v2 = true; u.streak = 0; u.streak_date = null; }
    const yesterday = ymd(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1));
    const dayBefore = ymd(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 2));
    const alive = u.streak_date === today || u.streak_date === yesterday || (u.streak_date === dayBefore && (u.streak_freezes || 0) > 0);
    if (!alive) u.streak = 0;
    u.streak_done_today = u.streak_date === today;
    u.attended_today = u.last_attend_date === today;
  }
  // ---- 하루 3제 (백엔드 협의 전 임시 데이터) ----
  // 사용자 · 날짜별로 푼 결과를 저장해서, 새로고침해도 완주 표시가 남고 틀린 문제는 오답 노트에 쌓인다
  const DAILY_KEY = {
    "vocab:return": { answer: 1, explain: "return은 함수의 결과값을 호출한 곳으로 돌려줘요. print는 화면에 보여주기만 해요." },
    "lesson:ds_stack:0": { answer: 0, explain: "스택은 나중에 넣은 것을 먼저 꺼내요(LIFO). 1, 2, 3을 넣고 두 번 pop하면 3, 2가 빠지고 [1]이 남아요." },
    "design:design_wordquiz:3": { answer: 2, explain: "random.shuffle은 리스트만 섞을 수 있어요. 딕셔너리의 단어들을 list(...)로 꺼낸 뒤 섞어요." }
  };
  const dailyStore = () => {
    const key = `${user().username}:${ymd(new Date())}`;
    if (!state.daily || state.daily.key !== key) state.daily = { key, results: {} };
    return state.daily;
  };
  function dailyToday(f) {
    const base = f ? clone(f.data) : clone(fixtureData("/api/daily")) || { items: [] };
    const st = dailyStore();
    base.date = ymd(new Date());
    base.reward = { exp: base.reward ? base.reward.exp : 30 };
    base.items.forEach(it => { it.result = st.results[it.idx] || null; });
    base.completed = base.items.length > 0 && base.items.every(it => it.result);
    return base;
  }
  // 하루 3제 · 퀴즈에서 틀린 문제 (이 브라우저에만 저장)
  const localNotes = () => {
    const name = user().username;
    if (!state.notes || state.notes.user !== name) state.notes = { user: name, list: [] };
    return state.notes.list;
  };
  function addLocalNote(it, choice, key) {
    const list = localNotes();
    const now = new Date().toISOString().slice(0, 19);
    const ex = list.find(n => n.problem_id === `daily:${it.ref}`);
    const detail = { kind: "quiz", question: it.question, code: it.code || "", picked: it.options[choice] || "",
      answer: it.options[key.answer] || "", why: key.explain, wrong_why: `'${it.options[choice] || ""}'은(는) 정답이 아니에요. 정답 '${it.options[key.answer] || ""}'과(와) 비교하며 해설을 읽어보세요.` };
    if (ex) { ex.attempt_count += 1; ex.updated_at = now; ex.detail = detail; ex.is_resolved = 0; return; }
    list.unshift({ id: `dl-${Date.now().toString(36)}`, user_id: user().id, problem_id: `daily:${it.ref}`, problem_title: `하루 3제 · ${it.title}`,
      concept_tag: (it.title || "").split("·").pop().trim() || "하루 3제", failed_code: "", error_line: null, error_concept: "하루 3제",
      memo: "", is_resolved: 0, attempt_count: 1, created_at: now, updated_at: now, explain: null, detail, kind: "quiz", open: it.open || null });
  }

  // ---- 수준 직접 고르기 · 난이도 조정 제안 (백엔드 협의 전 임시 데이터) ----
  // 최근 객관식 · 채점 결과 20개로 정답률을 보고, 높으면 한 단계 올리기 · 낮으면 내리기를 제안한다
  const LEVEL_LABEL = { 1: "초급", 2: "중급", 3: "고급" };
  function recordAnswer(correct) {
    const u = user();
    u.recent_answers = [...(u.recent_answers || []), correct ? 1 : 0].slice(-20);
    saveState();
  }
  function levelSuggestion() {
    const u = user();
    const cur = Number(u.skill_level) || 0;
    const recent = u.recent_answers || [];
    const sample = recent.length;
    const right = recent.reduce((n, x) => n + x, 0);
    const accuracy = sample ? Math.round(right / sample * 100) : null;
    let direction = null;
    const dismissed = u.level_dismissed_at && u.level_dismissed_at.n === sample;
    if (cur && sample >= 5 && !dismissed) {
      if (accuracy >= 80 && cur < 3) direction = "up";
      else if (accuracy <= 30 && cur > 1) direction = "down";
    }
    const suggested = direction === "up" ? cur + 1 : direction === "down" ? cur - 1 : null;
    return {
      current: cur, current_label: LEVEL_LABEL[cur] || "레벨 테스트 전", suggested, suggested_label: suggested ? LEVEL_LABEL[suggested] : null,
      direction, accuracy, sample,
      reason: direction === "up" ? `최근 ${sample}문제 중 ${right}문제를 맞혔어요 (정답률 ${accuracy}%). 한 단계 올려도 충분해요.`
        : direction === "down" ? `최근 ${sample}문제 정답률이 ${accuracy}%예요. 한 단계 내려서 기초를 다지면 더 빨리 늘어요.`
        : sample < 5 ? `문제를 ${5 - sample}개 더 풀면 깡교수님이 난이도를 봐드려요.` : `지금 난이도가 잘 맞아요 (최근 정답률 ${accuracy}%).`
    };
  }

  // ---- 개념 퀴즈(스피치) 기록 ----
  const speechLog = () => {
    const name = user().username;
    if (!state.speech || state.speech.user !== name) state.speech = { user: name, list: [] };
    return state.speech.list;
  };
  function recordSpeech(b, data) {
    const topics = (fixtureData("/api/speech/topics") || {}).topics || [];
    const t = topics.find(x => x.id === b.topic_id) || {};
    speechLog().unshift({
      id: `sp-${Date.now().toString(36)}`, topic_id: b.topic_id, topic_title: t.title || b.topic_id,
      transcript: String(b.transcript || ""), duration_sec: b.duration_sec || 0, score: data.score, grade: data.grade,
      breakdown: data.breakdown, strengths: data.strengths, improvements: data.improvements, missing: data.missing,
      created_at: new Date().toISOString().slice(0, 19)
    });
    state.speech.list = speechLog().slice(0, 100);
  }

  // ---- 관리자 콘텐츠 관리: 기본 개념 · 퀴즈 질문 · 수준 테스트 문항 · 채점 기준표 ----
  const CONTENT_KINDS = ["concepts", "quiz", "placement", "rubrics"];
  function seedContent(kind) {
    const F = fixtures();
    if (kind === "concepts") {
      const v = fixtureData("/api/vocab") || { words: [], categories: {} };
      return v.words.map((w, i) => ({ id: `c${i + 1}`, term: w.term, category: v.categories[w.cat] || w.cat, meaning: w.meaning, example: w.example || "" }));
    }
    if (kind === "quiz") {
      const out = [];
      F.filter(x => /^\/api\/lessons\/[a-z_]+$/.test(x.path) && x.data && x.data.quiz).forEach(x => x.data.quiz.forEach(q => {
        const known = F.find(k => k.path === "/api/quiz/check" && k.body && k.body.ref === q.ref);
        out.push({ id: `q${out.length + 1}`, ref: q.ref, question: q.question, options: q.options, answer: known ? known.data.answer : 0, concept: x.data.title || x.path.split("/").pop() });
      }));
      return out;
    }
    if (kind === "placement") {
      const p = fixtureData("/api/placement") || { questions: [] };
      return p.questions.map(q => ({ id: `p${q.idx + 1}`, level: q.level, question: q.question, code: q.code || "", options: q.options, answer: 0 }));
    }
    return [
      { id: "r1", target: "초급 · 코드 빈칸 문제", level: "초급", criteria: [{ item: "빈칸 줄이 테스트를 통과한다", points: 60 }, { item: "출제 의도의 방법(연습 개념)을 썼다", points: 30 }, { item: "변수 이름 · 읽기 쉬움", points: 10 }] },
      { id: "r2", target: "중급 · 주요 함수 작성", level: "중급", criteria: [{ item: "모든 테스트 통과", points: 50 }, { item: "출제 의도의 방법을 썼다", points: 30 }, { item: "예외 입력(빈 리스트 등) 처리", points: 10 }, { item: "읽기 쉬운 구조", points: 10 }] },
      { id: "r3", target: "고급 · 주제와 요구사항으로 프로젝트 작성", level: "고급", criteria: [{ item: "요구사항을 모두 충족", points: 40 }, { item: "출제 의도의 방법을 썼다", points: 25 }, { item: "함수 나누기 · 설계", points: 20 }, { item: "실행 예시와 같은 결과", points: 15 }] }
    ];
  }
  const contentStore = (kind) => {
    if (!state.content) state.content = {};
    if (!state.content[kind]) state.content[kind] = seedContent(kind);
    return state.content[kind];
  };
  const CONTENT_NAME = { concepts: "기본 개념", quiz: "퀴즈 질문", placement: "수준 테스트 문항", rubrics: "채점 기준표" };
  function contentLabel(kind, it) { return `${CONTENT_NAME[kind]} · ${it.term || it.target || it.question || it.id}`.slice(0, 60); }
  function checkContent(kind, b) {
    if (kind === "concepts" && !(b.term && b.meaning)) return "개념 이름과 뜻을 적어주세요.";
    if ((kind === "quiz" || kind === "placement")) {
      if (!b.question) return "질문을 적어주세요.";
      if (!Array.isArray(b.options) || b.options.filter(Boolean).length < 2) return "보기를 2개 이상 적어주세요.";
      if (!(Number(b.answer) >= 0 && Number(b.answer) < b.options.length)) return "정답 번호가 보기 범위를 벗어나요.";
    }
    if (kind === "rubrics") {
      if (!b.target) return "어떤 문제의 기준인지 적어주세요.";
      const sum = (b.criteria || []).reduce((n, c) => n + Number(c.points || 0), 0);
      if (!(b.criteria || []).length || sum !== 100) return `채점 항목의 배점 합이 100이어야 해요 (지금 ${sum}).`;
    }
    return "";
  }

  // ---- 채점 결과 상세 (보고서 2.1 · 3.3 grade): 항목별 점수 · 틀린 줄 · 더 나은 방법 · 부족한 개념 ----
  function taskGradeDetail(taskId, data) {
    const total = data.total || 1;
    const ratio = (data.passed_count || 0) / total;
    const testPts = Math.round(60 * ratio);
    const intentPts = data.passed ? 30 : Math.round(30 * ratio);
    const score = testPts + intentPts + (data.passed ? 10 : 5);
    const failed = (data.results || []).find(r => !r.ok && !r.hidden);
    return {
      score, verdict: data.passed ? "정답" : "오류",
      criteria: [
        { item: "테스트 통과", points: testPts, max_points: 60, reason: data.passed ? "" : `테스트 ${total}개 중 ${data.passed_count || 0}개 통과` },
        { item: "출제 의도의 방법을 썼다", points: intentPts, max_points: 30, reason: data.passed ? "" : "직접 훑으며 비교하는 방식이 완성되지 않았어요" },
        { item: "읽기 쉬운 코드", points: data.passed ? 10 : 5, max_points: 10, reason: data.passed ? "" : "값을 돌려주지 않는 부분이 있어요" }
      ],
      wrong_lines: data.line ? [{ line: data.line, reason: data.concept || "이 줄을 확인해보세요" }]
        : failed ? [{ line: null, reason: `${failed.call} → 기대 ${failed.expected}, 내 결과 ${failed.got}` }] : [],
      better_approach: data.passed ? "지금처럼 첫 값을 기억해 두고 하나씩 비교하면 돼요. 빈 리스트가 들어오면 어떻게 할지도 정해두면 더 좋아요."
        : "첫 값을 변수에 담고, for 문으로 나머지 값과 비교하며 더 작은 값으로 바꾼 뒤 마지막에 return 하세요.",
      missing_concepts: data.passed ? [] : [conceptFromTask(taskId) && conceptFromTask(taskId).term || "return"].filter(Boolean)
    };
  }

  // 오늘의 퀘스트: 출석 · 하루 3제 완주 · 설계 채점 (실제 학습 기록으로 판단)
  function questsToday() {
    const u = user();
    const today = ymd(new Date());
    const list = [
      { id: "attend", title: "출석체크 하기", done: u.last_attend_date === today },
      { id: "daily", title: "하루 3제 완주하기", done: u.daily_done_date === today },
      { id: "design", title: "설계 시뮬레이션 1번 채점받기", done: u.design_graded_date === today }
    ].map(q => ({ ...q, progress: q.done ? 1 : 0, target: 1 }));
    return { date: today, quests: list, all_done: list.every(q => q.done), claimed: u.quest_claimed_date === today, chest_reward: { exp: 20 } };
  }

  // 문제를 푼 요청들 (하루 첫 학습이면 출석)
  const STUDY_KEYS = new Set(["POST /api/quiz/check", "POST /api/daily/answer", "POST /api/tasks/{task_id}/submit",
    "POST /api/design/{scenario_id}/grade", "POST /api/projects/{project_id}/explain", "POST /api/speech/evaluate", "POST /api/vocab/{word_id}/review"]);

  // 요청 값에 따라 응답을 바꾸는 주소들 (나머지는 예시 응답 그대로)
  const HANDLERS = {
    "GET /api/admin/users": () => adminOnly() || ok(adminUsers()),
    "GET /api/admin/users/{target_id}": (b, f, path) => {
      const t = adminTarget(path);
      return adminOnly() || (t ? ok(adminUserDetail(t)) : fail(404, "회원을 찾을 수 없어요."));
    },
    "GET /api/admin/stats": () => adminOnly() || ok(adminStats()),
    "GET /api/admin/studio-projects": () => adminOnly() || ok(adminStudio().map(({ steps, ...rest }) => rest)),
    "GET /api/admin/studio-projects/{project_id}": (b, f, path) => {
      const p = studioTarget(path);
      return adminOnly() || (p ? ok(p) : fail(404, "프로젝트를 찾을 수 없어요."));
    },
    "POST /api/admin/studio-projects/{project_id}/hide": (b, f, path) => {
      const p = studioTarget(path);
      if (!p) return fail(404, "프로젝트를 찾을 수 없어요.");
      if (b.hidden === false) {
        p.hidden = null;
        adminLog("unhide_project", { username: p.owner }, `AI 프로젝트 다시 보이기 · ${p.title}`);
        return ok({ success: true, hidden: null });
      }
      const reason = String(b.reason || "").trim();
      if (!reason) return fail(422, "숨기는 이유를 적어주세요.");
      p.hidden = { reason, by: user().username, at: new Date().toISOString().slice(0, 19) };
      adminLog("hide_project", { username: p.owner }, `AI 프로젝트 숨김 · ${p.title} · 사유: ${reason}`);
      return ok({ success: true, hidden: p.hidden });
    },
    "GET /api/admin/audit-logs": () => {
      if (!state.adminLog) state.adminLog = seedAdminLog();
      return adminOnly() || ok(state.adminLog);
    },
    "POST /api/admin/users/{target_id}/admin": (b, f, path) => {
      const t = adminTarget(path);
      if (!t) return fail(404, "회원을 찾을 수 없어요.");
      if (t.id === user().id) return fail(400, "자기 자신의 권한은 바꿀 수 없어요.");
      t.is_admin = !!b.is_admin;
      adminLog(t.is_admin ? "grant_admin" : "revoke_admin", t, t.is_admin ? "관리자 지정" : "관리자 해제");
      return ok({ success: true });
    },
    "POST /api/admin/users/{target_id}/reset-password": (b, f, path) => {
      const t = adminTarget(path);
      if (!t) return fail(404, "회원을 찾을 수 없어요.");
      adminLog("reset_password", t, "임시 비밀번호 발급");
      return ok({ temp_password: Math.random().toString(36).slice(2, 10) });
    },
    "POST /api/admin/users/{target_id}/suspend": (b, f, path) => {
      const t = adminTarget(path);
      if (!t) return fail(404, "회원을 찾을 수 없어요.");
      if (t.id === user().id) return fail(400, "자기 자신은 정지할 수 없어요.");
      const reason = String(b.reason || "").trim();
      if (!reason) return fail(422, "정지 사유를 적어주세요.");
      const days = b.days === null || b.days === undefined ? null : Number(b.days);
      t.suspension = { until: days ? dayStr(days) : null, reason, by: user().username, at: new Date().toISOString().slice(0, 19) };
      adminLog("suspend", t, `${days ? `${days}일` : "무기한"} 정지 · 사유: ${reason}`);
      adminUsers();
      return ok({ success: true, suspension: t.suspension });
    },
    "POST /api/admin/users/{target_id}/unsuspend": (b, f, path) => {
      const t = adminTarget(path);
      if (!t) return fail(404, "회원을 찾을 수 없어요.");
      t.suspension = null;
      adminLog("unsuspend", t, "정지 해제");
      adminUsers();
      return ok({ success: true });
    },
    "DELETE /api/admin/users/{target_id}": (b, f, path) => {
      const t = adminTarget(path);
      if (!t) return fail(404, "회원을 찾을 수 없어요.");
      if (t.id === user().id) return fail(400, "자기 자신은 삭제할 수 없어요.");
      state.adminUsers = state.adminUsers.filter(u => u.id !== t.id);
      adminLog("delete", t, "계정 삭제");
      return ok({ success: true });
    },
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
    // 내 단어 추가: '내 단어'(cat: mine)에 저장해서 단어장에 바로 보이게 한다
    "POST /api/vocab/custom": (b) => {
      const term = String(b.term || "").trim();
      const meaning = String(b.meaning || "").trim();
      if (!term || !meaning) return fail(400, "단어와 뜻을 적어주세요.");
      const v = vocab();
      if (v.words.some(w => w.custom && w.term === term)) return fail(409, "이미 내 단어장에 있는 단어예요.");
      v.categories = { ...(v.categories || {}), mine: "내 단어" };
      const word = { id: `u${Date.now().toString(36)}`, term, meaning, concept: String(b.note || "").trim(), example: "", output: "",
        cat: "mine", custom: true, source: String(b.source || ""), created_at: new Date().toISOString().slice(0, 19), progress: null };
      v.words.unshift(word);
      return ok({ word });
    },
    "DELETE /api/vocab/custom/{word_id}": (b, f, path) => {
      const id = decodeURIComponent(path.split("/").pop());
      const v = vocab();
      const before = v.words.length;
      v.words = v.words.filter(w => !(w.custom && w.id === id));
      return v.words.length < before ? ok({ success: true }) : fail(404, "단어를 찾을 수 없어요.");
    },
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
    "GET /api/quests": () => ok(questsToday()),
    // 바탕화면 · 시작 리포트의 진행 현황: 하루 3제는 오늘 푼 기록으로 채운다
    // 힌트: 문제(target_id) · 단계(level)마다 다른 힌트. 예시 데이터에 같은 문제 · 단계가 있으면 그것을 쓴다
    "POST /api/hints/unlock": (b, f) => {
      const level = [1, 2, 3].includes(Number(b.level)) ? Number(b.level) : 1;
      if (f && f.body && f.body.target_id === b.target_id && Number(f.body.level) === level) return ok({ ...clone(f.data), user: user() });
      const lesson = fixtures().find(x => /^\/api\/lessons\/[a-z_]+$/.test(x.path) && x.data && x.data.task && x.data.task.id === b.target_id);
      const t = lesson ? lesson.data.task : null;
      const ex = t && t.examples && t.examples[0];
      const fn = t ? ((t.starter || "").match(/def\s+(\w+)\s*\(([^)]*)\)/) || []) : [];
      const hint = level === 1
        ? { level, title: "1단계 힌트: 방향 잡기", message: [
            t ? `할 일: ${t.title}` : "할 일을 한 문장으로 다시 말해 보세요.",
            ex ? `예시를 손으로 따라가 보세요: ${ex.call} → ${ex.expected}` : "작은 예시 하나를 손으로 풀어 보세요.",
            t && t.rules && t.rules.length ? `조건: ${t.rules.join(", ")}` : "",
            "손으로 푼 순서(무엇을 기억하고, 무엇과 비교하고, 언제 바꾸는지)를 그대로 코드로 옮기면 돼요."
          ].filter(Boolean).join("\n") }
        : level === 2
        ? { level, title: "2단계 힌트: 핵심 개념", message: [
            t ? `'${t.title}'은(는) "하나씩 보면서 기억하기" 패턴이에요.` : "하나씩 보면서 기억하는 패턴을 떠올려 보세요.",
            "1) 답을 담을 변수를 먼저 만든다 (첫 값, 0, 빈 리스트 중 무엇이 맞을까?)",
            "2) for 문으로 원소를 하나씩 꺼낸다",
            "3) if 로 조건을 확인해서 맞을 때만 변수를 바꾼다",
            "4) 반복이 끝난 뒤 return 한다 (반복 안에서 return 하면 첫 원소에서 끝나요)"
          ].join("\n") }
        : { level, title: "3단계 힌트: 코드 뼈대", message: [
            `def ${fn[1] || "solve"}(${fn[2] || "..."}):`,
            "    # 1) 결과를 담을 변수를 준비해요 (첫 값이나 빈 값으로 시작)",
            "    # 2) for 문으로 원소를 하나씩 확인해요",
            "    # 3) 조건에 맞으면 결과 변수를 바꿔요",
            "    # 4) 반복이 끝나면 결과를 return 해요",
            ex ? `\n확인: ${ex.call} 의 결과가 ${ex.expected} 이 나오면 성공이에요.` : ""
          ].filter(Boolean).join("\n") };
      const u = user();
      saveState();
      return ok({ hint, newly_unlocked: true, user: u });
    },
    "GET /api/home": (b, f) => {
      const data = f ? clone(f.data) : {};
      const d = dailyToday(null);
      const answered = d.items.filter(it => it.result).length;
      data.daily = { total: d.items.length, answered, correct: d.items.filter(it => it.result && it.result.correct).length, completed: d.completed };
      data.quests = questsToday();
      return ok(data);
    },
    "GET /api/room": (b, f) => {
      const data = f ? clone(f.data) : {};
      data.user = user();
      data.quests = questsToday();
      return ok(data);
    },
    "POST /api/quests/claim": () => {
      const q = questsToday();
      if (!q.all_done) return fail(400, "오늘의 퀘스트를 모두 끝내야 열 수 있어요.");
      if (q.claimed) return fail(400, "오늘 상자는 이미 열었어요.");
      const u = user();
      u.quest_claimed_date = ymd(new Date());
      u.exp = (u.exp || 0) + 20;
      saveState();
      return ok({ success: true, message: "보상 상자를 열었어요! +20 EXP", rewards: { exp: 20 }, new_badges: [], user: u });
    },
    // 퀴즈: 같은 문제(ref)의 예시면 그 정답으로 채점, 아니면 무조건 정답 처리
    "POST /api/quiz/check": (b, f) => {
      const base = f ? clone(f.data) : { explain: "임시 해설입니다." };
      const known = fixtures().find(x => x.path === "/api/quiz/check" && x.body && x.body.ref === b.ref);
      const answer = known ? known.data.answer : b.choice;
      return ok({ ...base, correct: b.choice === answer, answer, new_badges: [] });
    },
    "GET /api/daily": (b, f) => ok(dailyToday(f)),
    "POST /api/user/level": (b) => {
      const lv = Number(b.level);
      if (![1, 2, 3].includes(lv)) return fail(422, "수준은 1(초급) · 2(중급) · 3(고급) 중 하나예요.");
      const u = user();
      const before = Number(u.skill_level) || 0;
      u.skill_level = lv; u.placement_done = true; u.level_chosen = true;
      u.level_history = [...(u.level_history || []), { from: before, to: lv, source: b.source || "self", at: new Date().toISOString().slice(0, 19) }].slice(-20);
      u.recent_answers = [];   // 난이도를 바꾸면 새 난이도 기준으로 다시 잰다
      saveState();
      return ok({ message: `수준을 ${LEVEL_LABEL[lv]}(으)로 바꿨어요.`, level: lv, level_label: LEVEL_LABEL[lv], user: u });
    },
    "GET /api/user/level/suggestion": () => ok(levelSuggestion()),
    "POST /api/user/level/suggestion/dismiss": () => {
      const u = user(); u.level_dismissed_at = { n: (u.recent_answers || []).length }; saveState();
      return ok({ success: true });
    },
    "GET /api/speech/history": (b, f, path, query) => {
      const topic = new URLSearchParams(query || "").get("topic_id");
      return ok(speechLog().filter(x => !topic || x.topic_id === topic));
    },
    "GET /api/admin/content/{kind}": (b, f, path) => {
      const kind = path.split("/")[4];
      return adminOnly() || (CONTENT_KINDS.includes(kind) ? ok(clone(contentStore(kind))) : fail(404, "없는 콘텐츠 종류예요."));
    },
    "POST /api/admin/content/{kind}": (b, f, path) => {
      const kind = path.split("/")[4];
      const deny = adminOnly() || (CONTENT_KINDS.includes(kind) ? null : fail(404, "없는 콘텐츠 종류예요."));
      if (deny) return deny;
      const err = checkContent(kind, b); if (err) return fail(422, err);
      const list = contentStore(kind);
      const it = { ...clone(b), id: `${kind[0]}${Date.now().toString(36)}` };
      list.unshift(it);
      adminLog("content_create", null, contentLabel(kind, it));
      return ok(it);
    },
    "PUT /api/admin/content/{kind}/{item_id}": (b, f, path) => {
      const [, , , , kind, id] = path.split("/");
      const deny = adminOnly(); if (deny) return deny;
      const list = CONTENT_KINDS.includes(kind) ? contentStore(kind) : [];
      const i = list.findIndex(x => x.id === decodeURIComponent(id));
      if (i < 0) return fail(404, "항목을 찾을 수 없어요.");
      const err = checkContent(kind, b); if (err) return fail(422, err);
      list[i] = { ...clone(b), id: list[i].id };
      adminLog("content_update", null, contentLabel(kind, list[i]));
      return ok(list[i]);
    },
    "DELETE /api/admin/content/{kind}/{item_id}": (b, f, path) => {
      const [, , , , kind, id] = path.split("/");
      const deny = adminOnly(); if (deny) return deny;
      const list = CONTENT_KINDS.includes(kind) ? contentStore(kind) : [];
      const i = list.findIndex(x => x.id === decodeURIComponent(id));
      if (i < 0) return fail(404, "항목을 찾을 수 없어요.");
      const [gone] = list.splice(i, 1);
      adminLog("content_delete", null, contentLabel(kind, gone));
      return ok({ success: true });
    },
    "POST /api/daily/answer": (b) => {
      const d = dailyToday(null);
      const it = d.items.find(x => x.idx === Number(b.idx));
      if (!it) return fail(404, "문제를 찾을 수 없어요.");
      if (it.result) return fail(400, "이 문제는 오늘 이미 풀었어요.");
      const key = DAILY_KEY[it.ref] || { answer: 0, explain: "" };
      const choice = Number(b.choice);
      const correct = choice === key.answer;
      dailyStore().results[it.idx] = { choice, correct, answer: key.answer, explain: key.explain };
      if (!correct) addLocalNote(it, choice, key);
      const completed = d.items.every(x => x.idx === it.idx || x.result);
      const rewards = {};
      if (completed) { const u = user(); u.exp = (u.exp || 0) + d.reward.exp; rewards.exp = d.reward.exp; }
      saveState();
      return ok({ correct, ref: it.ref, answer: key.answer, explain: key.explain, open: it.open, completed, rewards, new_badges: [], user: user() });
    },
    "GET /api/wrong-notes": (b, f) => ok([...localNotes(), ...(f ? clone(f.data) : [])]),
    "POST /api/wrong-notes/{note_id}/memo": (b, f, path) => {
      const n = localNotes().find(x => x.id === decodeURIComponent(path.split("/")[3]));
      if (n) { n.memo = String(b.memo || ""); saveState(); return ok({ success: true, memo: n.memo }); }
      return ok(f ? clone(f.data) : { success: true });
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
    if (HANDLERS[key]) res = HANDLERS[key](body || {}, fixture, pathname, path.split("?")[1] || "");
    else if (fixture) res = { status: fixture.status, data: clone(fixture.data) };
    else res = fail(404, `[mock] ${method} ${pathname} 에 대한 임시 응답이 없어요.`);
    if (res.status < 400) attachWrongConcepts(key, pathname, body || {}, res.data);
    if (res.status < 400 && res.data && typeof res.data.correct === "boolean"
      && (key === "POST /api/quiz/check" || key === "POST /api/daily/answer")) recordAnswer(res.data.correct);
    if (res.status < 400 && key === "POST /api/tasks/{task_id}/submit") {
      res.data.grade_detail = taskGradeDetail(decodeURIComponent(pathname.split("/")[3]), res.data);
      recordAnswer(!!res.data.passed);
    }
    if (res.status < 400 && key === "POST /api/speech/evaluate") recordSpeech(body || {}, res.data);
    // 하루 첫 학습 → 출석 · 연속 일수 · 방어권 (예시 응답에 박혀 있던 출석 정보는 쓰지 않는다)
    if (res.data && typeof res.data === "object" && !Array.isArray(res.data)) {
      delete res.data.attendance;
      if (res.status < 400 && STUDY_KEYS.has(key)) {
        const ans = typeof res.data.correct === "boolean" ? res.data.correct : res.data.passed;
        const att = markStudy(ans === true);
        if (att) res.data.attendance = att;
        const u = user();
        const today = ymd(new Date());
        if (key === "POST /api/design/{scenario_id}/grade") u.design_graded_date = today;
        if (key === "POST /api/daily/answer" && res.data.completed) u.daily_done_date = today;
        saveState();
        const up = checkQuestStreak();
        if (up) res.data.streak_update = up;
      }
    }
    if (method !== "GET") saveState();

    // 응답 안의 user 는 현재 mock 사용자로 맞춘다 (닉네임 등 화면에서 바꾼 값 유지)
    if (res.data && typeof res.data === "object" && res.data.user && !key.startsWith("GET /api/admin")) {
      res.data.user = user();
    }
    if (window.APP_CONFIG && APP_CONFIG.MOCK_LOG) console.debug("[mock]", method, path, body || "", "→", res.status, res.data);
    return clone(res);
  }

  // 실제 백엔드에 연결한 API(backend-api.js)가 쓰는 함수: 서버에 없는 사용자 값(닉네임 · 경험치 등)을 여기 보관한다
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

  // 실서버 모드에서 백엔드 오답(/api/review)과 합쳐 보여줄 임시 오답
  const localWrongNotes = () => clone(localNotes());
  const saveLocalMemo = (id, memo) => {
    const n = localNotes().find(x => x.id === id);
    if (!n) return false;
    n.memo = String(memo || ""); n.updated_at = new Date().toISOString().slice(0, 19); saveState();
    return true;
  };
  window.MockApi = { request, routes: ROUTES, syncUser, patchUser, markStudy, checkQuestStreak, localWrongNotes, saveLocalMemo, recordAnswer };
})();
