// static/js/app.js - 코드깡 Core Vanilla Application Logic
// 로그인 · 사용자 정보 · 오늘의 학습 · 오답 노트 · 프로필 · 마이 룸
// 학습 메뉴(하루 3제 · 개념 단어장 · 가상 프로젝트 · 알고리즘 · 자료구조 · 설계 시뮬레이터)는 learn.js
// 깡교수님 코치(레벨 테스트 · 맞춤 학습법 · 말로 설명하기)는 coach.js

const STATE = {
  user: null,
  // 메뉴별 진행 현황 (/api/home): 바탕화면 위젯 · 오늘의 학습 창에서 사용
  home: null,
  wrongNotes: [],
  // 이미 열어 본 힌트 { "task:t_algo_min": [1, 2] }
  unlockedHints: {},

  // My Room
  room: null,
  appStarted: false,

  // 오답 노트 보기 설정
  notesKind: "all",       // all / quiz / task / design
  notesOpenOnly: false
};

const SERVER_URL = "http://127.0.0.1:8000/";   // FastAPI 서버 주소 (프론트도 여기서 제공)
const TOKEN_KEY = "pystep_token";

// Document Ready
document.addEventListener("DOMContentLoaded", async () => {
  // index.html을 파일로 직접 열면 실제 API 를 부를 수 없으므로 안내 화면을 띄운다 (mock 모드는 그대로 동작)
  if (location.protocol === "file:" && !(window.APP_CONFIG && APP_CONFIG.USE_MOCK)) {
    handleFileProtocol();
    return;
  }

  setupTabs();
  setupEventListeners();
  setupAuthUI();
  setupProfileUI();
  setupRoomUI();
  setupCoachUI();
  setupInterestUI();
  setupTutorialUI();

  if (getToken() && await loadUserProfile()) {
    startApp();
  } else {
    showAuthModal();
  }
});

async function startApp() {
  if (STATE.appStarted) return;
  STATE.appStarted = true;
  try { STATE.unlockedHints = await api("/api/hints/unlocked"); } catch (err) { STATE.unlockedHints = {}; }
  loadWrongNotes();
  await loadHome();
  initLearning();
  // 가입 직후: 튜토리얼 → 레벨 테스트 → 관심사 → 맞춤 가상 프로젝트 (onboarding.js)
  if (STATE.justRegistered) return startOnboarding();
  // 접속 인사: 바탕화면 깡교수님 말풍선 5초
  if (window.CcleCcleUI && CcleCcleUI.greetCoach) CcleCcleUI.greetCoach();
  // 레벨 테스트를 아직 안 봤으면 깡교수님이 먼저 수준을 확인한다 (기존 사용자 첫 접속)
  if (STATE.user && !STATE.user.placement_done) openPlacement(false);
  else checkAndOpenDailyDashboard(false);
}

// 메뉴별 진행 현황을 다시 불러와 바탕화면 위젯을 갱신한다
async function loadHome() {
  try {
    STATE.home = await api("/api/home");
  } catch (err) {
    console.error("Failed to load home", err);
  }
  if (window.CcleCcleUI && CcleCcleUI.refreshDesktop) CcleCcleUI.refreshDesktop();
  // 바탕화면 '하다 만 학습' 줄은 문제를 풀 때마다 바로 부르지 않고 잠시 모아서 갱신한다
  clearTimeout(loadHome.ufTimer);
  if (STATE.user && STATE.home) loadHome.ufTimer = setTimeout(() => renderUnfinished(STATE.home), 1500);
  return STATE.home;
}

function handleFileProtocol() {
  const overlay = document.getElementById("file-protocol-overlay");
  if (overlay) overlay.style.display = "flex";
  const status = document.getElementById("file-protocol-status");
  // 서버가 이미 켜져 있으면 바로 이동
  fetch(SERVER_URL, { mode: "no-cors" })
    .then(() => {
      if (status) status.textContent = "서버가 켜져 있어요! 잠시 후 자동으로 이동합니다...";
      setTimeout(() => { location.href = SERVER_URL; }, 800);
    })
    .catch(() => {
      if (status) status.textContent = "아직 서버가 꺼져 있어요. 아래 순서대로 서버를 켠 뒤 접속해주세요.";
    });
}

/* ========================================================
   0. API HELPER & AUTH
   ======================================================== */
function getToken() {
  try { return localStorage.getItem(TOKEN_KEY); } catch (e) { return null; }
}

function setToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch (e) { /* 저장소 차단 환경에서는 이번 세션 동안만 유지 */ }
}

async function api(path, { method = "GET", body } = {}) {
  // 실제 요청 / 임시(mock) 응답 전환은 api-client.js + config.js 에서 한다
  // AI 작업(문제 생성 · 채점 · 분석 · 힌트)이면 로딩 표시 (ai-loading.js)
  const stopLoading = window.AiLoading ? AiLoading.begin(path, method) : () => {};
  let res;
  try {
    res = await requestApi(path, { method, body, token: getToken() });
  } finally {
    stopLoading();
  }
  const data = res.data;

  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    setToken(null);
    if (STATE.appStarted) location.reload();
    else showAuthModal();
  }
  if (!res.ok) {
    let msg = data && data.detail;
    if (Array.isArray(msg)) msg = "입력값을 다시 확인해주세요.";
    const err = new Error(msg || `요청에 실패했어요. (${res.status})`);
    err.status = res.status;
    throw err;
  }
  // 학습 결과(정답 · 오답 · 과제 실패 등)를 깡교수님 표정(kkang-face.js) 등이 듣는다
  try { if (!path.startsWith("/api/auth/") && path !== "/api/user/password") window.dispatchEvent(new CustomEvent("kkang:api", { detail: { path, method, body, data } })); } catch (e) { /* 무시 */ }
  return data;
}

let authMode = "login";

function setupAuthUI() {
  const tabLogin = document.getElementById("auth-tab-login");
  const tabRegister = document.getElementById("auth-tab-register");
  const form = document.getElementById("auth-form");

  const switchMode = (mode) => {
    authMode = mode;
    tabLogin.classList.toggle("active", mode === "login");
    tabRegister.classList.toggle("active", mode === "register");
    document.getElementById("auth-register-fields").style.display = mode === "register" ? "block" : "none";
    document.getElementById("auth-submit-btn").textContent = mode === "register" ? "가입하고 시작하기" : "로그인";
    // 가입 규칙은 백엔드(POST /api/auth/register)와 같게: 아이디 영문·숫자·_·- 3~32자, 비밀번호 8자 이상
    const register = mode === "register";
    const userInput = document.getElementById("auth-username");
    const pwInput = document.getElementById("auth-password");
    pwInput.autocomplete = register ? "new-password" : "current-password";
    pwInput.placeholder = register ? "8자 이상" : "비밀번호";
    userInput.placeholder = register ? "영문 · 숫자 · _ · - 로 3~32자" : "아이디";
    if (register) {
      pwInput.minLength = 8;
      userInput.minLength = 3;
      userInput.pattern = "[A-Za-z0-9_\\-]+";
      userInput.title = "영문 · 숫자 · _ · - 로 3~32자";
    } else {
      pwInput.removeAttribute("minlength");
      userInput.removeAttribute("minlength");
      userInput.removeAttribute("pattern");
      userInput.removeAttribute("title");
    }
    document.getElementById("auth-error").textContent = "";
  };
  tabLogin.addEventListener("click", () => switchMode("login"));
  tabRegister.addEventListener("click", () => switchMode("register"));

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorEl = document.getElementById("auth-error");
    const submitBtn = document.getElementById("auth-submit-btn");
    errorEl.textContent = "";
    const username = document.getElementById("auth-username").value.trim();
    const password = document.getElementById("auth-password").value;

    let path = "/api/auth/login";
    let body = { username, password };
    if (authMode === "register") {
      if (password !== document.getElementById("auth-password2").value) {
        errorEl.textContent = "비밀번호 확인이 일치하지 않아요.";
        return;
      }
      path = "/api/auth/register";
      body.nickname = document.getElementById("auth-nickname").value.trim() || username;
    }

    submitBtn.disabled = true;
    try {
      const data = await api(path, { method: "POST", body });
      setToken(data.token);
      STATE.user = data.user;
      renderUserWidget(data.user);
      document.getElementById("auth-modal").classList.remove("open");
      form.reset();
      if (data.password_initialized) {
        noticeToast("기존 계정에 방금 입력한 비밀번호가 등록되었어요.", "info");
      }
      noticeToast(`${escapeHtml(data.user.nickname)}님, 코드깡에 온 걸 환영해요!`, "success");
      STATE.justRegistered = authMode === "register";
      startApp();
    } catch (err) {
      errorEl.textContent = err.message;
    } finally {
      submitBtn.disabled = false;
    }
  });
}

function showAuthModal() {
  document.querySelectorAll(".modal-overlay.open").forEach(m => m.classList.remove("open"));
  document.getElementById("auth-modal").classList.add("open");
  setTimeout(() => document.getElementById("auth-username").focus(), 50);
}

/* ========================================================
   1. NAVIGATION & TAB SWITCHING
   ======================================================== */
