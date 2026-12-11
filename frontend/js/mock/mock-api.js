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
    "/api/admin/users/{target_id}/admin", "/api/admin/users/{target_id}/reset-password",
    "/api/admin/users/{target_id}/suspend", "/api/admin/users/{target_id}/unsuspend",
    "/api/admin/stats", "/api/admin/audit-logs",
    "/api/admin/studio-projects", "/api/admin/studio-projects/{project_id}", "/api/admin/studio-projects/{project_id}/hide"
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
    // 예시 사용자(demo)가 아니면 id 를 따로 준다 (관리자 목록에서 '나'를 구분)
    if (f && u.username !== f.data.username) u.id = 1000 + [...u.username].reduce((n, ch) => (n * 31 + ch.charCodeAt(0)) % 9000, 0);
    // 관심사 (중간보고서 3.3) — 새 필드라 예시 데이터에 없으면 기본값
    if (!("has_interest" in u)) { u.has_interest = false; u.interest_text = null; }
    return u;
  }
  function user() {
    if (!state.user) state.user = freshUser();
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
    // 내 단어 추가: '⭐ 내 단어'(cat: mine)에 저장해서 단어장에 바로 보이게 한다
    "POST /api/vocab/custom": (b) => {
      const term = String(b.term || "").trim();
      const meaning = String(b.meaning || "").trim();
      if (!term || !meaning) return fail(400, "단어와 뜻을 적어주세요.");
      const v = vocab();
      if (v.words.some(w => w.custom && w.term === term)) return fail(409, "이미 내 단어장에 있는 단어예요.");
      v.categories = { ...(v.categories || {}), mine: "⭐ 내 단어" };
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
    "POST /api/quests/claim": () => ok({
      success: true, message: "보상 상자를 열었어요!",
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
    if (HANDLERS[key]) res = HANDLERS[key](body || {}, fixture, pathname);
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