// 창(탭)을 열 때마다 해당 메뉴의 내용을 불러온다 (이미 불러온 메뉴는 진행 표시만 갱신)
const PANE_LOADERS = {
  "pane-daily": () => loadDaily(),
  "pane-vocab": () => loadVocab(),
  "pane-project": () => loadProjects(),
  "pane-algo": () => loadLessons("algo"),
  "pane-ds": () => loadLessons("ds"),
  "pane-design": () => loadDesignList(),
  "pane-notes": () => loadWrongNotes(),
  "pane-coach": () => loadCoach(),
  "pane-room": () => loadRoom()
};

function setupTabs() {
  const tabs = document.querySelectorAll(".tab-btn");
  tabs.forEach(tab => {
    tab.addEventListener("click", () => {
      tabs.forEach(t => t.classList.remove("active"));
      tab.classList.add("active");

      const targetPaneId = tab.getAttribute("data-tab");
      document.querySelectorAll(".tab-pane").forEach(pane => {
        pane.classList.remove("active");
      });
      const targetPane = document.getElementById(targetPaneId);
      if (targetPane) targetPane.classList.add("active");

      if (STATE.appStarted && PANE_LOADERS[targetPaneId]) PANE_LOADERS[targetPaneId]();
    });
  });
}

function openPane(tabId) {
  const tab = document.getElementById(tabId);
  if (tab) tab.click();
}

/* ========================================================
   2. GLOBAL BUTTONS (로고 · 오늘의 학습 창 · 축하 창 · 오답 노트 새로고침)
   ======================================================== */
function setupEventListeners() {
  const brandLogo = document.getElementById("nav-brand-logo");
  if (brandLogo) {
    brandLogo.addEventListener("click", () => openPane("tab-nav-daily"));
    brandLogo.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openPane("tab-nav-daily");
      }
    });
  }

  // Daily Dashboard modal triggers
  ["btn-open-daily-dashboard", "user-streak-badge", "user-tier-profile"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.addEventListener("click", () => populateAndOpenDailyDashboard());
  });
  document.getElementById("btn-close-daily-x").addEventListener("click", () => closeDailyDashboard());
  document.getElementById("btn-close-daily-dashboard").addEventListener("click", () => closeDailyDashboard());
  const dailyModal = document.getElementById("daily-dashboard-modal");
  dailyModal.addEventListener("click", (e) => {
    if (e.target === dailyModal) closeDailyDashboard();
  });

  // 오늘의 학습 창의 추천 버튼: 추천 내용에 따라 여는 창이 달라진다
  document.getElementById("w-unfinished").addEventListener("click", () => {
    populateAndOpenDailyDashboard();
    setTimeout(() => { const s = document.getElementById("daily-unfinished-section"), b = document.getElementById("daily-modal-body"); if (s && b) b.scrollTo({ top: s.offsetTop - b.offsetTop - 8, behavior: "smooth" }); }, 150);
  });
  document.getElementById("btn-start-daily-rec").addEventListener("click", () => {
    closeDailyDashboard();
    openPane(STATE.recommendedTab || "tab-nav-daily");
  });
  document.getElementById("btn-start-daily-game").addEventListener("click", () => {
    closeDailyDashboard();
    if (STATE.recommendedProject) openTarget({ kind: "project", id: STATE.recommendedProject });
    else openPane("tab-nav-project");
  });

  document.getElementById("btn-modal-close").addEventListener("click", () => {
    document.getElementById("celebrate-modal").classList.remove("open");
  });

  const btnRefreshNotes = document.getElementById("btn-refresh-notes");
  if (btnRefreshNotes) btnRefreshNotes.addEventListener("click", () => loadWrongNotes());
}

/* ========================================================
   3. USER PROFILE & GAMIFICATION
   ======================================================== */
async function loadUserProfile() {
  try {
    const user = await api("/api/user/me");
    STATE.user = user;
    renderUserWidget(user);
    return true;
  } catch (err) {
    console.error("Failed to load user profile", err);
    return false;
  }
}

function levelProgressPct(user) {
  // 현재 레벨 구간 안에서의 진행률 (예: 100~300 구간에서 150이면 25%)
  if (!user.next_level_exp) return 100;
  const start = user.curr_level_exp || 0;
  const span = user.next_level_exp - start;
  return Math.max(0, Math.min(100, Math.round(((user.exp - start) / span) * 100)));
}

function renderUserWidget(user) {
  if (!user || !user.nickname) return;
  document.getElementById("user-nickname-display").textContent =
    user.title ? `${user.title.emoji} ${user.nickname}` : user.nickname;
  document.getElementById("user-nickname-display").title = user.title ? `호칭: ${user.title.name}` : "";
  document.getElementById("streak-count-display").textContent = `${user.streak || 0}일 연속`;
  // tier_name에 이미 "(Lv.N)"이 포함되어 있으므로 레벨을 다시 붙이지 않는다
  document.getElementById("user-tier-name").textContent = user.tier_name || "새싹 탐험가 (Lv.1)";
  document.getElementById("user-exp-fill").style.width = `${levelProgressPct(user)}%`;
  const expBar = document.querySelector("#user-tier-profile .exp-bar-container");
  if (expBar) {
    expBar.title = user.next_level_exp
      ? `EXP ${user.exp} / ${user.next_level_exp} (다음 레벨까지 ${user.next_level_exp - user.exp})`
      : `EXP ${user.exp} (최고 레벨 달성!)`;
  }
  document.getElementById("btn-admin-page").style.display = user.is_admin ? "" : "none";
  renderAvatar(document.getElementById("header-avatar-btn"), user);
  // 바탕화면 '내 계정' 줄: 닉네임 · 급수 · 내 수준
  const accName = document.getElementById("w-account-name");
  if (accName) {
    accName.textContent = user.title ? `${user.title.emoji} ${user.nickname}` : user.nickname;
    const lv = { 1: "하", 2: "중", 3: "상" }[user.skill_level];
    document.getElementById("w-account-tier").textContent = `${user.tier_name || "새싹 탐험가 (Lv.1)"}${lv ? ` · 수준 ${lv}` : ""}`;
    renderAvatar(document.getElementById("w-account-avatar"), user);
  }

  const roomDot = document.getElementById("room-alert-dot");
  if (roomDot) {
    const hasTodo = !user.attended_today || (user.quest_done && !user.quest_claimed);
    roomDot.style.display = hasTodo ? "inline-block" : "none";
  }
}

/* ========================================================
   AVATAR / TOASTS / REWARD ANNOUNCEMENTS
   ======================================================== */

// 사진이 없으면 귀여운 픽셀 고양이 '깡냥이' (사용자마다 색이 정해져 리그 목록에서도 구분돼요)
const BUDDY_LABELS = { cheese: "치즈", lemon: "레몬", peach: "복숭아", sky: "하늘", mint: "민트" };

function buddyFor(user) {
  const names = (window.CcleCcleUI && CcleCcleUI.buddyNames) || ["buddy_cheese"];
  // 사용자가 고른 색이 있으면 그 색, 없으면 계정마다 정해진 색
  if (user.buddy_color && names.includes(`buddy_${user.buddy_color}`)) return `buddy_${user.buddy_color}`;
  const key = String(user.id || user.nickname || "");
  let h = 0;
  for (const ch of key) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return names[h % names.length];
}

function renderAvatar(el, user) {
  if (!el || !user) return;
  el.className = el.className.replace(/\bavatar-bg-\S+/g, "").trim();
  el.classList.add("avatar");
  el.classList.toggle("avatar-has-photo", !!user.avatar_url);
  el.innerHTML = "";

  if (user.avatar_url) {
    const img = document.createElement("img");
    img.className = "avatar-photo";
    img.src = user.avatar_url;
    img.alt = `${user.nickname} 프로필 사진`;
    el.appendChild(img);
    return;
  }
  const name = buddyFor(user);
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "avatar-buddy");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `${user.nickname || ""} 기본 캐릭터 깡냥이`);
  svg.dataset.px = name;
  el.appendChild(svg);
  el.dataset.buddy = name.replace("buddy_", "");
  if (window.CcleCcleUI && CcleCcleUI.drawPixels) CcleCcleUI.drawPixels(svg, name);
}

// 알림은 두 갈래로 나눈다.
// - showToast: 학습 중 상호작용 안내(저장 완료, 입력 확인, 오류 등) → 깡교수님 말풍선
//   (깡교수님이 화면에 없으면 오른쪽 아래 알림으로)
// - noticeToast: 설정 변경 · 보상 · 호칭 같은 시스템 알림 → 오른쪽 아래(작업 표시줄 위) 알림
function showToast(html, type = "success", durationMs = 3800) {
  if (coachSay(html, type, durationMs)) return;
  noticeToast(html, type, durationMs);
}

// 깡교수님이 지금 화면에 보이는가 (휴대폰에서는 창이 화면을 다 덮어 가려지므로 창이 열려 있으면 '아니오')
function coachVisible() {
  const coach = document.getElementById("desk-coach");
  if (!coach || !window.CcleCcleUI || !CcleCcleUI.showCoachBubble) return false;
  const r = coach.getBoundingClientRect();
  if (!r.width || !r.height || getComputedStyle(coach).visibility === "hidden") return false;
  if (window.matchMedia("(max-width: 700px)").matches && document.querySelector(".app-window.open:not(.minimized)")) return false;
  if (document.querySelector(".modal-overlay.open")) return false;
  return true;
}

// 깡교수님이 말풍선으로 묻고 [예/아니요]를 받는다 → Promise<boolean>
// 깡교수님이 안 보이면 화면 안 확인창(kkConfirm)으로 대신 묻는다
function coachAsk(html, { yes = "네", no = "아니요", title = "깡교수님" } = {}) {
  if (!coachVisible()) {
    const text = String(html).replace(/<br\s*\/?>/g, " ").replace(/<[^>]+>/g, "");
    return kkConfirm(text, { title, yes, no, danger: true });
  }
  return new Promise((resolve) => {
    const id = `coach-ask-${Date.now()}`;
    CcleCcleUI.showCoachBubble(`<span class="coach-ask" id="${id}">${html}
      <span class="coach-ask-btns"><button type="button" class="btn btn-secondary btn-sm" data-ask="no">${escapeHtml(no)}</button>
      <button type="button" class="btn btn-danger btn-sm" data-ask="yes">${escapeHtml(yes)}</button></span></span>`, 0, "ask");
    const bubble = document.getElementById("desk-coach-bubble");
    let done = false;
    const finish = (v) => {
      if (done) return;
      done = true;
      obs.disconnect();
      bubble.removeEventListener("click", onClick, true);
      bubble.removeEventListener("pointerdown", onDown, true);
      resolve(v);
    };
    // 말풍선은 끌어서 옮길 수 있어 누르는 순간 포인터를 잡아간다 → click 대상이 말풍선이 되므로 누른 버튼을 기억해 둔다
    let pressed = null;
    const onDown = (e) => { pressed = e.target.closest("[data-ask]"); };
    const onClick = (e) => {
      const b = e.target.closest("[data-ask]") || pressed;
      pressed = null;
      if (!b) return;
      e.stopPropagation();
      finish(b.dataset.ask === "yes");
      CcleCcleUI.hideCoachBubble();
    };
    bubble.addEventListener("pointerdown", onDown, true);
    bubble.addEventListener("click", onClick, true);
    // 말풍선이 닫히거나 다른 말로 바뀌면 '아니요'로 본다
    const obs = new MutationObserver(() => { if (bubble.hidden || !document.getElementById(id)) finish(false); });
    obs.observe(bubble, { attributes: true, attributeFilter: ["hidden"], childList: true, subtree: true });
    const first = bubble.querySelector('[data-ask="no"]');
    if (first) first.focus();
  });
}

function coachSay(html, type, durationMs) {
  if (!coachVisible()) return false;
  // 읽을 시간: 글자 수에 맞춰 3.5~7초
  const len = String(html).replace(/<[^>]+>/g, "").length;
  const ms = Math.min(7000, Math.max(3500, durationMs || 0, len * 90));
  CcleCcleUI.showCoachBubble(`<span class="coach-say say-${type}">${html}</span>`, ms, "say");
  return true;
}

function noticeToast(html, type = "success", durationMs = 3800) {
  const stack = document.getElementById("toast-stack");
  if (!stack) return;
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.innerHTML = html;
  stack.appendChild(toast);
  setTimeout(() => {
    toast.classList.add("hide");
    setTimeout(() => toast.remove(), 400);
  }, durationMs);
}

function formatRewards(rewards) {
  if (!rewards) return "";
  const parts = [];
  if (rewards.exp) parts.push(`+${rewards.exp} EXP`);
  if (rewards.streak_freeze) parts.push(`출석 방어권 +${rewards.streak_freeze}`);
  return parts.join(" · ");
}

// 서버 응답(rewards / new_badges / user)을 받아 상단 위젯 갱신 + 알림 표시
function applyRewardResponse(res, title) {
  if (!res) return;
  const prevLevel = STATE.user ? STATE.user.level : null;
  if (res.user) {
    STATE.user = res.user;
    renderUserWidget(res.user);
  }
  const rewardText = formatRewards(res.rewards);
  if (title || rewardText) {
    noticeToast(`<strong>${escapeHtml(title || "보상 획득!")}</strong>${rewardText ? `<br>${rewardText}` : ""}`, "success");
  }
  (res.new_badges || []).forEach(b => {
    noticeToast(`<span class="toast-badge">${b.emoji}</span><strong>새 호칭 획득: ${escapeHtml(b.name)}</strong><br>${escapeHtml(b.desc)}<br>${formatRewards(b.reward)}`, "badge", 5000);
  });
  if (res.user && prevLevel && res.user.level > prevLevel) {
    noticeToast(`<strong>레벨 업!</strong><br>${escapeHtml(res.user.tier_name)} 달성! 이 기세로 다음 레벨까지 가봐요.`, "badge", 5500);
  }
  if (document.getElementById("pane-room").classList.contains("active")) {
    loadRoom();
  }
}

/* ========================================================
   TEXT FORMAT HELPERS
   ======================================================== */
function formatConceptGuide(guideText) {
  return guideText
    .replace(/```[a-z]*\n?([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\n/g, '<br>');
}

/* ========================================================
   CELEBRATION MODAL
   ======================================================== */
// desc는 HTML이므로 사용자 입력이 섞이면 반드시 escapeHtml 후 넘길 것
function showModal(title, desc, buttonText = "확인") {
  const modal = document.getElementById("celebrate-modal");
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-desc").innerHTML = desc;
  document.getElementById("btn-modal-close").textContent = buttonText;
  modal.classList.add("open");
}

/* ========================================================
   DAILY LEARNING & PROGRESS DASHBOARD
   ======================================================== */
// 바탕화면이 오늘의 학습을 보여주므로 접속할 때 자동으로 띄우지 않는다 (시작 버튼 · 작업 표시줄로만 연다)
function checkAndOpenDailyDashboard(force = false) {
  if (force) populateAndOpenDailyDashboard();
}

function populateAndOpenDailyDashboard() {
  const modal = document.getElementById("daily-dashboard-modal");
  if (!modal) return;

  const now = new Date();
  const options = { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' };
  document.getElementById("daily-modal-date-text").textContent = now.toLocaleDateString('ko-KR', options);

  const user = STATE.user || {};
  document.getElementById("daily-user-name").textContent = user.nickname || "코딩탐험가";
  document.getElementById("daily-streak-text").textContent = user.streak_done_today
    ? `${user.streak || 0}일 연속 학습 중!`
    : (user.streak ? `퀘스트를 모두 끝내면 ${user.streak + 1}일째 연속 학습일로 인정!` : "퀘스트를 모두 끝내면 연속 학습일 1일로 인정!");
  document.getElementById("daily-tier-val").textContent = user.tier_name || "새싹 탐험가 (Lv.1)";
  document.getElementById("daily-exp-val").textContent = user.next_level_exp
    ? `EXP: ${user.exp || 0} / ${user.next_level_exp}`
    : `EXP: ${user.exp || 0} (최고 레벨)`;

  loadQuestsInto("daily-quest-list");

  const wrongCount = (STATE.wrongNotes || []).filter(n => !n.is_resolved).length;
  document.getElementById("daily-wrong-count-val").textContent = `${wrongCount}개`;

  // 진행 현황과 추천은 최신 값으로 다시 불러와 채운다 (창은 먼저 띄움)
  loadHome().then(home => { if (home) { fillDailyRecommendations(home); renderUnfinished(home); } });
  modal.classList.add("open");
}

function fillDailyRecommendations(home) {
  // 오늘의 학습 진도 = 오늘의 퀘스트 3개(출석 · 하루 3제 완주 · 설계 채점) 중 끝낸 수. 모두 끝내면 연속 학습일 +1
  const qs = (home.quests && home.quests.quests) || [];
  const qDone = qs.filter(q => q.done).length;
  const pct = qs.length ? Math.round(qDone / qs.length * 100) : 0;
  document.getElementById("daily-progress-val").textContent = qs.length ? `${qDone} / ${qs.length} 완료 (${pct}%)` : "-";
  document.getElementById("daily-progress-bar-fill").style.width = `${pct}%`;
  document.getElementById("daily-progress-sub").textContent = qs.length
    ? (qDone === qs.length ? "오늘 할 일 끝! 연속 학습일이 1일 늘었어요." : `남은 것: ${qs.filter(q => !q.done).map(q => q.title.replace(/ 하기$|하기$/, "")).join(" · ")}`)
    : "";

  // 추천 1순위: 하루 3제 → 복습할 단어 → 알고리즘 모드
  const set = (id, text) => { document.getElementById(id).textContent = text; };
  if (!home.daily.completed) {
    STATE.recommendedTab = "tab-nav-daily";
    set("daily-rec-badge", "출근길 루틴");
    set("daily-rec-exp", "완주 +30 EXP");
    set("daily-rec-prob-title", `하루 3제 (${home.daily.answered} / ${home.daily.total})`);
    set("daily-rec-prob-desc", "단어 1 · 알고리즘/자료구조 1 · 설계 1. 5분이면 끝나요.");
    set("btn-start-daily-rec-label", "하루 3제 바로 풀기");
  } else if (home.vocab.due > 0) {
    STATE.recommendedTab = "tab-nav-vocab";
    set("daily-rec-badge", "오늘의 복습");
    set("daily-rec-exp", "외운 단어 +3 EXP");
    set("daily-rec-prob-title", `복습할 개념 단어 ${home.vocab.due}개`);
    set("daily-rec-prob-desc", "하루 3제 완주! 남는 시간엔 단어장 카드를 몇 장 넘겨볼까요?");
    set("btn-start-daily-rec-label", "개념 단어장 열기");
  } else {
    STATE.recommendedTab = home.algo.cleared < home.algo.total ? "tab-nav-algo" : "tab-nav-ds";
    set("daily-rec-badge", "실력 다지기");
    set("daily-rec-exp", "과제 첫 통과 +20 EXP~");
    set("daily-rec-prob-title", home.algo.cleared < home.algo.total ? "알고리즘 모드 이어가기" : "자료구조 모드 이어가기");
    set("daily-rec-prob-desc", "오늘 할 일은 모두 끝! 여유가 있다면 레슨 과제 하나에 도전해봐요.");
    set("btn-start-daily-rec-label", "레슨 열기");
  }

  // 추천 2순위: 하다 만 프로젝트 이어하기 → 새 프로젝트
  STATE.recommendedProject = home.projects.in_progress[0] || null;
  set("daily-rec2-title", STATE.recommendedProject ? "하던 프로젝트 이어서 하기" : "가상 프로젝트 만들기");
  set("daily-rec2-desc", STATE.recommendedProject
    ? "과제가 남아 있는 프로젝트가 있어요. 남은 과제를 끝내면 완성 보상을 받아요."
    : "완성된 프로그램의 큰 그림부터 보고, 필요한 개념을 거꾸로 채워가요.");
}

/* 하다 만 학습: 시작 리포트의 '이어서 하기' 목록 + 바탕화면 오늘의 학습 위젯의 한 줄 */
async function collectUnfinished(home) {
  const items = [];
  const user = STATE.user || {};
  const d = home && home.daily;
  if (d && !d.completed && d.answered > 0) {
    items.push({ icon: "", title: "하루 3제", sub: `${d.answered} / ${d.total} 풀었어요 · ${d.total - d.answered}문제 남음`, go: () => openPane("tab-nav-daily") });
  }
  if (user.placement_done === false && !user.skill_level) {
    items.push({ icon: "", title: "레벨 테스트", sub: "아직 보지 않았어요 · 약 3분이면 맞춤 난이도를 정해요", go: () => openPlacement(true) });
  }
  const safe = (p) => p.catch(() => null);
  const [projects, studio, cw] = await Promise.all([
    safe(api("/api/projects")),
    window.BackendFeatures ? safe(api("/api/studio/round")) : null,
    window.BackendFeatures ? safe(api("/api/coursework/current")) : null
  ]);
  (projects && projects.courses || []).filter(c => c.progress && !c.completed && c.progress.completed > 0).forEach(c => {
    items.push({ icon: "", title: `배정 프로젝트 · ${c.title}`, sub: `${c.progress.completed} / ${c.progress.total} 단계 · 다음 단계부터`,
      go: () => openTarget({ kind: "project", id: c.id }) });
  });
  const cur = projects && projects.current;
  if (cur && cur.steps_done && cur.steps_done.length && cur.next_step) {
    items.push({ title: `체험 프로젝트 · ${cur.title}`, sub: `${cur.steps_done.length} / 6 단계`, go: () => openTarget({ kind: "project", id: cur.id, step: cur.next_step }) });
  }
  (studio && studio.projects || []).filter(p => p.status === "active").forEach(p => {
    items.push({ icon: "", title: `AI 맞춤 프로젝트 · ${p.title}`, sub: `${p.completedSteps} / ${p.steps.length} 단계`,
      go: () => { LEARN.project = null; LEARN.projTab = "mine"; LEARN.mineLevel = 3; openPane("tab-nav-project"); } });
  });
  const a = cw && cw.assignment;
  if (a && a.status !== "graded") {
    items.push({ icon: "", title: `개념 연습 과제 · ${a.title}`, sub: a.status === "grading" ? "채점 중이에요" : a.status === "retryable" ? "채점하지 못했어요 · 다시 제출" : "아직 제출하지 않았어요",
      go: () => { LEARN.project = null; LEARN.projTab = "mine"; LEARN.mineLevel = 2; openPane("tab-nav-project"); } });
  }
  const again = APP_CONFIG.USE_MOCK ? vocabAgainIds().length : (home.vocab?.due || 0);
  if (again) {
    items.push({ icon: "", title: "개념 단어장 · 다시 볼 단어", sub: `다시보기로 모아 둔 단어 ${again}개`, go: () => { LEARN.vocabFilter = "again"; LEARN.vocabMode = "card"; LEARN.vocabIdx = 0; openPane("tab-nav-vocab"); } });
  }
  return items;
}

async function renderUnfinished(home) {
  const items = await collectUnfinished(home);
  STATE.unfinished = items;
  const box = document.getElementById("daily-unfinished-list");
  if (box) {
    box.innerHTML = items.length ? items.map((it, i) => `
      <button class="unfinished-item" type="button" data-uf="${i}">
        <span class="uf-text"><strong>${escapeHtml(it.title)}</strong><small>${escapeHtml(it.sub)}</small></span>
        <span class="uf-go">이어서 ▶</span>
      </button>`).join("") : '<div class="room-note">하다 만 학습이 없어요. 오늘의 추천부터 시작해봐요!</div>';
    box.querySelectorAll("[data-uf]").forEach(b => b.addEventListener("click", () => {
      closeDailyDashboard();
      items[Number(b.dataset.uf)].go();
    }));
  }
  const w = document.getElementById("w-unfinished");
  if (w) {
    w.hidden = !items.length;
    document.getElementById("w-unfinished-count").textContent = items.length;
  }
}

function closeDailyDashboard() {
  // 이 창은 시작 버튼으로만 열리므로 '오늘 하루 다시 열지 않기' 설정은 필요 없다
  const modal = document.getElementById("daily-dashboard-modal");
  if (modal) modal.classList.remove("open");
}

/* ========================================================
   7. WRONG NOTES (스마트 오답 노트)
   ======================================================== */
async function loadWrongNotes() {
  try {
    const notes = await api("/api/wrong-notes");
    STATE.wrongNotes = notes;

    const countBadge = document.getElementById("wrong-note-count");
    const unresolvedCount = notes.filter(n => !n.is_resolved).length;
    countBadge.textContent = unresolvedCount;

    renderWrongNotes();
  } catch (err) {
    console.error("Failed to load wrong notes", err);
  }
}

const NOTE_KIND = {
  quiz: { icon: "", label: "퀴즈" },
  task: { icon: "", label: "코드 과제" },
  design: { icon: "", label: "설계" }
};

function noteDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return isNaN(d) ? "" : `${d.getMonth() + 1}월 ${d.getDate()}일`;
}

// 오답 노트: 종류별로 걸러 보고, 카드를 펼치면 '내 답 vs 정답 · 왜 틀렸나 · 해설'이 정리되어 나온다
function renderWrongNotes() {
  const notes = STATE.wrongNotes || [];
  const container = document.getElementById("wrong-notes-container");
  const toolbar = document.getElementById("notes-toolbar");
  const count = (k) => notes.filter(n => (k === "all" || n.kind === k) && (!STATE.notesOpenOnly || !n.is_resolved)).length;

  toolbar.innerHTML = notes.length ? `
    <div class="stage-nav-bar">${[["all", "전체"], ["quiz", "퀴즈"], ["task", "코드 과제"], ["design", "설계"]].map(([k, label]) =>
      `<button class="stage-pill-btn ${STATE.notesKind === k ? "active" : ""}" type="button" data-kind="${k}">${label} <small>${count(k)}</small></button>`).join("")}</div>
    <label class="notes-open-only"><input type="checkbox" ${STATE.notesOpenOnly ? "checked" : ""}> 아직 해결 안 한 것만</label>` : "";
  toolbar.querySelectorAll("[data-kind]").forEach(b => b.addEventListener("click", () => { STATE.notesKind = b.dataset.kind; renderWrongNotes(); }));
  const openOnly = toolbar.querySelector("input");
  if (openOnly) openOnly.addEventListener("change", () => { STATE.notesOpenOnly = openOnly.checked; renderWrongNotes(); });

  container.innerHTML = "";
  if (notes.length === 0) {
    container.innerHTML = `
      <div class="notes-empty">
        <h3>현재 오답 노트가 비어 있어요.</h3>
        <p>퀴즈·코드 과제·설계에서 틀린 문제가 생기면 이곳에 자동으로 쌓이고, 왜 틀렸는지 설명과 함께 나만의 메모를 남길 수 있어요.</p>
      </div>`;
    return;
  }
  const shown = notes.filter(n => (STATE.notesKind === "all" || n.kind === STATE.notesKind) && (!STATE.notesOpenOnly || !n.is_resolved));
  if (!shown.length) {
    container.innerHTML = '<div class="notes-empty"><p>이 조건에 맞는 오답이 없어요.</p></div>';
    return;
  }

  shown.forEach((note, i) => {
    const kind = NOTE_KIND[note.kind] || { icon: "", label: "문제" };
    const card = document.createElement("details");
    card.className = `note-card note-${note.kind} ${note.is_resolved ? "resolved" : ""}`;
    // 해결 안 한 오답 중 위의 3개는 펼쳐서 보여준다
    card.open = !note.is_resolved && i < 3;
    card.innerHTML = `
      <summary class="note-summary">
        <span class="note-head">
          <span class="note-title">${escapeHtml(note.problem_title)}</span>
          <span class="note-meta">
            <span class="note-badge">${escapeHtml(note.concept_tag || "개념")}</span>
            <span>${kind.label}</span><span>시도 ${Number(note.attempt_count) || 1}회</span>
            ${noteDate(note.updated_at) ? `<span>${noteDate(note.updated_at)}</span>` : ""}
          </span>
        </span>
        <span class="note-status ${note.is_resolved ? "ok" : ""}">${note.is_resolved ? "해결" : "복습 필요"}</span>
      </summary>
      <div class="note-body">
        ${renderNoteDetail(note)}
        <div class="note-memo">
          <label class="form-label">나만의 복습 메모</label>
          <textarea class="note-memo-area" maxlength="2000" placeholder="헷갈렸던 이유나 다음에 기억할 한 줄을 적어보세요.">${escapeHtml(note.memo || "")}</textarea>
        </div>
        <div class="note-actions">
          <button class="btn btn-secondary btn-save-memo" type="button">메모 저장</button>
          ${addWordButton(`오답 노트 · ${note.problem_title}`)}
          <span class="spacer"></span>
          ${note.open ? '<button class="btn btn-run btn-solve-again" type="button">다시 풀기 ▶</button>' : ""}
        </div>
      </div>`;

    const memoTextarea = card.querySelector(".note-memo-area");
    const btnSave = card.querySelector(".btn-save-memo");
    btnSave.addEventListener("click", async () => {
      try {
        await api(`/api/wrong-notes/${note.id}/memo`, { method: "POST", body: { memo: memoTextarea.value } });
        note.memo = memoTextarea.value;
        btnSave.textContent = "저장 완료!";
      } catch (err) {
        btnSave.textContent = "저장 실패";
        showToast(escapeHtml(err.message), "error");
      }
      setTimeout(() => { btnSave.textContent = "메모 저장"; }, 1500);
    });
    const btnSolve = card.querySelector(".btn-solve-again");
    if (btnSolve) btnSolve.addEventListener("click", () => openTarget(note.open));
    if (typeof bindAddWord === "function") bindAddWord(card);
    card.querySelectorAll("[data-concept-open]").forEach(btn => btn.addEventListener("click", () => {
      try { openTarget(JSON.parse(btn.dataset.conceptOpen)); } catch (e) { /* 무시 */ }
    }));
    container.appendChild(card);
  });
}

function answerCompare(picked, answer) {
  return `<div class="ans-compare">
    <div class="ans-row mine"><span class="ans-tag">✗ 내 답</span><span>${escapeHtml(picked)}</span></div>
    <div class="ans-row right"><span class="ans-tag">✓ 정답</span><span>${escapeHtml(answer)}</span></div>
  </div>`;
}

function renderNoteDetail(note) {
  const d = note.detail;
  if (!d) {
    // 예전에 저장된 오답: 저장된 글을 그대로 보여준다
    return `<pre class="note-code-preview">${escapeHtml(note.failed_code)}</pre>`;
  }
  if (d.kind === "project") {
    // 실제 백엔드 프로젝트 퀴즈의 오답: 백엔드는 정답을 알려주지 않으므로 내 답 · 힌트 · 개념을 보여준다
    return `
      <div class="note-q">${escapeHtml(d.question)}</div>
      <div class="ans-compare"><div class="ans-row mine"><span class="ans-tag">✗ 내 답</span><span>${escapeHtml(d.picked)}</span></div></div>
      ${d.recovered ? '<div class="room-note">이후에 같은 문제를 맞혔어요.</div>' : ""}
      <div class="note-why"><strong>힌트</strong><p>${fmt(d.hint || "")}</p></div>
      <div class="note-explain"><strong>개념 · ${escapeHtml(d.concept || "")}</strong><p>${fmt(d.definition || "")}</p></div>`;
  }
  if (d.kind === "quiz") {
    return `
      <div class="note-q">${escapeHtml(d.question)}</div>
      ${d.code ? `<pre class="note-code-preview">${escapeHtml(d.code)}</pre>` : ""}
      ${answerCompare(d.picked, d.answer)}
      ${d.wrong_why ? `<div class="note-why"><strong>왜 틀렸을까?</strong><p>${escapeHtml(d.wrong_why)}</p></div>` : ""}
      <div class="note-explain"><strong>해설</strong><p>${fmt(d.why)}</p></div>`;
  }
  if (d.kind === "task") {
    return `
      <div class="note-q">${fmt((d.task_desc || "").split("\n")[0])}</div>
      <div class="note-why"><strong>왜 틀렸을까?</strong><p>${escapeHtml(d.why || d.message)}</p></div>
      ${d.failed && d.failed.length ? `<table class="note-tests"><thead><tr><th>테스트</th><th>기대값</th><th>내 결과</th></tr></thead><tbody>
        ${d.failed.map(f => `<tr><td><code>${escapeHtml(f.call)}</code></td><td><code>${escapeHtml(f.expected)}</code></td><td class="bad"><code>${escapeHtml(f.got)}</code></td></tr>`).join("")}
      </tbody></table>` : ""}
      ${d.hidden_failed ? `<div class="room-note">🔒 숨은 테스트 ${d.hidden_failed}개도 틀렸어요. 빈 입력·값이 하나뿐인 경우를 점검해보세요.</div>` : ""}
      <details class="note-mycode"><summary>내가 낸 코드 보기${d.line ? ` (${Number(d.line)}번째 줄 확인)` : ""}</summary>
        <pre class="note-code-preview">${escapeHtml(note.failed_code)}</pre></details>`;
  }
  if (d.kind === "design") {
    return `
      <div class="note-q">점수 ${Number(d.score)} / ${Number(d.total)} · 80% 이상이면 합격</div>
      ${d.items.map(it => `
        <div class="note-design-item">
          <div class="note-design-main">
            <div class="note-q">${escapeHtml(it.question)}</div>
            ${answerCompare(it.picked, it.answer)}
            ${it.wrong_why ? `<div class="note-why"><strong>왜 틀렸을까?</strong><p>${escapeHtml(it.wrong_why)}</p></div>` : ""}
            <div class="note-explain"><strong>해설</strong><p>${fmt(it.why)}</p></div>
          </div>
          ${it.concept && typeof conceptCard === "function" ? conceptCard(it.concept) : ""}
        </div>`).join("")}
      ${d.flow ? `
        <div class="note-design-item">
          <div class="note-design-main">
            <div class="note-q">흐름도 순서</div>
            <div class="flow-compare">
              <div><strong>✗ 내 순서</strong><ol>${d.flow.mine.map((t, i) => `<li class="${t === d.flow.correct[i] ? "same" : "diff"}">${escapeHtml(t)}</li>`).join("")}</ol></div>
              <div><strong>✓ 정답 순서</strong><ol>${d.flow.correct.map(t => `<li>${escapeHtml(t)}</li>`).join("")}</ol></div>
            </div>
          </div>
          ${d.flow.concept && typeof conceptCard === "function" ? conceptCard(d.flow.concept) : ""}
        </div>` : ""}
      ${d.takeaway ? `<div class="note-explain"><strong>이번 설계의 핵심</strong><p>${escapeHtml(d.takeaway)}</p></div>` : ""}`;
  }
  return `<pre class="note-code-preview">${escapeHtml(note.failed_code)}</pre>`;
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// 이스케이프한 뒤 **굵게**, `코드`, 줄바꿈만 서식으로 바꿔준다 (서버/사용자 텍스트를 안전하게 표시)
function fmt(text) {
  return formatConceptGuide(escapeHtml(text));
}

// 텍스트 영역에서 Tab 키로 4칸 들여쓰기
function attachTabIndent(textarea) {
  textarea.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    e.preventDefault();
    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    textarea.value = textarea.value.substring(0, start) + "    " + textarea.value.substring(end);
    textarea.selectionStart = textarea.selectionEnd = start + 4;
  });
}

/* ========================================================
   10. PROFILE (닉네임 · 프로필 사진 · 비밀번호 · 로그아웃)
   ======================================================== */
function setupProfileUI() {
  const modal = document.getElementById("profile-modal");
  const errorEl = document.getElementById("profile-error");
  const showError = (msg) => { errorEl.textContent = msg || ""; };

  document.getElementById("header-avatar-btn").addEventListener("click", (e) => {
    e.stopPropagation(); // 상위 tier-profile 클릭(오늘의 학습)과 분리
    openProfileModal();
  });
  document.getElementById("btn-close-profile").addEventListener("click", () => modal.classList.remove("open"));
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.remove("open"); });

  // 정보 변경은 별도 창
  const account = document.getElementById("account-modal");
  const accountErr = document.getElementById("account-error");
  const showAccountError = (msg) => { accountErr.textContent = msg || ""; };
  const closeAccount = () => account.classList.remove("open");
  document.getElementById("btn-open-account").addEventListener("click", () => { modal.classList.remove("open"); openAccountModal(); });
  document.getElementById("btn-close-account").addEventListener("click", closeAccount);
  document.getElementById("btn-account-back").addEventListener("click", () => { closeAccount(); openProfileModal(); });
  const editInterest = document.getElementById("btn-profile-interest");
  editInterest.addEventListener("click", () => {
    closeAccount();
    openInterestPicker({
      onDone: () => {
        // 작성 중인 닉네임과 비밀번호를 유지한 채 돌아온다.
        account.classList.add("open");
        editInterest.focus();
      }
    });
  });
  account.addEventListener("click", (e) => { if (e.target === account) closeAccount(); });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    [modal, account].forEach(m => m.classList.remove("open"));
  });

  document.getElementById("profile-nickname-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    showAccountError("");
    try {
      const user = await api("/api/user/profile", {
        method: "POST",
        body: { nickname: document.getElementById("profile-nickname-input").value.trim() }
      });
      STATE.user = user;
      renderUserWidget(user);
      refreshProfilePreview();
      noticeToast("닉네임을 바꿨어요!", "success");
      if (document.getElementById("pane-room").classList.contains("active")) loadRoom();
    } catch (err) {
      showAccountError(err.message);
    }
  });

  document.getElementById("profile-password-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    showAccountError("");
    if (document.getElementById("profile-new-pw").value !== document.getElementById("profile-new-pw2").value) {
      showAccountError("새 비밀번호가 서로 달라요. 다시 확인해주세요.");
      return;
    }
    try {
      await api("/api/user/password", {
        method: "POST",
        body: {
          current_password: document.getElementById("profile-current-pw").value,
          new_password: document.getElementById("profile-new-pw").value
        }
      });
      e.target.reset();
      noticeToast("비밀번호를 바꿨어요.", "success");
    } catch (err) {
      showAccountError(err.message);
    }
  });

  const logout = async () => {
    try { await api("/api/auth/logout", { method: "POST" }); } catch (err) { /* 이미 만료된 토큰이어도 로그아웃 진행 */ }
    setToken(null);
    location.reload();
  };
  document.getElementById("btn-logout").addEventListener("click", logout);
  // 바탕화면 '내 계정' 줄에서도 바로 프로필 · 로그아웃
  document.getElementById("w-btn-profile").addEventListener("click", () => openProfileModal());
  // 브라우저 기본 확인창(confirm)은 환경에 따라 보이지 않을 수 있어 화면 안 확인창을 쓴다
  document.getElementById("w-btn-logout").addEventListener("click", () => openLogoutConfirm(logout));
}

function refreshProfilePreview() {
  renderAvatar(document.getElementById("profile-avatar-preview"), STATE.user);
  renderBuddyPicker(document.getElementById("profile-buddy-picker"));
}

// 깡냥이 색 고르기: 5가지 색 고양이 중에서 직접 선택 (프로필 설정 · 마이 룸 공용)
function renderBuddyPicker(box) {
  if (!box || !STATE.user) return;
  const current = buddyFor(STATE.user).replace("buddy_", "");
  box.innerHTML = Object.entries(BUDDY_LABELS).map(([key, label]) => `
    <button class="buddy-swatch ${key === current ? "active" : ""}" type="button" data-buddy-pick="${key}"
      aria-pressed="${key === current}" title="${label} 깡냥이">
      <span class="avatar avatar-sm" data-buddy="${key}"><svg class="avatar-buddy" data-px="buddy_${key}" aria-hidden="true"></svg></span>
      <small>${label}</small>
    </button>`).join("");
  if (window.CcleCcleUI) CcleCcleUI.drawAllPixels(box);
  box.querySelectorAll("[data-buddy-pick]").forEach(btn => btn.addEventListener("click", async () => {
    try {
      const user = await api("/api/user/buddy", { method: "POST", body: { color: btn.dataset.buddyPick } });
      STATE.user = user;
      if (STATE.room) STATE.room.user = user;
      renderUserWidget(user);
      refreshProfilePreview();
      renderAvatar(document.getElementById("room-avatar-preview"), user);
      renderBuddyPicker(document.getElementById("room-buddy-picker"));
      noticeToast(`${BUDDY_LABELS[btn.dataset.buddyPick]} 깡냥이로 바꿨어요!${user.avatar_url ? " (프로필 사진을 지우면 보여요)" : ""}`, "success", 2500);
    } catch (err) {
      showToast(escapeHtml(err.message), "error");
    }
  }));
}

function openProfileModal() {
  const user = STATE.user;
  if (!user) return;
  document.getElementById("profile-error").textContent = "";
  refreshProfilePreview();
  renderProfileTier();
  document.getElementById("profile-modal").classList.add("open");
}

// 프로필 설정: 사진 바꾸기 자리에 등급 별칭(새싹 탐험가 등) · 레벨 · 다음 레벨까지 EXP · 호칭
function renderProfileTier() {
  const box = document.getElementById("profile-tier");
  const user = STATE.user;
  if (!box || !user) return;
  const raw = user.tier_name || "새싹 탐험가 (Lv.1)";
  const name = raw.replace(/\s*\(Lv\.\d+\)\s*$/, "");
  const lv = user.level || Number((raw.match(/Lv\.(\d+)/) || [])[1]) || 1;
  const cur = user.curr_level_exp || 0;
  const next = user.next_level_exp;
  const exp = user.exp || 0;
  const pct = next ? Math.max(0, Math.min(100, Math.round(((exp - cur) / Math.max(1, next - cur)) * 100))) : 100;
  box.innerHTML = `
    <small class="profile-tier-label">내 등급</small>
    <strong class="profile-tier-name">${escapeHtml(name)}</strong>
    <span class="profile-tier-lv">Lv.${lv}${user.title ? ` · ${escapeHtml(user.title.emoji || "")} ${escapeHtml(user.title.name)}` : ""}</span>
    <div class="profile-tier-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></div>
    <small class="text-dim">${next ? `다음 레벨까지 ${Math.max(0, next - exp)} EXP` : "최고 레벨이에요!"}</small>`;
}

function openAccountModal() {
  const user = STATE.user;
  if (!user) return;
  document.getElementById("profile-nickname-input").value = user.nickname;
  document.getElementById("profile-interest-summary").innerHTML = interestSummaryHtml(user);
  document.getElementById("profile-username-hint").textContent = `로그인 아이디: ${user.username} (아이디는 바뀌지 않고, 닉네임은 언제든 바꿀 수 있어요)`;
  document.getElementById("profile-title-hint").textContent = user.title
    ? `현재 호칭: ${user.title.emoji} ${user.title.name} (마이 룸 > 호칭에서 바꿀 수 있어요)`
    : "호칭을 얻으면 마이 룸 > 호칭에서 닉네임 옆에 달 수 있어요.";
  document.getElementById("profile-password-form").reset();
  document.getElementById("account-error").textContent = "";
  document.getElementById("account-modal").classList.add("open");
}


/* ========================================================
   11. MY ROOM (출석 · 퀘스트 · 아바타 · 텃밭 · 리그)
   ======================================================== */
function setupRoomUI() {
  document.getElementById("btn-claim-chest").addEventListener("click", () => claimQuestChest());
  document.getElementById("btn-room-edit-profile").addEventListener("click", () => openProfileModal());
}

// 급수: 레벨 테스트 결과(하/중/상) 기준
const GRADE_LABELS = { 0: "레벨 테스트 전", 1: "초급 (3급)", 2: "중급 (2급)", 3: "고급 (1급)" };

async function loadRoom() {
  try {
    STATE.room = await api("/api/room");
    STATE.user = STATE.room.user;
    renderUserWidget(STATE.user);
    renderRoom();
    loadLeague();
  } catch (err) {
    console.error("Failed to load room", err);
  }
}

function renderRoom() {
  const { user, quests } = STATE.room;
  if (typeof renderLevelBox === "function") renderLevelBox(document.getElementById("room-level"));
  renderAvatar(document.getElementById("room-avatar-preview"), user);
  document.getElementById("room-nickname").textContent =
    user.title ? `${user.title.emoji} ${user.title.name} · ${user.nickname}` : user.nickname;
  document.getElementById("room-tier").textContent = user.next_level_exp
    ? `${user.tier_name} · EXP ${user.exp}/${user.next_level_exp}`
    : `${user.tier_name} · EXP ${user.exp}`;
  document.getElementById("room-streak").textContent = user.streak;
  document.getElementById("room-freezes").textContent = user.streak_freezes || 0;
  renderFreezeSlots(user.streak_freezes || 0);
  document.getElementById("room-stat-attend").textContent = `${user.total_attendance || 0}일`;
  document.getElementById("room-stat-streak").textContent = `${user.streak || 0}일`;
  document.getElementById("room-stat-grade").textContent = GRADE_LABELS[user.skill_level || 0] || "-";

  renderBuddyPicker(document.getElementById("room-buddy-picker"));

  // 이번 주 출석: 접속한 날 기준이 아니라 일요일부터 토요일까지 고정으로 보여준다
  const dots = document.getElementById("room-week-dots");
  dots.innerHTML = "";
  const dayNames = ["일", "월", "화", "수", "목", "금", "토"];
  // 오늘이 들어 있는 이번 주(일~토)를 오늘 날짜로 직접 만들고, 출석 기록은 날짜로 맞춘다
  // (서버 · 임시 데이터의 week_attendance 가 다른 주를 가리켜도 요일이 어긋나지 않게)
  const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const now = new Date();
  const todayStr = ymd(now);
  const attended = new Set((user.week_attendance || []).filter(d => d.attended).map(d => d.date));
  if (user.attended_today) attended.add(todayStr);
  const week = Array.from({ length: 7 }, (_, i) => {
    const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() - now.getDay() + i);
    const date = ymd(d);
    return { date, attended: attended.has(date), is_today: date === todayStr, future: date > todayStr };
  });
  week.forEach((d, i) => {
    const dot = document.createElement("div");
    dot.className = `week-dot ${d.attended ? "on" : ""} ${d.is_today ? "today" : ""} ${d.future ? "future" : ""} ${i === 0 ? "sun" : i === 6 ? "sat" : ""}`;
    dot.title = `${d.date}${d.attended ? " 출석" : d.future ? "" : " 결석"}`;
    dot.innerHTML = `<span>${d.attended ? FLAME_SVG : d.future ? "" : "·"}</span><small>${dayNames[i]}</small><em>${Number(d.date.slice(8))}</em>`;
    dots.appendChild(dot);
  });

  renderQuestList(document.getElementById("room-quest-list"), quests);
  const chestBtn = document.getElementById("btn-claim-chest");
  chestBtn.disabled = !quests.all_done || quests.claimed;
  chestBtn.textContent = quests.claimed ? "오늘 상자를 열었어요" : (quests.all_done ? "보상 상자 열기!" : "퀘스트를 모두 완료하면 열 수 있어요");

  renderBadges();
}

function renderQuestList(el, quests) {
  if (!el || !quests) return;
  el.innerHTML = "";
  quests.quests.forEach(q => {
    const row = document.createElement("div");
    row.className = `quest-row ${q.done ? "done" : ""}`;
    const pct = Math.round((q.progress / q.target) * 100);
    row.innerHTML = `
      <span class="quest-check ${q.done ? "on" : ""}">${q.done ? "✓" : ""}</span>
      <div class="quest-body">
        <div class="quest-title">${escapeHtml(q.title)}</div>
        <div class="quest-bar"><div class="quest-bar-fill" style="width:${pct}%"></div></div>
      </div>
      <span class="quest-count">${q.progress}/${q.target}</span>
    `;
    el.appendChild(row);
  });
  const r = quests.chest_reward;
  const footer = document.createElement("div");
  footer.className = "quest-footer";
  footer.textContent = quests.claimed
    ? "오늘의 보상 상자를 이미 열었어요."
    : `모두 완료하면 보상 상자 +${r.exp} EXP · 연속 학습일 +1`;
  el.appendChild(footer);
}

async function loadQuestsInto(listId) {
  try {
    renderQuestList(document.getElementById(listId), await api("/api/quests"));
  } catch (err) {
    console.error("Failed to load quests", err);
  }
}

// 학습 응답에 출석 인정(attendance)이 붙어 오면 알려주고 화면을 갱신한다 (출석은 학습으로만 인정)
window.addEventListener("kkang:api", (e) => {
  const { data } = e.detail || {};
  const att = data && data.attendance;
  if (!att) return;
  if (data.user) { STATE.user = data.user; renderUserWidget(data.user); }
  // 방어권은 그날 첫 문제를 맞혔을 때만 알린다
  const firstCorrect = data.correct === true || data.passed === true;
  const rw = { ...(att.rewards || {}), ...(firstCorrect ? {} : { streak_freeze: 0 }) };
  noticeToast(`<strong>${escapeHtml(att.message)}</strong>${formatRewards(rw) ? `<br>${formatRewards(rw)}` : ""}`, "badge", 5000);
  (att.new_badges || []).forEach(b => noticeToast(`<span class="toast-badge">${b.emoji}</span><strong>새 호칭 획득: ${escapeHtml(b.name)}</strong>`, "badge", 5000));
  if (document.getElementById("pane-room").classList.contains("active")) loadRoom();
  if (document.getElementById("daily-dashboard-modal").classList.contains("open")) populateAndOpenDailyDashboard();
});

// 출석 방어권 아이템 아이콘 (픽셀 얼음 방패)
const FREEZE_ICON = `<svg class="px-shield" viewBox="0 0 10 11" width="26" height="28" aria-hidden="true" shape-rendering="crispEdges">
  <path fill="#14317a" d="M1 0h8v1h1v5h-1v2h-1v1h-1v1h-1v1h-2v-1h-1v-1h-1v-1h-1v-2h-1v-5h1z"/>
  <path fill="#3b82f6" d="M2 1h6v5h-1v2h-1v1h-2v-1h-1v-2h-1z"/>
  <path fill="#9fd8ff" d="M3 2h2v1h-1v3h1v1h-1v-1h-1z"/>
  <path fill="#ffffff" d="M3 2h1v2h-1z"/>
  <path fill="#ffd43b" d="M6 3h1v1h-1zM5 4h3v1h-3zM6 5h1v1h-1z"/></svg>`;
// 마이 룸: 보유한 방어권을 아이템 칸(최대 2칸)으로 보여준다
function renderFreezeSlots(n) {
  const box = document.getElementById("room-freeze-slots");
  if (!box) return;
  box.innerHTML = [0, 1].map(i => `<span class="freeze-slot ${i < n ? "on" : ""}">${FREEZE_ICON}</span>`).join("");
}

// 출석 방어권 보상: 하루 한 번, 그날 '첫 문제'를 맞혔을 때만 (첫 문제를 틀렸거나 두 번째 문제부터는 없음)
//   attendance(그날 첫 학습) + 정답(correct / passed === true) + rewards.streak_freeze > 0 일 때 아이템 획득 효과
window.addEventListener("kkang:api", (e) => {
  const data = e.detail && e.detail.data;
  const att = data && data.attendance;
  if (!att || !att.rewards || !(att.rewards.streak_freeze > 0)) return;
  if (!(data.correct === true || data.passed === true)) return;
  const owned = (data.user && data.user.streak_freezes) || ((STATE.user && STATE.user.streak_freezes) || 0);
  const fr = { streak_freezes: owned, max: 2 };
  if (STATE.user) STATE.user.streak_freezes = owned;
  setTimeout(() => {
    const pop = document.createElement("div");
    pop.className = "freeze-pop";
    pop.setAttribute("role", "status");
    pop.innerHTML = `<span class="freeze-pop-item">${FREEZE_ICON}<i class="freeze-spark s1"></i><i class="freeze-spark s2"></i><i class="freeze-spark s3"></i></span>
      <strong>출석 방어권 획득!</strong><small>보유 ${fr.streak_freezes} / ${fr.max}개 · 하루를 빠져도 연속 학습일을 지켜줘요</small>`;
    document.body.appendChild(pop);
    setTimeout(() => pop.remove(), 2600);
    const el = document.getElementById("room-freezes");
    if (el) el.textContent = fr.streak_freezes;
    renderFreezeSlots(fr.streak_freezes);
  }, 900);
});

// 오늘의 퀘스트를 모두 끝내 연속 학습일이 늘면(streak_update) 축하한다
window.addEventListener("kkang:api", (e) => {
  const { data } = e.detail || {};
  const up = data && data.streak_update;
  if (!up) return;
  if (data.user) { STATE.user = data.user; renderUserWidget(data.user); }
  // 출석 · 정답 알림 뒤에 보이도록 조금 늦게
  setTimeout(() => {
    noticeToast(`<strong>${escapeHtml(up.message)}</strong>`, "badge", 5000);
    if (up.streak > (up.previous_streak || 0) || up.streak === 1) celebrateStreak(up.streak);
  }, 600);
  if (document.getElementById("pane-room").classList.contains("active")) loadRoom();
});

// 출석한 날 · 연속 학습 축하창에 쓰는 픽셀 불꽃
const FLAME_SVG = `<svg class="px-flame" viewBox="0 0 8 10" width="16" height="20" aria-hidden="true" shape-rendering="crispEdges">
  <path fill="#e8590c" d="M3 0h1v1h1v1h1v1h1v2h1v3h-1v1h-1v1h-4v-1h-1v-1h-1v-3h1v-1h1v-2h1z"/>
  <path fill="#fab005" d="M3 4h1v1h1v1h1v2h-1v1h-2v-1h-1v-2h1z"/>
  <path fill="#fff3bf" d="M3 7h2v1h-2z"/></svg>`;

// 보상 상자를 열면: 오늘이 연속 학습일로 인정됐다는 축하창
function showStreakChestCelebration(n, exp) {
  document.querySelectorAll(".streak-pop").forEach(e => e.remove());
  const pop = document.createElement("div");
  pop.className = "streak-pop";
  pop.setAttribute("role", "dialog");
  pop.setAttribute("aria-modal", "true");
  pop.setAttribute("aria-labelledby", "streak-pop-title");
  pop.innerHTML = `
    <div class="streak-pop-card">
      <div class="streak-pop-flame">${FLAME_SVG}</div>
      <h3 id="streak-pop-title">${n}일 연속 학습!</h3>
      <p>오늘의 퀘스트를 모두 끝내서 오늘이 <strong>연속 학습일</strong>로 인정됐어요.</p>
      <p class="streak-pop-reward">보상 상자 +${exp} EXP</p>
      <p class="streak-pop-next">내일도 퀘스트를 모두 끝내면 <strong>${n + 1}일 연속</strong>이에요.</p>
      <button class="btn btn-submit" type="button" data-act="ok">좋아요</button>
    </div>`;
  const close = () => { pop.remove(); document.removeEventListener("keydown", onKey); };
  const onKey = (e) => { if (e.key === "Escape" || e.key === "Enter") close(); };
  pop.addEventListener("click", (e) => { if (e.target === pop || e.target.closest('[data-act="ok"]')) close(); });
  document.addEventListener("keydown", onKey);
  document.body.appendChild(pop);
  pop.querySelector('[data-act="ok"]').focus();
  if (window.CcleCcleUI && CcleCcleUI.fx) CcleCcleUI.fx.good(document.body, "보상 상자 개봉!", `${n}일 연속!`);
  if (window.KkangFace) setTimeout(() => KkangFace.react("wow", `${n}일 연속 학습! 축하해요`), 80);
}

// 연속 학습 축하: 화면 가운데 폭죽 + 'N일 연속!' + 깡교수님이 기뻐한다
function celebrateStreak(n) {
  if (window.CcleCcleUI && CcleCcleUI.fx) CcleCcleUI.fx.good(document.body, n >= 2 ? "오늘의 퀘스트 완료! 대단해요" : "오늘의 퀘스트 완료! 연속 학습일 인정", `${n}일 연속!`);
  // 정답 · 오답 표정(kkang-face.js)보다 뒤에 보여주려고 살짝 늦게
  setTimeout(() => { if (window.KkangFace) KkangFace.react("wow", n >= 2 ? `${n}일 연속 학습! 축하해요` : "연속 학습일 1일 인정! 내일도 퀘스트를 끝내봐요"); }, 80);
}

async function claimQuestChest() {
  try {
    const res = await api("/api/quests/claim", { method: "POST" });
    applyRewardResponse(res, null);
    const streak = (res.user && res.user.streak) || (STATE.user && STATE.user.streak) || 1;
    showStreakChestCelebration(streak, (res.rewards && res.rewards.exp) || 20);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

// 호칭: 획득한 호칭을 누르면 닉네임 옆에 달거나 뗄 수 있다
const HIDDEN_BADGES = new Set(["collector_8", "self_solver"]);

function renderBadges() {
  const { user, catalog } = STATE.room;
  const grid = document.getElementById("room-badge-grid");
  grid.innerHTML = "";
  // 호칭은 12개만 보여준다: 상점이 없어져 얻을 수 없는 '수집가', '첫 과제 통과'와 겹치는 '자력 해결사'는 뺀다
  const entries = Object.entries(catalog.badges).filter(([id]) => !HIDDEN_BADGES.has(id)).slice(0, 12);
  const ownedCount = entries.filter(([id]) => user.badges.includes(id)).length;
  document.getElementById("room-badge-count").textContent = `(${ownedCount}/${entries.length})`;
  entries.forEach(([id, b]) => {
    const owned = user.badges.includes(id);
    const worn = user.title && user.title.id === id;
    const el = document.createElement(owned ? "button" : "div");
    el.className = `badge-tile ${owned ? "owned" : "locked"} ${worn ? "worn" : ""}`;
    el.title = owned ? (worn ? "눌러서 호칭 떼기" : "눌러서 닉네임 옆에 달기") : `획득 조건: ${b.desc}`;
    el.innerHTML = `<span class="badge-emoji">${owned ? b.emoji : "🔒"}</span><span class="badge-name">${escapeHtml(b.name)}</span><small>${worn ? "장착 중" : escapeHtml(b.desc)}</small>`;
    if (owned) {
      el.type = "button";
      el.addEventListener("click", () => setTitle(worn ? "" : id));
    }
    grid.appendChild(el);
  });
}

async function setTitle(titleId) {
  try {
    const user = await api("/api/user/title", { method: "POST", body: { title_id: titleId } });
    STATE.user = user;
    STATE.room.user = user;
    renderUserWidget(user);
    renderRoom();
    noticeToast(titleId ? `호칭 [${escapeHtml(user.title.name)}]을(를) 달았어요!` : "호칭을 뗐어요.", "success", 2500);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function loadLeague() {
  const list = document.getElementById("room-league-list");
  try {
    const data = await api("/api/league");
    list.innerHTML = "";
    if (data.ranking.length === 0) {
      list.innerHTML = `<div class="room-note">이번 주에는 아직 아무도 EXP를 얻지 않았어요. 첫 번째 주인공이 되어보세요!</div>`;
      return;
    }
    const medals = ["", "", ""];
    data.ranking.forEach(r => {
      const row = document.createElement("div");
      row.className = `league-row ${r.is_me ? "me" : ""}`;
      row.innerHTML = `
        <span class="league-rank">${medals[r.rank - 1] || r.rank}</span>
        <span class="avatar avatar-xs"></span>
        <span class="league-name">${escapeHtml(r.nickname)}${r.is_me ? " (나)" : ""}</span>
        <span class="league-exp">${r.weekly_exp} EXP</span>
      `;
      renderAvatar(row.querySelector(".avatar"), r);
      list.appendChild(row);
    });
    if (data.me && data.me.rank > data.ranking.length) {
      const row = document.createElement("div");
      row.className = "league-row me";
      row.innerHTML = `<span class="league-rank">${data.me.rank}</span><span class="league-name">나</span><span class="league-exp">${data.me.weekly_exp} EXP</span>`;
      list.appendChild(row);
    }
  } catch (err) {
    list.textContent = "리그 정보를 불러오지 못했어요.";
  }
}


// 화면 안 확인창 (XP 스타일, 끄기 창과 같은 모양). 브라우저 기본 confirm 대신 쓴다 → Promise<boolean>
function kkConfirm(message, { title = "확인", yes = "확인", no = "취소", sub = "", danger = false } = {}) {
  return new Promise((resolve) => {
    let box = document.getElementById("kkang-confirm");
    if (!box) {
      box = document.createElement("div");
      box.id = "kkang-confirm";
      box.className = "kkang-shutdown";
      document.body.appendChild(box);
    }
    box.innerHTML = `
      <div class="kkang-off-dialog" role="dialog" aria-modal="true" aria-labelledby="kkang-confirm-title">
        <div class="kkang-off-head"><span id="kkang-confirm-title">${escapeHtml(title)}</span></div>
        <div class="kkang-off-body kkang-confirm-body"><p>${escapeHtml(message)}${sub ? `<br><small>${escapeHtml(sub)}</small>` : ""}</p></div>
        <div class="kkang-off-foot">
          <button type="button" class="btn btn-secondary" data-act="no">${escapeHtml(no)}</button>
          <button type="button" class="btn ${danger ? "btn-danger" : "btn-submit"}" data-act="yes">${escapeHtml(yes)}</button>
        </div>
      </div>`;
    box.hidden = false;
    const done = (v) => { box.hidden = true; document.removeEventListener("keydown", onKey); box.onclick = null; resolve(v); };
    const onKey = (e) => { if (e.key === "Escape") done(false); };
    document.addEventListener("keydown", onKey);
    box.onclick = (e) => { if (e.target === box) done(false); };
    box.querySelector('[data-act="no"]').addEventListener("click", () => done(false));
    box.querySelector('[data-act="yes"]').addEventListener("click", () => done(true));
    box.querySelector('[data-act="yes"]').focus();
  });
}

// 로그아웃 확인창
async function openLogoutConfirm(onYes) {
  if (await kkConfirm("로그아웃할까요?", { title: "로그아웃", yes: "로그아웃", sub: "학습 기록은 계정에 그대로 저장돼요." })) onYes();
}

// ── 보관함 삭제 · 보관 개수 제한 (백엔드 삭제 API가 없어서 브라우저에 계정별로 숨김 목록을 저장) ──
// 백엔드 요청: DELETE /api/studio/{id}, DELETE /api/projects/{id} (API_명세서.md '보관함 삭제')
const SHELF_MAX = 10;   // AI 맞춤 프로젝트 보관은 최대 10개 (넘으면 깡교수님이 가장 오래된 것을 지울지 묻는다)
function shelfHideKey() {
  const id = (STATE.user && (STATE.user.id || STATE.user.username)) || "guest";
  return `kk-shelf-hidden:${id}`;
}
function shelfHidden() {
  try { const v = JSON.parse(localStorage.getItem(shelfHideKey()) || "[]"); return Array.isArray(v) ? v : []; } catch { return []; }
}
function isShelfHidden(kind, id) { return shelfHidden().includes(`${kind}:${id}`); }
function hideFromShelf(kind, id) {
  const list = shelfHidden();
  const key = `${kind}:${id}`;
  if (!list.includes(key)) localStorage.setItem(shelfHideKey(), JSON.stringify([...list, key]));
}
async function confirmShelfDelete(title) {
  return kkConfirm(`'${title}'을(를) 보관함에서 삭제할까요?`, { title: "보관함에서 삭제", yes: "삭제", danger: true, sub: "삭제한 프로젝트는 다시 볼 수 없어요." });
}
