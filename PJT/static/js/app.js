// static/js/app.js - CcleCcle Core Vanilla Application Logic

const STATE = {
  user: null,
  curriculum: [],
  currentProblemId: "p1",
  currentProblem: null,
  attemptCount: 0,
  lastErrorInfo: null,
  wrongNotes: [],
  // 이미 힌트권으로 연 힌트 { "course:p1": [1, 2], "bug:bh_1": [1] }
  unlockedHints: {},
  autoAdvanceTimer: null,
  autoAdvanceInterval: null,

  // Game 1: RUR-PLE 씨봇 (CBot)
  pybotStages: [],
  currentPybotIdx: 0,
  pybotSimState: null,
  pybotIsRunning: false,
  pybotStepQueue: [],

  // Game 2: Flow Tracer
  tracerStages: [],
  currentTracerIdx: 0,
  tracerAnswered: false,

  // Game 3: Bug Hunter
  bugStages: [],
  currentBugStageIdx: 0,
  bugScore: 0,
  bugTimerInterval: null,
  bugTimeLeft: 10,

  // Game 4: Syntax Puzzle
  puzzleStages: [],
  currentPuzzleIdx: 0,

  // Mini-game clear progress { pybot: [...], tracer: [...], bug: [...], puzzle: [...] }
  gameProgress: {},

  // My Room
  room: null,
  shopCategory: "hat",
  selectedPlot: null,
  appStarted: false
};

const SERVER_URL = "http://127.0.0.1:8000/";
const TOKEN_KEY = "pystep_token";

// Document Ready
document.addEventListener("DOMContentLoaded", async () => {
  // index.html을 파일로 직접 열면 API 서버가 없으므로 안내 화면을 띄운다
  if (location.protocol === "file:") {
    handleFileProtocol();
    return;
  }

  setupTabs();
  setupEditor();
  initArrowNav();
  setupEventListeners();
  setupAuthUI();
  setupProfileUI();
  setupRoomUI();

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
  await loadCurriculum();
  loadWrongNotes();
  await loadGameProgress();
  initMiniGames();
  checkAndOpenDailyDashboard(false);
}

function handleFileProtocol() {
  const overlay = document.getElementById("file-protocol-overlay");
  if (overlay) overlay.style.display = "flex";
  const status = document.getElementById("file-protocol-status");
  // 서버가 이미 켜져 있으면 바로 이동
  fetch(SERVER_URL + "api/health", { mode: "no-cors" })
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
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined
  });
  let data = null;
  try { data = await res.json(); } catch (e) { /* 응답 본문 없음 */ }

  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    setToken(null);
    showAuthModal();
  }
  if (!res.ok) {
    let msg = data && data.detail;
    if (Array.isArray(msg)) msg = "입력값을 다시 확인해주세요.";
    const err = new Error(msg || `요청에 실패했어요. (${res.status})`);
    err.status = res.status;
    throw err;
  }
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
    document.getElementById("auth-password").autocomplete = mode === "register" ? "new-password" : "current-password";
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
        showToast("🔐 기존 계정에 방금 입력한 비밀번호가 등록되었어요.", "info");
      }
      showToast(`👋 ${escapeHtml(data.user.nickname)}님, 환영해요!`, "success");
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

      if (targetPaneId === "pane-notes") {
        loadWrongNotes();
      }
      if (targetPaneId === "pane-room") {
        loadRoom();
      }
    });
  });

  // Mini-game subtabs (4 games)
  const subtabs = [
    { btn: "btn-subgame-pybot", view: "game-view-pybot" },
    { btn: "btn-subgame-tracer", view: "game-view-tracer" },
    { btn: "btn-subgame-bug", view: "game-view-bug" },
    { btn: "btn-subgame-puzzle", view: "game-view-puzzle" }
  ];

  subtabs.forEach(({ btn, view }) => {
    const btnEl = document.getElementById(btn);
    if (!btnEl) return;
    btnEl.addEventListener("click", () => {
      subtabs.forEach(s => {
        const b = document.getElementById(s.btn);
        const v = document.getElementById(s.view);
        if (b) b.classList.remove("active");
        if (v) v.style.display = "none";
      });
      btnEl.classList.add("active");
      const activeView = document.getElementById(view);
      if (activeView) activeView.style.display = "block";
    });
  });
}

/* ========================================================
   2. CODE EDITOR (Line Numbers & Tab Key)
   ======================================================== */
function setupEditor() {
  const textarea = document.getElementById("user-code-input");
  const lineNumbers = document.getElementById("editor-line-numbers");

  function updateLineNumbers() {
    const lines = textarea.value.split("\n").length;
    let numStr = "";
    for (let i = 1; i <= Math.max(lines, 1); i++) {
      numStr += i + "<br>";
    }
    lineNumbers.innerHTML = numStr;
  }

  textarea.addEventListener("input", updateLineNumbers);

  // Tab key indents 4 spaces
  textarea.addEventListener("keydown", (e) => {
    if (e.key === "Tab") {
      e.preventDefault();
      const start = textarea.selectionStart;
      const end = textarea.selectionEnd;
      textarea.value = textarea.value.substring(0, start) + "    " + textarea.value.substring(end);
      textarea.selectionStart = textarea.selectionEnd = start + 4;
      updateLineNumbers();
    }
  });

  // Scroll sync
  textarea.addEventListener("scroll", () => {
    lineNumbers.scrollTop = textarea.scrollTop;
  });

  updateLineNumbers();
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
  document.getElementById("user-coins-display").textContent = user.coins ?? 0;
  const bag = user.consumables || {};
  document.getElementById("user-hint-display").textContent = bag.hint ?? 0;
  document.getElementById("coach-hint-count").textContent = bag.hint ?? 0;
  ["hint", "time_plus", "fifty", "booster"].forEach(k => {
    const el = document.getElementById(`bag-${k}`);
    if (el) el.textContent = bag[k] ?? 0;
  });
  document.getElementById("btn-use-booster").style.display = user.booster_active ? "none" : "";
  document.getElementById("booster-active-tag").style.display = user.booster_active ? "" : "none";
  document.getElementById("btn-admin-page").style.display = user.is_admin ? "" : "none";
  renderAvatar(document.getElementById("header-avatar-btn"), user);

  const roomDot = document.getElementById("room-alert-dot");
  if (roomDot) {
    const hasTodo = !user.attended_today || (user.quest_done && !user.quest_claimed);
    roomDot.style.display = hasTodo ? "inline-block" : "none";
  }
}

/* ========================================================
   AVATAR / TOASTS / REWARD ANNOUNCEMENTS
   ======================================================== */
const ITEM_EMOJI_FALLBACK = {
  hat_cap: "🧢", hat_ribbon: "🎀", hat_grad: "🎓", hat_tophat: "🎩", hat_crown: "👑",
  glasses_round: "👓", glasses_sun: "🕶️", glasses_lab: "🥽",
  pet_robot: "🤖", pet_cat: "🐱", pet_duck: "🦆", pet_owl: "🦉", pet_snake: "🐍"
};

function itemEmoji(itemId) {
  const items = STATE.room && STATE.room.catalog && STATE.room.catalog.items;
  return (items && items[itemId] && items[itemId].emoji) || ITEM_EMOJI_FALLBACK[itemId] || "";
}

function renderAvatar(el, user, equippedOverride) {
  if (!el || !user) return;
  const eq = equippedOverride || user.equipped_items || {};
  el.className = el.className.replace(/\bavatar-bg-\S+/g, "").trim();
  el.classList.add("avatar", `avatar-bg-${eq.background || "none"}`);
  el.innerHTML = "";

  if (user.avatar_url) {
    const img = document.createElement("img");
    img.className = "avatar-photo";
    img.src = user.avatar_url;
    img.alt = `${user.nickname} 프로필 사진`;
    el.appendChild(img);
  } else {
    const face = document.createElement("span");
    face.className = "avatar-face";
    face.textContent = "🧑‍💻";
    el.appendChild(face);
  }
  [["hat", "avatar-hat"], ["glasses", "avatar-glasses"], ["pet", "avatar-pet"]].forEach(([cat, cls]) => {
    if (!eq[cat]) return;
    const span = document.createElement("span");
    span.className = cls;
    span.textContent = itemEmoji(eq[cat]);
    el.appendChild(span);
  });
}

function showToast(html, type = "success", durationMs = 3800) {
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
  if (rewards.coins) parts.push(`🪙 +${rewards.coins}`);
  if (rewards.hint) parts.push(`💡 힌트권 +${rewards.hint}`);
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
    showToast(`<strong>${escapeHtml(title || "보상 획득!")}</strong>${rewardText ? `<br>${rewardText}` : ""}`, "success");
  }
  (res.new_badges || []).forEach(b => {
    showToast(`<span class="toast-badge">${b.emoji}</span><strong>새 호칭 획득: ${escapeHtml(b.name)}</strong><br>${escapeHtml(b.desc)}<br>${formatRewards(b.reward)}`, "badge", 5000);
  });
  if (res.user && prevLevel && res.user.level > prevLevel) {
    showToast(`🎉 <strong>레벨 업!</strong><br>${escapeHtml(res.user.tier_name)} 달성! 새로운 씨앗이 해금됐을 수도 있어요.`, "badge", 5500);
  }
  if (document.getElementById("pane-room").classList.contains("active")) {
    loadRoom();
  }
}

/* ========================================================
   4. CURRICULUM & PROBLEM NAVIGATION
   ======================================================== */
function getAllProblemIds() {
  const allIds = [];
  if (STATE.curriculum && Array.isArray(STATE.curriculum)) {
    STATE.curriculum.forEach(cat => {
      if (cat.problems && Array.isArray(cat.problems)) {
        allIds.push(...cat.problems);
      }
    });
  }
  return allIds;
}

function updateArrowNavButtons() {
  const allIds = getAllProblemIds();
  const currentIdx = allIds.indexOf(STATE.currentProblemId);
  const total = allIds.length || 16;
  const currNum = currentIdx >= 0 ? currentIdx + 1 : 1;

  const currNumEl = document.getElementById("stage-curr-num");
  const totalNumEl = document.getElementById("stage-total-num");
  if (currNumEl) currNumEl.textContent = currNum;
  if (totalNumEl) totalNumEl.textContent = total;

  const btnPrev = document.getElementById("btn-prev-problem");
  const btnNext = document.getElementById("btn-next-problem");
  const quickPrev = document.getElementById("btn-quick-prev");
  const quickNext = document.getElementById("btn-quick-next");
  const editorNext = document.getElementById("btn-editor-next-stage");

  const isFirst = currentIdx <= 0;
  const isLast = currentIdx >= allIds.length - 1;

  if (btnPrev) {
    btnPrev.disabled = isFirst;
    btnPrev.classList.toggle("disabled", isFirst);
  }
  if (quickPrev) {
    quickPrev.disabled = isFirst;
  }
  if (btnNext) {
    btnNext.disabled = isLast;
    btnNext.classList.toggle("disabled", isLast);
  }
  if (quickNext) {
    quickNext.disabled = isLast;
  }
  if (editorNext) {
    editorNext.disabled = isLast;
    editorNext.classList.toggle("disabled", isLast);
  }
}

function goToPrevProblem() {
  const allIds = getAllProblemIds();
  const currentIdx = allIds.indexOf(STATE.currentProblemId);
  if (currentIdx > 0) {
    const prevId = allIds[currentIdx - 1];
    switchCategoryForProblem(prevId);
    loadProblem(prevId);
  }
}

function goToNextProblem() {
  const allIds = getAllProblemIds();
  const currentIdx = allIds.indexOf(STATE.currentProblemId);
  if (currentIdx >= 0 && currentIdx < allIds.length - 1) {
    const nextId = allIds[currentIdx + 1];
    switchCategoryForProblem(nextId);
    loadProblem(nextId);
  }
}

function switchCategoryForProblem(targetProblemId) {
  for (const cat of STATE.curriculum) {
    if (cat.problems && cat.problems.includes(targetProblemId)) {
      const select = document.getElementById("category-select");
      if (select) {
        select.value = cat.id;
      }
      renderProblemPills(cat.id, targetProblemId);
      break;
    }
  }
}

function initArrowNav() {
  const btnPrev = document.getElementById("btn-prev-problem");
  const btnNext = document.getElementById("btn-next-problem");
  const quickPrev = document.getElementById("btn-quick-prev");
  const quickNext = document.getElementById("btn-quick-next");
  const editorNext = document.getElementById("btn-editor-next-stage");

  if (btnPrev) btnPrev.addEventListener("click", goToPrevProblem);
  if (btnNext) btnNext.addEventListener("click", goToNextProblem);
  if (quickPrev) quickPrev.addEventListener("click", goToPrevProblem);
  if (quickNext) quickNext.addEventListener("click", goToNextProblem);
  if (editorNext) editorNext.addEventListener("click", goToNextProblem);

  // Global Keyboard Shortcuts (Alt + ArrowLeft / ArrowRight)
  window.addEventListener("keydown", (e) => {
    // Only if not focused on code editor or memo textarea
    const activeEl = document.activeElement;
    const isEditingText = activeEl && (activeEl.tagName === "TEXTAREA" || activeEl.tagName === "INPUT");
    if (e.altKey && e.key === "ArrowLeft") {
      e.preventDefault();
      goToPrevProblem();
    } else if (e.altKey && e.key === "ArrowRight") {
      e.preventDefault();
      goToNextProblem();
    }
  });
}

async function loadCurriculum() {
  try {
    const data = await api("/api/curriculum");
    STATE.curriculum = data;

    const select = document.getElementById("category-select");
    select.innerHTML = "";
    data.forEach(cat => {
      const opt = document.createElement("option");
      opt.value = cat.id;
      opt.textContent = `[${cat.badge}] ${cat.title}`;
      select.appendChild(opt);
    });

    select.addEventListener("change", () => {
      renderProblemPills(select.value);
    });

    // Determine initial problem to load and load it immediately
    const initProblemId = STATE.currentProblemId || (data[0] && data[0].problems[0]) || "p1";
    switchCategoryForProblem(initProblemId);
    await loadProblem(initProblemId);
    updateArrowNavButtons();
  } catch (err) {
    console.error("Failed to load curriculum", err);
  }
}

function renderProblemPills(catId, targetProblemId = null) {
  const cat = STATE.curriculum.find(c => c.id === catId);
  const container = document.getElementById("problem-pills-list");
  container.innerHTML = "";
  if (!cat || !cat.problem_items) return;

  const activeId = targetProblemId || (cat.problem_items.some(p => p.id === STATE.currentProblemId) ? STATE.currentProblemId : cat.problem_items[0].id);

  const solvedIds = (STATE.user && STATE.user.solved_problem_ids) || [];
  cat.problem_items.forEach((item, idx) => {
    const pill = document.createElement("button");
    pill.className = `prob-pill ${item.id === activeId ? 'active' : ''}`;
    pill.dataset.probId = item.id;
    pill.textContent = `${solvedIds.includes(item.id) ? "✓ " : ""}${idx + 1}. ${item.title}`;
    pill.addEventListener("click", () => {
      document.querySelectorAll(".prob-pill").forEach(p => p.classList.remove("active"));
      pill.classList.add("active");
      loadProblem(item.id);
    });
    container.appendChild(pill);
  });
}

async function loadProblem(problemId) {
  try {
    STATE.currentProblemId = problemId;
    STATE.attemptCount = 0;
    STATE.lastErrorInfo = null;

    const prob = await api(`/api/problem/${encodeURIComponent(problemId)}`);
    STATE.currentProblem = prob;

    document.getElementById("problem-title-display").textContent = prob.title;
    document.getElementById("problem-desc-display").textContent = prob.description;
    document.getElementById("problem-exp-badge").querySelector("span").textContent = `${prob.exp || 20} EXP`;

    const badge = document.getElementById("problem-type-badge");
    badge.className = `type-tag tag-${prob.type}`;
    const typeNames = {
      fill_blank: "빈칸 채우기",
      bug_hunt: "버그 찾기",
      full_code: "풀코드 작성"
    };
    badge.textContent = typeNames[prob.type] || prob.type;

    // Concept guide
    const conceptBox = document.getElementById("concept-guide-drawer");
    conceptBox.innerHTML = formatConceptGuide(prob.concept_guide || "");
    conceptBox.classList.remove("open");
    document.getElementById("concept-arrow-icon").textContent = "▼";

    // Starter code
    const textarea = document.getElementById("user-code-input");
    textarea.value = prob.starter_code || "";
    textarea.dispatchEvent(new Event("input"));

    // Reset AI coach character to idle
    setCoachMood(
      "idle",
      "학습 준비 완료",
      `<div class="bubble-header-label">문제 안내</div><strong>${escapeHtml(prob.title)}</strong> 문제를 시작합니다! 코드를 완성한 뒤 <strong>[실행 (Run)]</strong> 또는 <strong>[제출 및 채점]</strong> 버튼을 눌러보세요.`
    );

    // Clear terminal
    document.getElementById("terminal-output-text").textContent = "> 코드를 실행하면 여기에 출력 결과가 나타납니다.";
    document.getElementById("terminal-output-text").className = "terminal-content";
    document.getElementById("editor-status-text").textContent = "문제 로드 완료";

    // Update active pill styling and arrow states
    document.querySelectorAll(".prob-pill").forEach(p => {
      p.classList.toggle("active", p.dataset.probId === problemId);
    });
    updateArrowNavButtons();
    updateCourseHintButtons();
  } catch (err) {
    console.error("Error loading problem", err);
  }
}

function formatConceptGuide(guideText) {
  return guideText
    .replace(/```[a-z]*\n?([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\n/g, '<br>');
}

/* ========================================================
   5. AI COACH CHARACTER & FEEDBACK
   ======================================================== */
function setCoachMood(mood, statusTag, htmlMessage) {
  const avatar = document.getElementById("coach-avatar-character");
  const statusEl = document.getElementById("coach-mood-status");
  const bubble = document.getElementById("coach-bubble-msg");

  if (avatar) {
    avatar.className = `coach-avatar-wrapper state-${mood}`;
  }
  if (statusEl) {
    statusEl.textContent = statusTag;
  }
  if (bubble) {
    bubble.innerHTML = htmlMessage;
  }
}

/* ========================================================
   6. EXECUTION & GRADING
   ======================================================== */
function setupEventListeners() {
  // Brand Logo -> Go Home (p1 & primary tab)
  const brandLogo = document.getElementById("nav-brand-logo");
  if (brandLogo) {
    const handleHomeNav = () => {
      const courseTab = document.getElementById("tab-nav-course");
      if (courseTab) courseTab.click();
      if (STATE.curriculum && STATE.curriculum.length > 0) {
        const firstCat = STATE.curriculum[0];
        const firstProb = (firstCat.problems && firstCat.problems[0]) || "p1";
        switchCategoryForProblem(firstProb);
        loadProblem(firstProb);
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
    };

    brandLogo.addEventListener("click", handleHomeNav);
    brandLogo.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        handleHomeNav();
      }
    });
  }

  // Daily Dashboard modal triggers
  const btnOpenDaily = document.getElementById("btn-open-daily-dashboard");
  if (btnOpenDaily) {
    btnOpenDaily.addEventListener("click", () => populateAndOpenDailyDashboard());
  }
  const streakBadge = document.getElementById("user-streak-badge");
  if (streakBadge) {
    streakBadge.addEventListener("click", () => populateAndOpenDailyDashboard());
  }
  const tierProfile = document.getElementById("user-tier-profile");
  if (tierProfile) {
    tierProfile.addEventListener("click", () => populateAndOpenDailyDashboard());
  }
  const btnCloseDailyX = document.getElementById("btn-close-daily-x");
  if (btnCloseDailyX) {
    btnCloseDailyX.addEventListener("click", () => closeDailyDashboard());
  }
  const btnCloseDaily = document.getElementById("btn-close-daily-dashboard");
  if (btnCloseDaily) {
    btnCloseDaily.addEventListener("click", () => closeDailyDashboard());
  }
  const dailyModal = document.getElementById("daily-dashboard-modal");
  if (dailyModal) {
    dailyModal.addEventListener("click", (e) => {
      if (e.target === dailyModal) {
        closeDailyDashboard();
      }
    });
  }

  // Daily Recommendation quick start buttons
  const btnStartRec = document.getElementById("btn-start-daily-rec");
  if (btnStartRec) {
    btnStartRec.addEventListener("click", () => {
      closeDailyDashboard();
      const courseTab = document.getElementById("tab-nav-course");
      if (courseTab) courseTab.click();
      const targetId = STATE.recommendedProblemId || STATE.currentProblemId;
      if (targetId) {
        switchCategoryForProblem(targetId);
        loadProblem(targetId);
      }
      const editor = document.getElementById("user-code-input");
      if (editor) editor.focus();
    });
  }

  const btnStartGame = document.getElementById("btn-start-daily-game");
  if (btnStartGame) {
    btnStartGame.addEventListener("click", () => {
      closeDailyDashboard();
      const gamesTab = document.getElementById("tab-nav-games");
      if (gamesTab) gamesTab.click();
      const subPybot = document.getElementById("btn-subgame-pybot");
      if (subPybot) subPybot.click();
    });
  }

  // Concept Drawer
  document.getElementById("btn-toggle-concept").addEventListener("click", () => {
    const box = document.getElementById("concept-guide-drawer");
    const arrow = document.getElementById("concept-arrow-icon");
    const isOpen = box.classList.toggle("open");
    arrow.textContent = isOpen ? "▲" : "▼";
  });

  // Reset code
  document.getElementById("btn-reset-code").addEventListener("click", () => {
    if (STATE.currentProblem && confirm("코드를 처음 상태로 되돌릴까요?")) {
      const textarea = document.getElementById("user-code-input");
      textarea.value = STATE.currentProblem.starter_code || "";
      textarea.dispatchEvent(new Event("input"));
    }
  });

  // Clear Terminal
  document.getElementById("btn-clear-terminal").addEventListener("click", () => {
    document.getElementById("terminal-output-text").textContent = "> 대기 중...";
    document.getElementById("terminal-output-text").className = "terminal-content";
  });

  // Run Code
  document.getElementById("btn-run-code").addEventListener("click", handleRunCode);

  // Submit Code
  document.getElementById("btn-submit-code").addEventListener("click", handleSubmitCode);

  // Hints
  document.getElementById("btn-req-hint-1").addEventListener("click", () => requestHint(1));
  document.getElementById("btn-req-hint-2").addEventListener("click", () => requestHint(2));

  // Modal Actions
  document.getElementById("btn-modal-close").addEventListener("click", () => {
    cancelAutoAdvance();
    document.getElementById("celebrate-modal").classList.remove("open");
    if (STATE.pendingPyBotAdvance) {
      STATE.pendingPyBotAdvance = false;
      loadPyBotStage(STATE.currentPybotIdx + 1);
    }
  });

  const btnStay = document.getElementById("btn-modal-stay");
  if (btnStay) {
    btnStay.addEventListener("click", () => {
      cancelAutoAdvance();
      document.getElementById("celebrate-modal").classList.remove("open");
    });
  }

  const btnModalNext = document.getElementById("btn-modal-next-stage");
  if (btnModalNext) {
    btnModalNext.addEventListener("click", () => {
      cancelAutoAdvance();
      document.getElementById("celebrate-modal").classList.remove("open");
      goToNextProblem();
    });
  }

  // Mini-game item bag
  document.getElementById("btn-use-booster").addEventListener("click", () => useBooster());
  document.getElementById("btn-go-item-shop").addEventListener("click", () => {
    document.getElementById("tab-nav-room").click();
    setTimeout(() => document.getElementById("room-item-shop").scrollIntoView({ behavior: "smooth" }), 300);
  });

  // Wrong notes refresh
  const btnRefreshNotes = document.getElementById("btn-refresh-notes");
  if (btnRefreshNotes) btnRefreshNotes.addEventListener("click", () => loadWrongNotes());

  // Clean Code Lab
  setupCleanCodeLab();
}

/* ========================================================
   HINTS AS CONSUMABLES (힌트권 1장 = 힌트 1개, 이미 연 힌트는 무료)
   ======================================================== */
function isHintUnlocked(scope, targetId, level) {
  return (STATE.unlockedHints[`${scope}:${targetId}`] || []).includes(level);
}

// 힌트 버튼 라벨: 이미 연 힌트면 '다시 보기 · 무료', 아니면 '💡1'
function hintCostLabel(scope, targetId, level) {
  return isHintUnlocked(scope, targetId, level) ? "다시 보기 · 무료" : "💡1";
}

async function unlockHint(scope, targetId, level, lastErrorInfo) {
  const res = await api("/api/hints/unlock", {
    method: "POST",
    body: { scope, target_id: targetId, level, last_error_info: lastErrorInfo || null }
  });
  const key = `${scope}:${targetId}`;
  if (!STATE.unlockedHints[key]) STATE.unlockedHints[key] = [];
  if (!STATE.unlockedHints[key].includes(level)) STATE.unlockedHints[key].push(level);
  if (res.user) {
    STATE.user = res.user;
    renderUserWidget(res.user);
  }
  if (res.newly_unlocked) {
    showToast(`💡 힌트권 1장을 사용했어요. (남은 힌트권 ${res.user.consumables.hint}장)`, "info", 2500);
  }
  return res.hint;
}

function updateCourseHintButtons() {
  const id = STATE.currentProblemId;
  document.getElementById("btn-req-hint-1-label").textContent = `1단계 힌트: 방향 잡기 (${hintCostLabel("course", id, 1)})`;
  document.getElementById("btn-req-hint-2-label").textContent = `2단계 템플릿: 문법 뼈대 (${hintCostLabel("course", id, 2)})`;
}

async function handleRunCode() {
  const code = document.getElementById("user-code-input").value;
  const terminal = document.getElementById("terminal-output-text");
  const status = document.getElementById("editor-status-text");

  status.textContent = "실행 중...";
  terminal.textContent = "> 실행 중...";
  terminal.className = "terminal-content";
  setCoachMood("thinking", "코드 분석 중", `<div class="bubble-header-label">실행 안내</div>작성하신 코드를 실행하여 문법과 출력을 검사하고 있습니다...`);

  try {
    const data = await api("/api/run", { method: "POST", body: { code } });

    if (data.success) {
      CcleCcleUI.clearError(document.getElementById("user-code-input"));
      terminal.textContent = data.output ? `> ${data.output}` : "> (출력 내용 없음)";
      terminal.className = "terminal-content success";
      status.textContent = "정상 실행 완료";
      setCoachMood("idle", "실행 성공", `<div class="bubble-header-label">실행 결과</div>코드 실행이 정상적으로 완료되었습니다! 정답과 일치하는지 확인하려면 <strong>[제출 및 채점]</strong>을 눌러주세요.`);
    } else {
      terminal.textContent = `[오류 발생] ${data.message}\n\n[상세 정보]\n${data.raw_error || ''}`;
      terminal.className = "terminal-content error";
      status.textContent = `문법 오류 (${data.concept || '에러'})`;
      CcleCcleUI.markError(document.getElementById("user-code-input"), data.line, data.concept, data.message);
      CcleCcleUI.fx.bad(document.getElementById("card-code-editor"), data.line ? `${data.line}번째 줄을 확인해보세요` : (data.concept || ""));
      setCoachMood(
        "encourage",
        "문법 교정 제안",
        `<div class="bubble-header-label">오류 분석: ${escapeHtml(data.concept || '문법 에러')}</div>${escapeHtml(data.message)}<br><small style="color:var(--ui-muted); display:block; margin-top:4px;">걱정 마세요! 에러 위치와 설명을 차근차근 확인하면 금방 해결할 수 있습니다.</small>`
      );
    }
  } catch (err) {
    terminal.textContent = `서버 통신 오류: ${err.message}`;
    terminal.className = "terminal-content error";
    status.textContent = "통신 실패";
  }
}

async function handleSubmitCode() {
  const code = document.getElementById("user-code-input").value;
  STATE.attemptCount += 1;

  const terminal = document.getElementById("terminal-output-text");
  const status = document.getElementById("editor-status-text");

  status.textContent = "채점 중...";
  setCoachMood("thinking", "정답 채점 중", `<div class="bubble-header-label">채점 진행</div>문항의 정답 출력값과 일치하는지 종합 채점 중입니다...`);

  try {
    const data = await api("/api/submit", {
      method: "POST",
      body: {
        problem_id: STATE.currentProblemId,
        code: code,
        attempt_count: STATE.attemptCount
      }
    });

    if (data.is_correct) {
      terminal.textContent = `정답입니다!\n> 출력:\n${data.actual_output}`;
      terminal.className = "terminal-content success";
      status.textContent = "통과 (Accepted)";
      CcleCcleUI.clearError(document.getElementById("user-code-input"));
      CcleCcleUI.fx.good(document.getElementById("card-code-editor"), data.first_clear ? `정답이에요! ${formatRewards(data.rewards)}` : "정답이에요!");
      if (data.first_clear && data.rewards && data.rewards.exp) CcleCcleUI.fx.floatText(`+${data.rewards.exp} EXP`);

      applyRewardResponse(data, data.first_clear ? "첫 정답 보상!" : null);
      // 해결한 문제 표시(✓) 갱신
      switchCategoryForProblem(STATE.currentProblemId);

      let rewardLine = data.first_clear
        ? `(${formatRewards(data.rewards)})`
        : "(이미 해결한 문제라 이번엔 보상이 없어요. 새로운 문제에 도전해보세요!)";
      if (!data.used_hint) rewardLine += "<br>🧠 힌트 없이 스스로 해결했어요! 멋져요.";
      let coachMsg = `<div class="bubble-header-label">정답 축하</div>완벽합니다! C언어 문법의 핵심을 훌륭하게 해결하셨습니다. ${rewardLine}`;
      if (data.clean_code_tip && data.clean_code_tip.has_suggestion) {
        coachMsg += `<br><br><span style="color:var(--ui-tip); font-weight:700;">[클린 코드 제안]</span>: ${fmt(data.clean_code_tip.suggestion.step_1_guide)}`;
      }
      setCoachMood("celebrate", "정답 달성!", coachMsg);

      showSuccessModalWithAutoAdvance(data);
      loadWrongNotes();
    } else {
      terminal.textContent = `[오답] ${data.message}`;
      terminal.className = "terminal-content error";
      status.textContent = "오답 (Failed)";

      STATE.lastErrorInfo = data.error_info;
      const errInfo = data.error_info || {};
      CcleCcleUI.markError(document.getElementById("user-code-input"), errInfo.line, errInfo.concept, errInfo.message || data.message);
      CcleCcleUI.fx.bad(document.getElementById("card-code-editor"), errInfo.line ? `${errInfo.line}번째 줄을 확인해보세요` : "출력이 목표와 달라요");

      // data.message에는 사용자가 출력한 값이 들어가므로 반드시 이스케이프
      const safeMsg = escapeHtml(data.message).replace(/\n/g, "<br>");
      const hintCount = (STATE.user && STATE.user.consumables && STATE.user.consumables.hint) || 0;
      setCoachMood(
        "encourage",
        "오답 안내",
        `<div class="bubble-header-label">오답 분석</div>틀린 부분이 있습니다. 코드를 다시 점검해보세요!<br>${safeMsg}<small style="color:var(--ui-tip); display:block; margin-top:6px;">스스로 한 번 더 도전해보고, 그래도 막히면 아래 힌트 버튼을 눌러보세요. (보유 힌트권 ${hintCount}장)</small>`
      );

      loadWrongNotes();
    }
  } catch (err) {
    terminal.textContent = `채점 요청 중 오류 발생: ${err.message}`;
    terminal.className = "terminal-content error";
    status.textContent = "채점 오류";
  }
}

async function requestHint(level) {
  try {
    const hint = await unlockHint("course", STATE.currentProblemId, level, STATE.lastErrorInfo);
    updateCourseHintButtons();
    setCoachMood(
      "thinking",
      `힌트 ${level}단계`,
      `<div class="bubble-header-label">${escapeHtml(hint.title)}</div>${fmt(hint.message)}<br><small style="color:var(--ui-tip); display:block; margin-top:6px;">${escapeHtml(hint.scaffold)}</small>`
    );
  } catch (err) {
    setCoachMood("encourage", "힌트권 부족", `<div class="bubble-header-label">힌트를 열 수 없어요</div>${escapeHtml(err.message)}`);
  }
}

function showSuccessModalWithAutoAdvance(data) {
  const modal = document.getElementById("celebrate-modal");
  const modalTitle = document.getElementById("modal-title");
  const modalDesc = document.getElementById("modal-desc");
  const autoAdvanceBox = document.getElementById("modal-auto-advance-box");
  const autoAdvanceBar = document.getElementById("modal-auto-advance-bar");
  const timerText = document.getElementById("auto-advance-timer-text");
  const btnNext = document.getElementById("btn-modal-next-stage");
  const btnStay = document.getElementById("btn-modal-stay");
  const btnClose = document.getElementById("btn-modal-close");

  cancelAutoAdvance();

  modalTitle.textContent = "정답입니다! 완벽해요!";
  let descText = data.first_clear
    ? `축하합니다! <strong>${formatRewards(data.rewards)}</strong>를 획득하고 문법 개념을 정복하셨습니다.<br><small>💧 물방울로 마이 룸의 텃밭을 키워보세요!</small>`
    : `복습 완료! 이미 해결한 문제라 보상은 없지만, 다시 맞힌 것만으로도 실력이 단단해졌어요.`;
  if (data.clean_code_tip && data.clean_code_tip.has_suggestion) {
    descText += `<br><br><span style="color:var(--ui-tip); font-weight:700;">[클린 코드 제안]</span>: ${fmt(data.clean_code_tip.suggestion.step_1_guide)}`;
  }
  modalDesc.innerHTML = descText;

  const allIds = getAllProblemIds();
  const currentIdx = allIds.indexOf(STATE.currentProblemId);
  const isLast = currentIdx >= allIds.length - 1;

  if (isLast) {
    if (autoAdvanceBox) autoAdvanceBox.style.display = "none";
    if (btnNext) btnNext.style.display = "none";
    if (btnStay) btnStay.style.display = "none";
    if (btnClose) {
      btnClose.style.display = "inline-flex";
      btnClose.textContent = "모든 문법 코스 정복 완료!";
    }
  } else {
    if (autoAdvanceBox) autoAdvanceBox.style.display = "block";
    if (btnNext) btnNext.style.display = "inline-flex";
    if (btnStay) btnStay.style.display = "inline-flex";
    if (btnClose) btnClose.style.display = "none";

    const durationMs = 2500;
    const startTime = Date.now();

    if (autoAdvanceBar) {
      autoAdvanceBar.style.transition = "none";
      autoAdvanceBar.style.width = "100%";
      requestAnimationFrame(() => {
        autoAdvanceBar.style.transition = `width ${durationMs}ms linear`;
        autoAdvanceBar.style.width = "0%";
      });
    }

    STATE.autoAdvanceInterval = setInterval(() => {
      const elapsed = Date.now() - startTime;
      const remainingSec = Math.max(0, ((durationMs - elapsed) / 1000)).toFixed(1);
      if (timerText) {
        timerText.innerHTML = `<strong>${remainingSec}초</strong> 후 다음 단계로 자동 이동합니다...`;
      }
    }, 100);

    STATE.autoAdvanceTimer = setTimeout(() => {
      cancelAutoAdvance();
      modal.classList.remove("open");
      goToNextProblem();
    }, durationMs);
  }

  modal.classList.add("open");
}

function cancelAutoAdvance() {
  if (STATE.autoAdvanceTimer) {
    clearTimeout(STATE.autoAdvanceTimer);
    STATE.autoAdvanceTimer = null;
  }
  if (STATE.autoAdvanceInterval) {
    clearInterval(STATE.autoAdvanceInterval);
    STATE.autoAdvanceInterval = null;
  }
  const autoAdvanceBox = document.getElementById("modal-auto-advance-box");
  if (autoAdvanceBox) {
    autoAdvanceBox.style.display = "none";
  }
}

function showModal(title, desc) {
  cancelAutoAdvance();
  const modal = document.getElementById("celebrate-modal");
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-desc").innerHTML = desc;
  const autoBox = document.getElementById("modal-auto-advance-box");
  if (autoBox) autoBox.style.display = "none";
  const btnNext = document.getElementById("btn-modal-next-stage");
  const btnStay = document.getElementById("btn-modal-stay");
  const btnClose = document.getElementById("btn-modal-close");
  if (btnNext) btnNext.style.display = "none";
  if (btnStay) btnStay.style.display = "none";
  if (btnClose) {
    btnClose.style.display = "inline-flex";
    btnClose.textContent = "확인";
  }
  modal.classList.add("open");
}

/* ========================================================
   DAILY LEARNING & PROGRESS DASHBOARD
   ======================================================== */
function checkAndOpenDailyDashboard(force = false) {
  const todayStr = new Date().toISOString().slice(0, 10);
  const savedDate = localStorage.getItem("pystep_daily_dashboard_date");

  if (force || savedDate !== todayStr) {
    populateAndOpenDailyDashboard();
  }
}

function populateAndOpenDailyDashboard() {
  const modal = document.getElementById("daily-dashboard-modal");
  if (!modal) return;

  // Format date
  const now = new Date();
  const options = { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' };
  const dateStr = now.toLocaleDateString('ko-KR', options);
  const dateEl = document.getElementById("daily-modal-date-text");
  if (dateEl) dateEl.textContent = dateStr;

  // User info
  const user = STATE.user || {};
  const userNameEl = document.getElementById("daily-user-name");
  if (userNameEl) userNameEl.textContent = user.nickname || "코딩탐험가";

  const streakEl = document.getElementById("daily-streak-text");
  if (streakEl) {
    streakEl.textContent = user.attended_today
      ? `${user.streak || 0}일 연속 출석 중!`
      : (user.streak ? `오늘 출석하면 ${user.streak + 1}일 연속!` : "오늘 첫 출석을 해보세요!");
  }

  const tierValEl = document.getElementById("daily-tier-val");
  if (tierValEl) tierValEl.textContent = user.tier_name || "새싹 탐험가 (Lv.1)";

  const expValEl = document.getElementById("daily-exp-val");
  if (expValEl) {
    expValEl.textContent = user.next_level_exp
      ? `EXP: ${user.exp || 0} / ${user.next_level_exp}`
      : `EXP: ${user.exp || 0} (최고 레벨)`;
  }

  loadQuestsInto("daily-quest-list");

  // Progress: 실제로 해결한 문제 수 기준 (예전에는 현재 문제 위치로 계산해서 부정확했음)
  const allIds = getAllProblemIds();
  const totalProblems = allIds.length || 16;
  const solvedCount = user.solved_count || 0;
  const pct = Math.round((solvedCount / totalProblems) * 100);

  const progValEl = document.getElementById("daily-progress-val");
  if (progValEl) progValEl.textContent = `${solvedCount} / ${totalProblems} 완료 (${pct}%)`;

  const progFillEl = document.getElementById("daily-progress-bar-fill");
  if (progFillEl) progFillEl.style.width = `${pct}%`;

  // Wrong notes count
  const wrongCount = (STATE.wrongNotes || []).filter(n => !n.is_resolved).length;
  const wrongCountEl = document.getElementById("daily-wrong-count-val");
  if (wrongCountEl) wrongCountEl.textContent = `${wrongCount}개`;

  // Recommendations: 아직 풀지 않은 첫 문제를 추천
  const solvedIds = user.solved_problem_ids || [];
  let rec = null;
  for (const cat of STATE.curriculum || []) {
    const item = (cat.problem_items || []).find(p => !solvedIds.includes(p.id));
    if (item) { rec = { ...item, catDesc: cat.description }; break; }
  }
  STATE.recommendedProblemId = rec ? rec.id : STATE.currentProblemId;
  const recTitleEl = document.getElementById("daily-rec-prob-title");
  const recDescEl = document.getElementById("daily-rec-prob-desc");
  const recExpEl = document.getElementById("daily-rec-exp");
  if (rec) {
    if (recTitleEl) recTitleEl.textContent = rec.title;
    if (recDescEl) recDescEl.textContent = rec.catDesc || "";
    if (recExpEl) recExpEl.textContent = `+${rec.exp || 20} EXP`;
  } else {
    if (recTitleEl) recTitleEl.textContent = "모든 문제를 해결했어요! 🏆";
    if (recDescEl) recDescEl.textContent = "오답 노트로 복습하거나 미니게임에 도전해보세요.";
    if (recExpEl) recExpEl.textContent = "";
  }

  modal.classList.add("open");
}

function closeDailyDashboard() {
  const modal = document.getElementById("daily-dashboard-modal");
  if (!modal) return;

  const cbDontShow = document.getElementById("cb-dont-show-today");
  const todayStr = new Date().toISOString().slice(0, 10);
  if (cbDontShow && cbDontShow.checked) {
    localStorage.setItem("pystep_daily_dashboard_date", todayStr);
  } else {
    localStorage.removeItem("pystep_daily_dashboard_date");
  }

  modal.classList.remove("open");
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

    const container = document.getElementById("wrong-notes-container");
    container.innerHTML = "";

    if (notes.length === 0) {
      container.innerHTML = `
        <div style="grid-column: 1 / -1; text-align:center; padding:3.5rem 1rem; color:var(--ui-muted);">
          <h3 style="color:var(--ui-text); font-size:1.2rem; margin-bottom:0.5rem;">현재 오답 노트가 비어있습니다.</h3>
          <p>문제를 풀다가 틀린 문제가 생기면 이곳에 자동으로 축적되고 나만의 비법 메모를 남길 수 있습니다.</p>
        </div>
      `;
      return;
    }

    notes.forEach(note => {
      const card = document.createElement("div");
      card.className = `note-card ${note.is_resolved ? 'resolved' : ''}`;
      card.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <span class="note-badge">${escapeHtml(note.concept_tag || '문법 오류')}</span>
          <span style="font-size:0.8rem; color:var(--ui-muted);">${note.is_resolved ? "✅ 해결 · " : ""}시도 ${Number(note.attempt_count) || 1}회</span>
        </div>
        <div class="note-title">${escapeHtml(note.problem_title)}</div>
        <div class="note-code-preview">${escapeHtml(note.failed_code)}</div>
        <label style="font-size:0.82rem; color:var(--ui-muted); font-weight:600;">나만의 복습 메모:</label>
        <textarea class="note-memo-area" maxlength="2000" placeholder="헷갈렸던 이유나 기억할 점을 기록해보세요.">${escapeHtml(note.memo || '')}</textarea>
        <div class="note-actions">
          <button class="btn btn-secondary btn-save-memo" style="font-size:0.82rem; padding:0.35rem 0.8rem;">메모 저장</button>
          <button class="btn btn-run btn-solve-again" style="font-size:0.82rem; padding:0.35rem 0.8rem;">다시 풀기 ▶</button>
        </div>
      `;

      const memoTextarea = card.querySelector(".note-memo-area");
      const btnSave = card.querySelector(".btn-save-memo");
      btnSave.addEventListener("click", async () => {
        try {
          await api(`/api/wrong-notes/${note.id}/memo`, { method: "POST", body: { memo: memoTextarea.value } });
          btnSave.textContent = "저장 완료!";
        } catch (err) {
          btnSave.textContent = "저장 실패";
          showToast(escapeHtml(err.message), "error");
        }
        setTimeout(() => { btnSave.textContent = "메모 저장"; }, 1500);
      });

      const btnSolve = card.querySelector(".btn-solve-again");
      btnSolve.addEventListener("click", () => {
        document.getElementById("tab-nav-course").click();
        switchCategoryForProblem(note.problem_id);
        loadProblem(note.problem_id);
      });

      container.appendChild(card);
    });
  } catch (err) {
    console.error("Failed to load wrong notes", err);
  }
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
   8. CLEAN CODE LAB (Refactoring Lab)
   ======================================================== */
function setupCleanCodeLab() {
  const btnSample = document.getElementById("btn-load-clean-sample");
  const inputCode = document.getElementById("clean-code-input");
  const btnAnalyze = document.getElementById("btn-analyze-clean");
  const adviceBody = document.getElementById("clean-advice-body");

  btnSample.addEventListener("click", () => {
    inputCode.value =
      `// 단어의 글자 수를 세는 코드
#include <stdio.h>
#include <string.h>

int main(void) {
    char word[] = "hello";
    int count = 0;
    for (int i = 0; i < strlen(word); i++) {
        count = count + 1;
    }
    printf("글자 수: %d\\n", count);
    return 0;
}
`;
  });

  btnAnalyze.addEventListener("click", async () => {
    const code = inputCode.value;
    if (!code.trim()) {
      alert("검사할 코드를 먼저 입력해주세요!");
      return;
    }
    adviceBody.innerHTML = "분석 중...";

    try {
      const data = await api("/api/ai/clean-code", { method: "POST", body: { code } });

      if (!data.has_suggestion) {
        adviceBody.innerHTML = `
          <div style="background:var(--ui-good-bg); border:1px solid var(--ui-good); padding:1.2rem; border-radius:8px; color:var(--ui-good);">
            <strong>훌륭합니다!</strong><br>${escapeHtml(data.message)}
          </div>
        `;
        return;
      }

      const s = data.suggestion;
      adviceBody.innerHTML = `
        <div style="display:flex; flex-direction:column; gap:1rem;">
          <div style="display:flex; align-items:center; gap:0.5rem;">
            <span style="background:var(--ui-tip-bg); border:1px solid var(--ui-tip); color:var(--ui-tip); padding:0.2rem 0.6rem; border-radius:4px; font-weight:700; font-size:0.85rem;">${escapeHtml(s.concept)}</span>
            <span style="color:var(--ui-muted); font-size:0.85rem;">(${Number(s.line) || "-"}번 라인)</span>
          </div>

          <div style="background:var(--ui-panel); padding:1rem; border-radius:8px; border-left:3px solid var(--ui-tip);">
            <strong>1단계: 개선 방향 제안</strong><br>
            ${fmt(s.step_1_guide)}
          </div>

          <div style="background:var(--ui-panel); padding:1rem; border-radius:8px; border-left:3px solid var(--ui-accent);">
            <strong>2단계: 문법 구조 템플릿</strong><br>
            <code style="font-family:var(--font-mono); color:var(--ui-code); display:block; margin-top:0.4rem;">${escapeHtml(s.step_2_template)}</code>
          </div>

          <div class="diff-box">
            <strong>3단계: Before & After 비교</strong>
            <div style="margin-top:0.6rem;">
              <div class="diff-line-before">Before: ${escapeHtml(s.example_before)}</div>
              <div class="diff-line-after">After (개선): ${escapeHtml(s.example_after)}</div>
            </div>
          </div>
        </div>
      `;
    } catch (err) {
      adviceBody.textContent = `분석 중 오류 발생: ${err.message}`;
    }
  });
}

/* ========================================================
   9. MINI-GAMES HUB
   ======================================================== */
async function loadGameProgress() {
  try {
    STATE.gameProgress = await api("/api/games/progress");
  } catch (err) {
    STATE.gameProgress = {};
  }
}

function isStageCleared(game, stageId) {
  return (STATE.gameProgress[game] || []).includes(stageId);
}

function markStageCleared(game, stageId) {
  if (!STATE.gameProgress[game]) STATE.gameProgress[game] = [];
  if (!STATE.gameProgress[game].includes(stageId)) STATE.gameProgress[game].push(stageId);
}

function renderStagePills(containerId, stages, game, activeIdx, label, onSelect) {
  const container = document.getElementById(containerId);
  if (!container) return;
  container.innerHTML = "";
  stages.forEach((stg, idx) => {
    const cleared = isStageCleared(game, stg.id);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `stage-pill-btn ${idx === activeIdx ? "active" : ""} ${cleared ? "cleared" : ""}`;
    btn.textContent = `${cleared ? "✓ " : ""}${label} ${idx + 1}`;
    btn.addEventListener("click", () => onSelect(idx));
    container.appendChild(btn);
  });
}

async function initMiniGames() {
  await Promise.all([initPyBotGame(), initFlowTracerGame(), loadBugHunterStages(), loadSyntaxPuzzleStages()]);
}

/* --------------------------------------------------------
   공통: 직접 코딩 미션 (서버에서 실행 → 출력/필수 문법 채점 → 첫 클리어 보상)
   -------------------------------------------------------- */
function mountCodeMission(box, { game, stageId, title, instruction, starter, onSuccess }) {
  box.style.display = "block";
  box.innerHTML = `
    <div class="code-mission-head">
      <span class="code-mission-badge">✍️ 직접 코딩 미션</span>
      <strong>${escapeHtml(title)}</strong>
      ${isStageCleared(game, stageId) ? '<span class="cleared-tag">✓ 클리어함</span>' : '<span class="reward-tag">첫 클리어 +15 EXP · 🪙8</span>'}
    </div>
    <p class="code-mission-inst">${fmt(instruction)}</p>
    <div class="editor-container code-mission-editor">
      <textarea class="code-textarea" spellcheck="false" aria-label="미션 코드 입력"></textarea>
    </div>
    <div class="code-mission-actions">
      <button class="hint-req-btn" data-hint="1" type="button">💡 1단계 힌트 (${hintCostLabel(game, stageId, 1)})</button>
      <button class="hint-req-btn" data-hint="2" type="button">🧩 2단계 힌트 (${hintCostLabel(game, stageId, 2)})</button>
      <span class="spacer"></span>
      <button class="btn btn-secondary" data-act="reset" type="button">초기화</button>
      <button class="btn btn-submit" data-act="check" type="button">▶ 실행 & 채점</button>
    </div>
    <div class="game-hint-box" data-role="hint" style="display:none;"></div>
    <div class="code-mission-result" data-role="result" style="display:none;"></div>
  `;

  const textarea = box.querySelector("textarea");
  const hintBox = box.querySelector('[data-role="hint"]');
  const resultBox = box.querySelector('[data-role="result"]');
  const checkBtn = box.querySelector('[data-act="check"]');
  textarea.value = starter;
  attachTabIndent(textarea);

  box.querySelectorAll("[data-hint]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const level = Number(btn.dataset.hint);
      hintBox.style.display = "block";
      try {
        const hint = await unlockHint(game, stageId, level);
        btn.textContent = `${level === 1 ? "💡 1단계 힌트" : "🧩 2단계 힌트"} (${hintCostLabel(game, stageId, level)})`;
        hintBox.innerHTML = `<strong>${level === 1 ? "💡 1단계 힌트: 방향 잡기" : "🧩 2단계 힌트: 문법 뼈대"}</strong><pre class="hint-pre">${escapeHtml(hint.message)}</pre>`;
      } catch (err) {
        hintBox.innerHTML = `<strong>힌트를 열 수 없어요</strong><br>${escapeHtml(err.message)}`;
      }
    });
  });

  box.querySelector('[data-act="reset"]').addEventListener("click", () => {
    textarea.value = starter;
    resultBox.style.display = "none";
  });

  checkBtn.addEventListener("click", async () => {
    checkBtn.disabled = true;
    resultBox.style.display = "block";
    resultBox.className = "code-mission-result";
    resultBox.textContent = "실행 중...";
    try {
      const res = await api(`/api/games/${game}/${encodeURIComponent(stageId)}/check`, {
        method: "POST",
        body: { code: textarea.value }
      });
      if (res.success) {
        resultBox.className = "code-mission-result success";
        resultBox.innerHTML = `<strong>🎉 ${escapeHtml(res.message)}</strong>
          <pre class="hint-pre">${escapeHtml(res.actual_output || "")}</pre>
          ${res.first_clear ? "" : "<small>이미 클리어한 미션이라 이번엔 보상이 없어요.</small>"}`;
        markStageCleared(game, stageId);
        CcleCcleUI.clearError(textarea);
        CcleCcleUI.fx.good(box, res.first_clear ? `미션 성공! ${formatRewards(res.rewards)}` : "미션 성공!");
        applyRewardResponse(res, res.first_clear ? (res.boosted ? "🚀 부스터 적용! 미션 보상 2배!" : "미션 클리어 보상!") : null);
        if (onSuccess) onSuccess(res);
      } else {
        resultBox.className = "code-mission-result error";
        resultBox.innerHTML = `${res.line ? `<strong>${Number(res.line)}번째 줄</strong> · ` : ""}${escapeHtml(res.message).replace(/\n/g, "<br>")}`;
        CcleCcleUI.markError(textarea, res.line, res.concept, res.message);
        CcleCcleUI.fx.bad(box, res.line ? `${res.line}번째 줄을 확인해보세요` : "");
      }
    } catch (err) {
      resultBox.className = "code-mission-result error";
      resultBox.textContent = err.message;
    } finally {
      checkBtn.disabled = false;
    }
  });
}

/* --------------------------------------------------------
   GAME 1: RUR-PLE 씨봇 월드 (Grid Explorer)
   -------------------------------------------------------- */
async function initPyBotGame() {
  try {
    STATE.pybotStages = await api("/api/games/pybot");
    loadPyBotStage(0);

    document.querySelectorAll(".cmd-chip").forEach(chip => {
      chip.addEventListener("click", () => {
        const textarea = document.getElementById("pybot-code-input");
        textarea.value += chip.dataset.cmd + "\n";
      });
    });
    attachTabIndent(document.getElementById("pybot-code-input"));

    document.getElementById("btn-pybot-reset").addEventListener("click", resetPyBotGrid);
    document.getElementById("btn-pybot-run").addEventListener("click", runPyBotProgram);
    document.getElementById("btn-pybot-step").addEventListener("click", stepPyBotProgram);
    document.getElementById("btn-pybot-hint-1").addEventListener("click", () => showPyBotHint(1));
    document.getElementById("btn-pybot-hint-2").addEventListener("click", () => showPyBotHint(2));
  } catch (err) {
    console.error("Failed to init PyBot game", err);
  }
}

function renderPyBotStagePills() {
  renderStagePills("pybot-stage-pills", STATE.pybotStages, "pybot", STATE.currentPybotIdx, "스테이지", loadPyBotStage);
}

async function showPyBotHint(level) {
  const stage = STATE.pybotStages[STATE.currentPybotIdx];
  const box = document.getElementById("pybot-hint-box");
  if (!stage) return;
  box.style.display = "block";
  try {
    const hint = await unlockHint("pybot", stage.id, level);
    box.innerHTML = `<strong>${level === 1 ? "💡 1단계 힌트" : "🧩 2단계 힌트"}</strong><br>${fmt(hint.message)}`;
    updatePyBotHintButtons();
  } catch (err) {
    box.innerHTML = `<strong>힌트를 열 수 없어요</strong><br>${escapeHtml(err.message)}`;
  }
}

function updatePyBotHintButtons() {
  const stage = STATE.pybotStages[STATE.currentPybotIdx];
  if (!stage) return;
  document.getElementById("btn-pybot-hint-1").textContent = `💡 1단계 힌트: 방향 잡기 (${hintCostLabel("pybot", stage.id, 1)})`;
  document.getElementById("btn-pybot-hint-2").textContent = `🧩 2단계 힌트: 구체적 순서 (${hintCostLabel("pybot", stage.id, 2)})`;
}

// 소모품 사용 (time_plus / fifty / booster). 성공 시 서버 응답 반환, 실패 시 null
async function useItem(item, stageId) {
  try {
    const res = await api("/api/items/use", { method: "POST", body: { item, stage_id: stageId || null } });
    STATE.user = res.user;
    renderUserWidget(res.user);
    return res;
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    return null;
  }
}

async function useBooster() {
  const res = await useItem("booster");
  if (res) showToast("🚀 보상 부스터 ON! 다음 미션 첫 클리어 보상이 2배가 돼요.", "badge");
}

function loadPyBotStage(idx) {
  STATE.currentPybotIdx = idx;
  const stage = STATE.pybotStages[idx];
  if (!stage) return;

  renderPyBotStagePills();
  document.getElementById("pybot-stage-title").textContent = stage.title;
  document.getElementById("pybot-stage-instruction").textContent = stage.instruction;
  document.getElementById("pybot-code-input").value = stage.starter_code || "";
  document.getElementById("pybot-hint-box").style.display = "none";
  updatePyBotHintButtons();

  resetPyBotGrid();
}

function resetPyBotGrid() {
  const stage = STATE.pybotStages[STATE.currentPybotIdx];
  if (!stage) return;

  STATE.pybotIsRunning = false;
  STATE.pybotStepQueue = [];
  STATE.pybotSolved = false;

  STATE.pybotSimState = {
    grid_size: stage.grid_size || [5, 5],
    robot: { ...stage.robot_start },
    beepers: JSON.parse(JSON.stringify(stage.beepers || [])),
    walls: JSON.parse(JSON.stringify(stage.walls || [])),
    goal: { ...stage.goal }
  };

  renderPyBotBoard();
  updatePyBotHUD();

  const feedback = document.getElementById("pybot-feedback-box");
  feedback.innerHTML = `<strong>${escapeHtml(stage.concept)}</strong><br>명령어를 작성하고 <strong>[프로그램 전체 실행]</strong> 또는 <strong>[한 스텝 실행]</strong>을 눌러보세요. 막히면 위의 힌트 버튼을 눌러보세요!`;
  feedback.style.color = "var(--ui-text)";
}

function updatePyBotHUD() {
  const s = STATE.pybotSimState;
  if (!s) return;
  const dirNames = { E: "동쪽(E)", S: "남쪽(S)", W: "서쪽(W)", N: "북쪽(N)" };
  document.getElementById("pybot-stat-pos").textContent = `위치: (${s.robot.x}, ${s.robot.y})`;
  document.getElementById("pybot-stat-dir").textContent = `방향: ${dirNames[s.robot.dir] || s.robot.dir}`;
  document.getElementById("pybot-stat-beepers").textContent = `보유 비퍼: ${s.robot.beepers}`;
}

function renderPyBotBoard() {
  const s = STATE.pybotSimState;
  const board = document.getElementById("pybot-grid-board");
  board.innerHTML = "";

  const [rows, cols] = s.grid_size;
  board.style.gridTemplateRows = `repeat(${rows}, 58px)`;
  board.style.gridTemplateColumns = `repeat(${cols}, 58px)`;

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const cell = document.createElement("div");
      cell.className = "grid-cell";
      cell.dataset.r = r;
      cell.dataset.c = c;

      if (s.walls.some(w => w.x === c && w.y === r)) cell.classList.add("wall");
      if (s.goal.x === c && s.goal.y === r) {
        cell.classList.add("goal");
        cell.title = s.goal.required_put ? "목표 지점 (여기에 비퍼를 놓으세요)" : "목표 지점 (Goal)";
      }

      const beeper = s.beepers.find(b => b.x === c && b.y === r && b.count > 0);
      if (beeper) {
        const bEl = document.createElement("div");
        bEl.className = "grid-beeper";
        bEl.textContent = beeper.count > 1 ? beeper.count : "✦";
        bEl.title = `에너지 코어(비퍼) ${beeper.count}개`;
        cell.appendChild(bEl);
      }

      if (s.robot.x === c && s.robot.y === r) {
        const robot = document.createElement("div");
        robot.className = `grid-robot dir-${s.robot.dir}`;
        robot.innerHTML = `
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
            <polygon points="5 3 19 12 5 21 5 3"></polygon>
          </svg>
        `;
        robot.title = `씨봇 (방향: ${s.robot.dir})`;
        cell.appendChild(robot);
      }

      board.appendChild(cell);
    }
  }
}

/*
 * 씨봇 미니 C 해석기
 * 지원: 명령 호출 f();, void/int 함수 정의, int main(void) { ... },
 *       for (int i = 0; i < n; i++) { ... }, return;, 한 줄(//)·여러 줄 주석, { } 블록
 * main이 없으면 함수 밖에 적은 명령을 위에서부터 실행 (입문용 간단 모드)
 * 반환: { commands: ["move()", ...], error: null | { line, message } }
 */
const PYBOT_PRIMITIVES = ["move", "turn_left", "pick_beeper", "put_beeper"];
const PYBOT_MAX_COMMANDS = 500;

function tokenizePyBotScript(code) {
  const tokens = [];
  let line = 1;
  let i = 0;
  const fail = (message) => { const e = new Error(message); e.line = line; throw e; };
  while (i < code.length) {
    const ch = code[i];
    if (ch === "\n") { line++; i++; continue; }
    if (/\s/.test(ch)) { i++; continue; }
    if (code.startsWith("//", i)) {
      while (i < code.length && code[i] !== "\n") i++;
      continue;
    }
    if (code.startsWith("/*", i)) {
      const end = code.indexOf("*/", i + 2);
      if (end < 0) fail("여러 줄 주석 /* 를 */ 로 닫지 않았어요.");
      for (let k = i; k < end; k++) if (code[k] === "\n") line++;
      i = end + 2;
      continue;
    }
    let m;
    const rest = code.slice(i);
    if ((m = rest.match(/^[A-Za-z_]\w*/))) tokens.push({ kind: "id", v: m[0], line });
    else if ((m = rest.match(/^\d+/))) tokens.push({ kind: "num", v: m[0], line });
    else if ((m = rest.match(/^(\+\+|--|\+=|-=|<=|>=|==|[(){};,=<>])/))) tokens.push({ kind: "sym", v: m[0], line });
    else if (ch === ":") fail("C언어에서는 콜론(:) 대신 중괄호 { } 로 블록을 만들어요.");
    else fail(`씨봇이 이해할 수 없는 문자예요: ${ch}`);
    i += m[0].length;
  }
  return tokens;
}

function parsePyBotScript(code) {
  const fail = (line, message) => { const e = new Error(message); e.line = line; return e; };
  const FOR_FORM = "for (int i = 0; i < 횟수; i++) { ... } 형태로 작성해주세요.";
  let tokens;
  let pos = 0;
  const peek = (o = 0) => tokens[pos + o];
  const prevLine = () => (pos > 0 ? tokens[pos - 1].line : 1);
  const is = (v, o = 0) => peek(o) && peek(o).v === v;
  // 빠진 기호는 바로 앞 토큰의 줄에서 알려준다 (세미콜론이 빠진 줄 = 앞 줄)
  const expect = (v, message) => {
    if (!is(v)) throw fail(prevLine(), message);
    return tokens[pos++];
  };
  const expectKind = (kind, message) => {
    const tk = peek();
    if (!tk || tk.kind !== kind) throw fail(tk ? tk.line : prevLine(), message);
    pos++;
    return tk;
  };

  function parseBlock() {
    const open = expect("{", "블록은 여는 중괄호 { 로 시작해야 해요.");
    const body = [];
    while (!is("}")) {
      if (!peek()) throw fail(open.line, "여는 중괄호 { 의 짝인 닫는 중괄호 } 가 없어요.");
      body.push(parseStatement());
    }
    pos++;
    return body;
  }

  function parseFor() {
    const forTk = tokens[pos++];
    expect("(", `for 다음에는 소괄호 ( 가 와요. ${FOR_FORM}`);
    if (is("int")) pos++;
    expectKind("id", FOR_FORM);
    expect("=", FOR_FORM);
    const start = parseInt(expectKind("num", "반복 변수의 시작값은 숫자로 적어주세요. (예: int i = 0)").v, 10);
    if (is(",")) throw fail(peek().line, "for문의 세 부분은 쉼표(,)가 아니라 세미콜론(;)으로 구분해요!");
    expect(";", `초기식 뒤에 세미콜론(;)이 빠졌어요. ${FOR_FORM}`);
    expectKind("id", FOR_FORM);
    const op = peek() && (peek().v === "<" || peek().v === "<=") ? tokens[pos++].v : null;
    if (!op) throw fail(prevLine(), "씨봇 월드의 for문 조건은 < 또는 <= 만 쓸 수 있어요.");
    const end = parseInt(expectKind("num", "반복 횟수는 숫자로 적어주세요. (예: i < 3)").v, 10);
    if (is(",")) throw fail(peek().line, "for문의 세 부분은 쉼표(,)가 아니라 세미콜론(;)으로 구분해요!");
    expect(";", `조건식 뒤에 세미콜론(;)이 빠졌어요. ${FOR_FORM}`);
    if (is("++")) { pos++; expectKind("id", FOR_FORM); }
    else {
      expectKind("id", FOR_FORM);
      if (is("++")) pos++;
      else if (is("+=") && is("1", 1)) pos += 2;
      else throw fail(prevLine(), "증감식은 i++ 처럼 1씩 늘려주세요.");
    }
    expect(")", `for문의 소괄호를 ) 로 닫아주세요. ${FOR_FORM}`);
    const times = Math.max(0, op === "<" ? end - start : end - start + 1);
    const body = is("{") ? parseBlock() : [parseStatement()];
    return { type: "for", times, body, line: forTk.line };
  }

  function parseStatement() {
    const tk = peek();
    if (tk.v === "{") return { type: "block", body: parseBlock(), line: tk.line };
    if (tk.v === ";") { pos++; return { type: "block", body: [], line: tk.line }; }
    if (tk.v === "for") return parseFor();
    if (tk.v === "return") {
      pos++;
      if (peek() && peek().kind === "num") pos++;
      expect(";", "return 뒤에 세미콜론(;)이 빠졌어요.");
      return { type: "return", line: tk.line };
    }
    if (tk.v === "if" || tk.v === "while" || tk.v === "do") {
      throw fail(tk.line, `씨봇 월드에서는 ${tk.v}문 대신 for문과 함수만 쓸 수 있어요.`);
    }
    if ((tk.v === "void" || tk.v === "int") && peek(1) && peek(1).kind === "id" && is("(", 2)) {
      throw fail(tk.line, "함수는 다른 함수(main 등)의 중괄호 바깥에서 만들어야 해요.");
    }
    if (tk.kind === "id") {
      pos++;
      if (!is("(")) throw fail(tk.line, `함수를 실행하려면 괄호와 세미콜론이 필요해요: ${tk.v}();`);
      pos++;
      if (!is(")")) throw fail(tk.line, `씨봇 명령에는 값을 넣지 않아요: ${tk.v}();`);
      pos++;
      expect(";", `문장 끝에 세미콜론(;)이 빠졌어요: ${tk.v}();`);
      return { type: "call", name: tk.v, line: tk.line };
    }
    throw fail(tk.line, `이해할 수 없는 코드예요: ${tk.v}`);
  }

  const commands = [];
  const functions = {};   // 이름 → { body, visible: 이 함수 안에서 부를 수 있는 함수 이름들 }
  const topLevel = [];
  const defined = [];

  function run(stmts, visible, depth) {
    if (depth > 30) throw fail(null, "함수가 자기 자신을 너무 많이 불러요(무한 재귀).");
    for (const st of stmts) {
      if (st.type === "return") return true;
      if (st.type === "block") {
        if (run(st.body, visible, depth)) return true;
      } else if (st.type === "for") {
        for (let t = 0; t < st.times; t++) if (run(st.body, visible, depth + 1)) return true;
      } else if (PYBOT_PRIMITIVES.includes(st.name)) {
        commands.push(`${st.name}()`);
        if (commands.length > PYBOT_MAX_COMMANDS) throw fail(st.line, `명령이 너무 많아요(${PYBOT_MAX_COMMANDS}개 초과). 반복 횟수를 확인해보세요.`);
      } else if (functions[st.name] && visible.has(st.name)) {
        run(functions[st.name].body, functions[st.name].visible, depth + 1);
      } else if (functions[st.name]) {
        throw fail(st.line, `'${st.name}' 함수가 호출하는 곳보다 아래에 있어요. C언어에서는 함수를 호출하는 곳보다 위에 먼저 만들어야 해요.`);
      } else {
        throw fail(st.line, `'${st.name}'은(는) 아직 만들지 않은 함수예요. 철자를 확인하거나 void ${st.name}(void) { ... } 로 먼저 정의해주세요.`);
      }
    }
    return false;
  }

  try {
    tokens = tokenizePyBotScript(code);
    while (pos < tokens.length) {
      const tk = peek();
      if ((tk.v === "void" || tk.v === "int") && peek(1) && peek(1).kind === "id" && is("(", 2)) {
        pos++;
        const name = tokens[pos++].v;
        pos++;
        if (is("void")) pos++;
        expect(")", `함수 이름 뒤 괄호를 닫아주세요: ${name}(void)`);
        if (PYBOT_PRIMITIVES.includes(name)) throw fail(tk.line, `${name}은(는) 씨봇의 기본 명령이라 새로 만들 수 없어요.`);
        if (functions[name]) throw fail(tk.line, `'${name}' 함수를 두 번 만들었어요.`);
        if (is(";")) { pos++; continue; }  // 함수 원형(선언)은 건너뜀
        defined.push(name);
        functions[name] = { visible: new Set(defined), line: tk.line };
        functions[name].body = parseBlock();
      } else {
        topLevel.push(parseStatement());
      }
    }

    if (functions.main) {
      if (topLevel.length > 0) throw fail(topLevel[0].line, "main 함수를 만들었다면 명령은 모두 main의 중괄호 { } 안에 적어야 해요.");
      run(functions.main.body, functions.main.visible, 0);
    } else {
      run(topLevel, new Set(defined), 0);
    }
    return { commands, error: null };
  } catch (err) {
    return { commands: [], error: { line: err.line, message: err.message } };
  }
}

function showPyBotParseError(error) {
  const feedback = document.getElementById("pybot-feedback-box");
  CcleCcleUI.markError(document.getElementById("pybot-code-input"), error.line, "씨봇 코드 오류", error.message);
  CcleCcleUI.fx.bad(document.querySelector(".pybot-editor-panel"), error.line ? `${error.line}번째 줄을 확인해보세요` : "");
  feedback.innerHTML = `<span style="color:var(--ui-bad);"><strong>[코드 오류${error.line ? ` · ${error.line}번째 줄` : ""}]</strong> ${escapeHtml(error.message)}</span>`;
}

function runPyBotProgram() {
  if (STATE.pybotIsRunning) return;
  resetPyBotGrid();

  const { commands, error } = parsePyBotScript(document.getElementById("pybot-code-input").value);
  if (error) return showPyBotParseError(error);
  if (commands.length === 0) {
    showToast("실행할 명령어가 없어요. 코드를 작성해주세요!", "info");
    return;
  }

  STATE.pybotStepQueue = [...commands];
  STATE.pybotIsRunning = true;
  executePyBotQueueStep();
}

function stepPyBotProgram() {
  if (STATE.pybotIsRunning || STATE.pybotSolved) return;
  if (STATE.pybotStepQueue.length === 0) {
    resetPyBotGrid();
    const { commands, error } = parsePyBotScript(document.getElementById("pybot-code-input").value);
    if (error) return showPyBotParseError(error);
    if (commands.length === 0) {
      showToast("실행할 명령어가 없어요.", "info");
      return;
    }
    STATE.pybotStepQueue = commands;
  }

  const cmd = STATE.pybotStepQueue.shift();
  if (!executeSingleCommand(cmd)) {
    STATE.pybotStepQueue = [];
    return;
  }
  checkPyBotGoal(STATE.pybotStepQueue.length === 0);
}

function executePyBotQueueStep() {
  if (!STATE.pybotIsRunning) return;
  if (STATE.pybotStepQueue.length === 0) {
    STATE.pybotIsRunning = false;
    checkPyBotGoal(true);
    return;
  }

  const cmd = STATE.pybotStepQueue.shift();
  if (!executeSingleCommand(cmd)) {
    STATE.pybotIsRunning = false;
    return;
  }
  if (checkPyBotGoal(false)) {
    STATE.pybotIsRunning = false;
    return;
  }
  setTimeout(executePyBotQueueStep, 350);
}

function executeSingleCommand(cmd) {
  const s = STATE.pybotSimState;
  const feedback = document.getElementById("pybot-feedback-box");

  if (cmd === "move()") {
    const deltas = { E: [1, 0], S: [0, 1], W: [-1, 0], N: [0, -1] };
    const [dx, dy] = deltas[s.robot.dir];
    const nx = s.robot.x + dx;
    const ny = s.robot.y + dy;
    const [rows, cols] = s.grid_size;
    if (nx < 0 || nx >= cols || ny < 0 || ny >= rows) {
      feedback.innerHTML = `<span style="color:var(--ui-bad);"><strong>[충돌 에러]</strong> 맵의 경계를 벗어날 수 없습니다!</span>`;
      return false;
    }
    if (s.walls.some(w => w.x === nx && w.y === ny)) {
      feedback.innerHTML = `<span style="color:var(--ui-bad);"><strong>[벽 충돌]</strong> 앞이 벽으로 막혀 있어 이동할 수 없습니다!</span>`;
      return false;
    }
    s.robot.x = nx;
    s.robot.y = ny;
    feedback.innerHTML = `<strong>move()</strong> 실행: (${nx}, ${ny}) 좌표로 이동했습니다.`;
  } else if (cmd === "turn_left()") {
    const leftRot = { E: "N", N: "W", W: "S", S: "E" };
    s.robot.dir = leftRot[s.robot.dir];
    feedback.innerHTML = `<strong>turn_left()</strong> 실행: 왼쪽으로 90도 회전했습니다.`;
  } else if (cmd === "pick_beeper()") {
    const beeper = s.beepers.find(b => b.x === s.robot.x && b.y === s.robot.y && b.count > 0);
    if (!beeper) {
      feedback.innerHTML = `<span style="color:var(--ui-bad);"><strong>[오류]</strong> 현재 위치에 주울 수 있는 비퍼가 없습니다!</span>`;
      return false;
    }
    beeper.count -= 1;
    s.robot.beepers += 1;
    feedback.innerHTML = `<strong>pick_beeper()</strong> 실행: 에너지 코어를 1개 수집했습니다!`;
  } else if (cmd === "put_beeper()") {
    if (s.robot.beepers <= 0) {
      feedback.innerHTML = `<span style="color:var(--ui-bad);"><strong>[오류]</strong> 내려놓을 비퍼를 가지고 있지 않습니다!</span>`;
      return false;
    }
    s.robot.beepers -= 1;
    const cellBeeper = s.beepers.find(b => b.x === s.robot.x && b.y === s.robot.y);
    if (cellBeeper) cellBeeper.count += 1;
    else s.beepers.push({ x: s.robot.x, y: s.robot.y, count: 1 });
    feedback.innerHTML = `<strong>put_beeper()</strong> 실행: 비퍼를 내려놓았습니다.`;
  } else {
    feedback.innerHTML = `<span style="color:var(--ui-bad);">알 수 없는 명령어: <code>${escapeHtml(cmd)}</code></span>`;
    return false;
  }

  renderPyBotBoard();
  updatePyBotHUD();
  return true;
}

// 목표 달성 여부 검사. isFinal이면 실패 시 안내 메시지 표시. 달성 시 true 반환
function checkPyBotGoal(isFinal) {
  const s = STATE.pybotSimState;
  const stage = STATE.pybotStages[STATE.currentPybotIdx];
  const feedback = document.getElementById("pybot-feedback-box");
  if (STATE.pybotSolved) return true;

  const atGoal = s.robot.x === stage.goal.x && s.robot.y === stage.goal.y;
  const hasRequiredBeepers = s.robot.beepers >= (stage.goal.required_beepers || 0);
  const putDone = !stage.goal.required_put ||
    s.beepers.some(b => b.x === stage.goal.x && b.y === stage.goal.y && b.count > 0);

  if (atGoal && hasRequiredBeepers && putDone) {
    STATE.pybotSolved = true;
    STATE.pybotStepQueue = [];
    feedback.innerHTML = `<span style="color:var(--ui-good);"><strong>미션 성공!</strong> 직접 짠 코드로 씨봇을 목표까지 이끌었어요.</span>`;
    CcleCcleUI.fx.good(document.getElementById("pybot-grid-board"), "씨봇이 목표에 도착했어요!");
    onPyBotCleared(stage);
    return true;
  }
  if (isFinal) {
    let reason = "목표 지점(깃발)에 도착하지 못했어요.";
    if (atGoal && !hasRequiredBeepers) reason = `비퍼를 ${stage.goal.required_beepers}개 모아야 해요.`;
    else if (atGoal && !putDone) reason = "목표 지점에 비퍼를 내려놓아야(put_beeper();) 해요.";
    feedback.innerHTML = `<span style="color:var(--ui-warn);"><strong>프로그램 종료</strong> · ${reason} 코드를 고쳐서 다시 실행해보세요.</span>`;
  }
  return false;
}

async function onPyBotCleared(stage) {
  try {
    const res = await api(`/api/games/pybot/${encodeURIComponent(stage.id)}/clear`, { method: "POST" });
    markStageCleared("pybot", stage.id);
    renderPyBotStagePills();
    applyRewardResponse(res, res.first_clear ? (res.boosted ? "🚀 부스터 적용! 미션 보상 2배!" : "씨봇 미션 클리어 보상!") : null);
  } catch (err) {
    console.error("Failed to record PyBot clear", err);
  }
  const isLast = STATE.currentPybotIdx >= STATE.pybotStages.length - 1;
  showModal("씨봇 미션 성공!", isLast
    ? "모든 씨봇 스테이지를 해결했어요! 🎉"
    : `스테이지 ${STATE.currentPybotIdx + 1}을 해결했어요. 확인을 누르면 다음 스테이지로 이동해요.`);
  STATE.pendingPyBotAdvance = !isLast;
}

/* --------------------------------------------------------
   GAME 2: C 런타임 트레이서 (예측 → 직접 코딩 미션)
   -------------------------------------------------------- */
async function initFlowTracerGame() {
  try {
    STATE.tracerStages = await api("/api/games/flow-tracer");
    loadTracerStage(0);

    document.getElementById("btn-next-ft-stage").addEventListener("click", () => {
      loadTracerStage((STATE.currentTracerIdx + 1) % STATE.tracerStages.length);
    });
    document.getElementById("btn-use-fifty").addEventListener("click", useFiftyItem);
  } catch (err) {
    console.error("Failed to init Flow Tracer game", err);
  }
}

// 반반 선택권: 서버가 알려준 틀린 선택지 2개를 지운다
async function useFiftyItem() {
  const btn = document.getElementById("btn-use-fifty");
  if (STATE.tracerAnswered || btn.disabled) return;
  const stage = STATE.tracerStages[STATE.currentTracerIdx];
  btn.disabled = true;
  const res = await useItem("fifty", stage.id);
  if (!res) {
    btn.disabled = false;
    return;
  }
  const cards = document.querySelectorAll("#ft-options-list .tracer-option-card");
  res.removed_options.forEach(i => cards[i] && cards[i].classList.add("removed"));
  showToast("✂️ 틀린 선택지 2개를 지웠어요!", "info", 2500);
}

function loadTracerStage(idx) {
  STATE.currentTracerIdx = idx;
  STATE.tracerAnswered = false;
  const stage = STATE.tracerStages[idx];
  if (!stage) return;

  renderStagePills("tracer-stage-pills", STATE.tracerStages, "tracer", idx, "트레이서", loadTracerStage);
  document.getElementById("ft-stage-title").textContent = stage.title;
  document.getElementById("ft-concept-badge").textContent = stage.concept;
  document.getElementById("ft-question-text").textContent = stage.question;

  const codeBox = document.getElementById("ft-code-lines");
  codeBox.innerHTML = "";
  stage.code_lines.forEach((line, i) => {
    const lineEl = document.createElement("div");
    lineEl.className = "trace-line";
    lineEl.innerHTML = `
      <span class="trace-line-num">${i + 1}</span>
      <span class="trace-line-code">${escapeHtml(line)}</span>
    `;
    codeBox.appendChild(lineEl);
  });

  const optBox = document.getElementById("ft-options-list");
  optBox.innerHTML = "";
  stage.options.forEach((optText, oIdx) => {
    const card = document.createElement("div");
    card.className = "tracer-option-card";
    card.innerHTML = `
      <span style="font-weight:700; color:var(--ui-accent);">${oIdx + 1}.</span>
      <span>${escapeHtml(optText)}</span>
    `;
    card.addEventListener("click", () => {
      if (!card.classList.contains("removed")) handleTracerOption(oIdx);
    });
    optBox.appendChild(card);
  });

  document.getElementById("btn-use-fifty").disabled = false;
  document.getElementById("ft-explanation-box").style.display = "none";
  const missionBox = document.getElementById("ft-mission-box");
  missionBox.style.display = "none";
  missionBox.innerHTML = "";
}

function handleTracerOption(selectedIdx) {
  if (STATE.tracerAnswered) return;
  STATE.tracerAnswered = true;
  document.getElementById("btn-use-fifty").disabled = true;

  const stage = STATE.tracerStages[STATE.currentTracerIdx];
  const isCorrect = selectedIdx === stage.correct_option;
  const tracerCard = document.querySelector("#game-view-tracer .tracer-card");
  if (isCorrect) CcleCcleUI.fx.nice(document.getElementById("ft-options-list"), "예측 성공!");
  else CcleCcleUI.fx.bad(tracerCard, "해설을 읽어보세요");
  document.querySelectorAll("#ft-options-list .tracer-option-card").forEach((c, idx) => {
    if (idx === stage.correct_option) c.classList.add("correct");
    else if (idx === selectedIdx) c.classList.add("wrong");
  });

  document.getElementById("ft-explanation-box").style.display = "block";
  document.getElementById("ft-explanation-body").innerHTML = `
    <div style="font-size:1rem; font-weight:700; margin-bottom:0.5rem; color:${isCorrect ? 'var(--ui-good)' : 'var(--ui-bad)'};">
      ${isCorrect ? '정답입니다! 이제 아래 미션에서 직접 코드를 바꿔보세요.' : '아쉽습니다! 해설을 읽고 아래 미션에서 직접 실험해보세요.'}
    </div>
    <p><strong>[동작 원리]</strong> ${fmt(stage.explanation)}</p>
    <div style="background:var(--ui-panel); padding:0.8rem; border-radius:6px; margin-top:0.6rem; border:1px solid var(--ui-line);">
      <strong>[상세 실행 분석]</strong><br>${fmt(stage.detail_breakdown)}
    </div>
  `;

  const mission = stage.mission;
  if (mission) {
    mountCodeMission(document.getElementById("ft-mission-box"), {
      game: "tracer",
      stageId: stage.id,
      title: stage.title,
      instruction: `${mission.instruction}\n목표 출력: \`${mission.expected_output.trim()}\``,
      starter: stage.code_lines.join("\n") + "\n",
      onSuccess: () => renderStagePills("tracer-stage-pills", STATE.tracerStages, "tracer", STATE.currentTracerIdx, "트레이서", loadTracerStage)
    });
  }
}

/* --------------------------------------------------------
   GAME 3: 스피드 버그 헌터 (① 버그 줄 찾기 → ② 직접 고치기)
   -------------------------------------------------------- */
async function loadBugHunterStages() {
  try {
    STATE.bugStages = await api("/api/games/bug-hunter");
    renderBugHunterStage(0);

    document.getElementById("btn-next-bh-stage").addEventListener("click", () => {
      renderBugHunterStage((STATE.currentBugStageIdx + 1) % STATE.bugStages.length);
    });
    document.getElementById("btn-use-time-plus").addEventListener("click", async () => {
      if (STATE.bugFound || STATE.bugTimeLeft <= 0) {
        showToast("버그 찾기 중에만 쓸 수 있어요.", "info");
        return;
      }
      if (await useItem("time_plus")) {
        STATE.bugTimeLeft += 10;
        STATE.bugTimeMax += 10;
        showToast("⏱️ 제한 시간 +10초!", "info", 2000);
      }
    });
  } catch (err) {
    console.error("Failed to load bug hunter", err);
  }
}

function setBugFeedback(html, color) {
  const el = document.getElementById("bh-feedback-msg");
  el.innerHTML = html;
  el.style.color = color;
}

function startBugFixMission(stage) {
  mountCodeMission(document.getElementById("bh-mission-box"), {
    game: "bug",
    stageId: stage.id,
    title: `${stage.bug_line}번 줄의 버그를 직접 고쳐보세요`,
    instruction: `코드를 고쳐서 정상 실행되게 만드세요.\n목표 출력: \`${stage.expected_output.trim().replace(/\n/g, " / ")}\``,
    starter: stage.lines.join("\n") + "\n",
    onSuccess: () => {
      STATE.bugScore += 10;
      document.getElementById("bh-score-display").textContent = `점수: ${STATE.bugScore}`;
      setBugFeedback(`<strong>디버깅 완료! (+10점)</strong><br>${fmt(stage.explanation)}`, "var(--ui-good)");
      renderStagePills("bh-stage-pills", STATE.bugStages, "bug", STATE.currentBugStageIdx, "Stage", renderBugHunterStage);
    }
  });
}

function renderBugHunterStage(idx) {
  if (!STATE.bugStages || STATE.bugStages.length === 0) return;
  STATE.currentBugStageIdx = idx;
  STATE.bugFound = false;
  const stage = STATE.bugStages[idx];

  renderStagePills("bh-stage-pills", STATE.bugStages, "bug", idx, "Stage", renderBugHunterStage);
  document.getElementById("bh-stage-title").textContent = `Stage ${idx + 1}: ${stage.title}`;
  setBugFeedback("① 문법 오류가 있는 줄을 찾아 클릭하세요! (틀리면 -3점)", "var(--ui-text)");
  const missionBox = document.getElementById("bh-mission-box");
  missionBox.style.display = "none";
  missionBox.innerHTML = "";

  clearInterval(STATE.bugTimerInterval);
  STATE.bugTimeLeft = stage.time_limit || 10;
  STATE.bugTimeMax = STATE.bugTimeLeft;
  const timerBar = document.getElementById("bh-timer-bar");
  timerBar.style.width = "100%";

  const container = document.getElementById("bh-lines-container");
  container.innerHTML = "";

  const revealAndFix = (message, color) => {
    STATE.bugFound = true;
    clearInterval(STATE.bugTimerInterval);
    const bugItem = container.children[stage.bug_line - 1];
    if (bugItem) bugItem.classList.add("bug-hit");
    setBugFeedback(message, color);
    startBugFixMission(stage);
  };

  STATE.bugTimerInterval = setInterval(() => {
    STATE.bugTimeLeft -= 1;
    timerBar.style.width = `${Math.max(0, (STATE.bugTimeLeft / STATE.bugTimeMax) * 100)}%`;
    if (STATE.bugTimeLeft <= 0 && !STATE.bugFound) {
      revealAndFix(`<strong>시간 초과!</strong> 버그는 <strong>${stage.bug_line}번 줄</strong>에 숨어 있었어요. ② 이제 아래에서 직접 고쳐보세요.`, "var(--ui-warn)");
    }
  }, 1000);

  stage.lines.forEach((lineText, lineIdx) => {
    const lineNum = lineIdx + 1;
    const item = document.createElement("div");
    item.className = "code-line-item";
    item.innerHTML = `
      <span class="line-no">${lineNum}</span>
      <span>${escapeHtml(lineText)}</span>
    `;

    item.addEventListener("click", () => {
      if (STATE.bugFound) return;
      if (lineNum === stage.bug_line) {
        STATE.bugScore += 10;
        document.getElementById("bh-score-display").textContent = `점수: ${STATE.bugScore}`;
        CcleCcleUI.fx.nice(item, "버그 포획!");
        revealAndFix(`<strong>버그 포획 성공! (+10점)</strong> ② 이제 아래 편집기에서 직접 고쳐서 실행해보세요.`, "var(--ui-good)");
      } else {
        // 정답을 바로 알려주지 않고 다시 찾게 한다
        item.classList.add("wrong-hit");
        CcleCcleUI.fx.bad(container, "");
        STATE.bugScore = Math.max(0, STATE.bugScore - 3);
        document.getElementById("bh-score-display").textContent = `점수: ${STATE.bugScore}`;
        setBugFeedback(`${lineNum}번 줄은 정상 문법이에요! 다른 줄을 다시 살펴보세요. (-3점)`, "var(--ui-bad)");
      }
    });

    container.appendChild(item);
  });
}

/* --------------------------------------------------------
   GAME 4: 신택스 블록 퍼즐 (① 순서 맞추기 → ② 직접 타이핑)
   -------------------------------------------------------- */
async function loadSyntaxPuzzleStages() {
  try {
    STATE.puzzleStages = await api("/api/games/syntax-puzzle");
    renderSyntaxPuzzle(0);
    document.getElementById("btn-check-sp-puzzle").addEventListener("click", verifySyntaxPuzzle);
  } catch (err) {
    console.error("Failed to load syntax puzzle", err);
  }
}

function renderSyntaxPuzzle(idx) {
  if (!STATE.puzzleStages || STATE.puzzleStages.length === 0) return;
  const stage = STATE.puzzleStages[idx];
  STATE.currentPuzzleIdx = idx;

  renderStagePills("sp-stage-pills", STATE.puzzleStages, "puzzle", idx, "퍼즐", renderSyntaxPuzzle);
  document.getElementById("sp-stage-title").textContent = `퍼즐 ${idx + 1}: ${stage.title}`;
  document.getElementById("sp-stage-instruction").textContent = stage.instruction;
  const msg = document.getElementById("sp-feedback-msg");
  msg.textContent = "① 카드의 화살표로 올바른 순서를 맞추고 검증하세요. 맞추면 ② 직접 타이핑 미션이 열려요.";
  msg.style.color = "var(--ui-text)";
  const missionBox = document.getElementById("sp-mission-box");
  missionBox.style.display = "none";
  missionBox.innerHTML = "";

  const list = document.getElementById("sp-puzzle-items-list");
  list.innerHTML = "";

  stage.scrambled_lines.forEach((item, itemIdx) => {
    const el = document.createElement("div");
    el.className = "puzzle-item";
    el.dataset.id = item.id;
    el.innerHTML = `
      <span style="color:var(--ui-accent); font-weight:700;">#${itemIdx + 1}</span>
      <span style="flex:1; white-space:pre;">${escapeHtml(item.text)}</span>
      <div style="display:flex; gap:4px;">
        <button class="btn btn-secondary btn-move-up" type="button" style="padding:2px 8px; font-size:0.75rem;" aria-label="위로">▲</button>
        <button class="btn btn-secondary btn-move-down" type="button" style="padding:2px 8px; font-size:0.75rem;" aria-label="아래로">▼</button>
      </div>
    `;

    el.querySelector(".btn-move-up").addEventListener("click", () => {
      if (el.previousElementSibling) {
        list.insertBefore(el, el.previousElementSibling);
        updatePuzzleItemNumbers();
      }
    });
    el.querySelector(".btn-move-down").addEventListener("click", () => {
      if (el.nextElementSibling) {
        list.insertBefore(el.nextElementSibling, el);
        updatePuzzleItemNumbers();
      }
    });

    list.appendChild(el);
  });
}

function updatePuzzleItemNumbers() {
  document.querySelectorAll("#sp-puzzle-items-list .puzzle-item").forEach((item, idx) => {
    item.querySelector("span").textContent = `#${idx + 1}`;
  });
}

function verifySyntaxPuzzle() {
  const stage = STATE.puzzleStages[STATE.currentPuzzleIdx];
  const items = document.querySelectorAll("#sp-puzzle-items-list .puzzle-item");
  const currentOrder = Array.from(items).map(i => i.dataset.id);
  // 같은 글자의 카드(예: "}")는 서로 바꿔도 정답이므로 id가 아니라 내용으로 비교한다
  const textOf = Object.fromEntries(stage.scrambled_lines.map(l => [l.id, l.text]));
  const isMatch = currentOrder.every((id, idx) => textOf[id] === textOf[stage.correct_order[idx]]);
  const msg = document.getElementById("sp-feedback-msg");

  if (isMatch) {
    CcleCcleUI.fx.nice(document.getElementById("sp-puzzle-items-list"), "순서 완성!");
    msg.innerHTML = `<strong>순서 완성!</strong> 실행 결과: <pre class="hint-pre">${escapeHtml(stage.expected_output)}</pre>② 이제 아래 편집기에 같은 코드를 <strong>직접 타이핑</strong>해서 완성해보세요. (세미콜론과 중괄호까지 정확하게!)`;
    msg.style.color = "var(--ui-good)";
    mountCodeMission(document.getElementById("sp-mission-box"), {
      game: "puzzle",
      stageId: stage.id,
      title: stage.title,
      instruction: `${stage.instruction}\n목표 출력: \`${stage.expected_output.trim().replace(/\n/g, " / ")}\``,
      starter: stage.starter_code || "// 퍼즐에서 맞춘 코드를 직접 입력해보세요\n",
      onSuccess: () => {
        renderStagePills("sp-stage-pills", STATE.puzzleStages, "puzzle", STATE.currentPuzzleIdx, "퍼즐", renderSyntaxPuzzle);
        if (STATE.currentPuzzleIdx < STATE.puzzleStages.length - 1) {
          msg.innerHTML += `<br><button class="btn btn-run" id="btn-sp-next" type="button" style="margin-top:0.5rem;">다음 퍼즐 ▶</button>`;
          document.getElementById("btn-sp-next").addEventListener("click", () => renderSyntaxPuzzle(STATE.currentPuzzleIdx + 1));
        }
      }
    });
  } else {
    CcleCcleUI.fx.bad(document.getElementById("sp-puzzle-items-list"), "순서를 다시 생각해보세요");
    msg.innerHTML = `순서가 맞지 않습니다! C 프로그램의 실행 흐름과 중괄호 { } 의 짝을 다시 생각해보세요.`;
    msg.style.color = "var(--ui-bad)";
  }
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

  document.getElementById("profile-nickname-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");
    try {
      const user = await api("/api/user/profile", {
        method: "POST",
        body: { nickname: document.getElementById("profile-nickname-input").value.trim() }
      });
      STATE.user = user;
      renderUserWidget(user);
      refreshProfilePreview();
      showToast("닉네임을 바꿨어요!", "success");
      if (document.getElementById("pane-room").classList.contains("active")) loadRoom();
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("profile-password-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");
    try {
      await api("/api/user/password", {
        method: "POST",
        body: {
          current_password: document.getElementById("profile-current-pw").value,
          new_password: document.getElementById("profile-new-pw").value
        }
      });
      e.target.reset();
      showToast("🔐 비밀번호를 바꿨어요.", "success");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("profile-avatar-file").addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!file) return;
    showError("");
    try {
      const dataUrl = await resizeImageToDataUrl(file, 256);
      const user = await api("/api/user/avatar", { method: "POST", body: { image_data: dataUrl } });
      STATE.user = user;
      renderUserWidget(user);
      refreshProfilePreview();
      showToast("📸 프로필 사진을 바꿨어요!", "success");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("btn-remove-avatar").addEventListener("click", async () => {
    showError("");
    try {
      const user = await api("/api/user/avatar", { method: "DELETE" });
      STATE.user = user;
      renderUserWidget(user);
      refreshProfilePreview();
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("btn-logout").addEventListener("click", async () => {
    try { await api("/api/auth/logout", { method: "POST" }); } catch (err) { /* 이미 만료된 토큰이어도 로그아웃 진행 */ }
    setToken(null);
    location.reload();
  });
}

function refreshProfilePreview() {
  renderAvatar(document.getElementById("profile-avatar-preview"), STATE.user);
}

function openProfileModal() {
  const user = STATE.user;
  if (!user) return;
  document.getElementById("profile-nickname-input").value = user.nickname;
  document.getElementById("profile-username-hint").textContent = `로그인 아이디: ${user.username} (아이디는 바뀌지 않고, 닉네임은 언제든 바꿀 수 있어요)`;
  document.getElementById("profile-title-hint").textContent = user.title
    ? `현재 호칭: ${user.title.emoji} ${user.title.name} (마이 룸 > 호칭에서 바꿀 수 있어요)`
    : "호칭을 얻으면 마이 룸 > 호칭에서 닉네임 옆에 달 수 있어요.";
  document.getElementById("profile-error").textContent = "";
  refreshProfilePreview();
  document.getElementById("profile-modal").classList.add("open");
}

// 업로드 전에 브라우저에서 가운데를 정사각형으로 잘라 size×size로 축소
function resizeImageToDataUrl(file, size) {
  return new Promise((resolve, reject) => {
    if (!/^image\/(png|jpeg|webp)$/.test(file.type)) {
      reject(new Error("PNG, JPG, WEBP 이미지만 올릴 수 있어요."));
      return;
    }
    if (file.size > 15 * 1024 * 1024) {
      reject(new Error("15MB 이하의 이미지를 골라주세요."));
      return;
    }
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const side = Math.min(img.width, img.height);
      const canvas = document.createElement("canvas");
      canvas.width = size;
      canvas.height = size;
      canvas.getContext("2d").drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, size, size);
      URL.revokeObjectURL(url);
      let data = canvas.toDataURL("image/webp", 0.85);
      if (!data.startsWith("data:image/webp")) data = canvas.toDataURL("image/jpeg", 0.85);
      resolve(data);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("이미지를 읽을 수 없어요."));
    };
    img.src = url;
  });
}

/* ========================================================
   11. MY ROOM (출석 · 퀘스트 · 아바타 · 텃밭 · 상점 · 리그)
   ======================================================== */
function setupRoomUI() {
  document.getElementById("btn-room-attend").addEventListener("click", () => doAttendance());
  document.getElementById("btn-claim-chest").addEventListener("click", () => claimQuestChest());
  document.getElementById("btn-room-edit-profile").addEventListener("click", () => openProfileModal());
  document.querySelectorAll("#room-shop-tabs .stage-pill-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#room-shop-tabs .stage-pill-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      STATE.shopCategory = btn.dataset.cat;
      renderShop();
    });
  });
}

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
  renderAvatar(document.getElementById("room-avatar-preview"), user);
  document.getElementById("room-nickname").textContent =
    user.title ? `${user.title.emoji} ${user.title.name} · ${user.nickname}` : user.nickname;
  document.getElementById("room-tier").textContent = user.next_level_exp
    ? `${user.tier_name} · EXP ${user.exp}/${user.next_level_exp}`
    : `${user.tier_name} · EXP ${user.exp}`;
  document.getElementById("room-streak").textContent = user.streak;
  document.getElementById("room-freezes").textContent = user.streak_freezes;

  // 최근 7일 연속 출석 표시
  const dots = document.getElementById("room-week-dots");
  dots.innerHTML = "";
  const dayNames = ["일", "월", "화", "수", "목", "금", "토"];
  const lastDay = new Date();
  if (!user.attended_today) lastDay.setDate(lastDay.getDate() - 1);
  for (let i = 6; i >= 0; i--) {
    const d = new Date(lastDay);
    d.setDate(d.getDate() - i);
    const filled = (6 - i) >= 7 - Math.min(user.streak, 7);
    const dot = document.createElement("div");
    dot.className = `week-dot ${filled ? "on" : ""}`;
    dot.innerHTML = `<span>${filled ? "🔥" : "·"}</span><small>${dayNames[d.getDay()]}</small>`;
    dots.appendChild(dot);
  }

  const attendBtn = document.getElementById("btn-room-attend");
  attendBtn.disabled = user.attended_today;
  attendBtn.textContent = user.attended_today ? "✅ 오늘 출석 완료! 내일 또 만나요" : "오늘 출석체크 (+25 EXP, 🪙20, 💡힌트권 1)";

  renderQuestList(document.getElementById("room-quest-list"), quests);
  const chestBtn = document.getElementById("btn-claim-chest");
  chestBtn.disabled = !quests.all_done || quests.claimed;
  chestBtn.textContent = quests.claimed ? "✅ 오늘 상자를 열었어요" : (quests.all_done ? "🎁 보상 상자 열기!" : "🎁 퀘스트를 모두 완료하면 열 수 있어요");

  renderBadges();
  renderItemShop();
  renderShop();
}

function renderQuestList(el, quests) {
  if (!el || !quests) return;
  el.innerHTML = "";
  quests.quests.forEach(q => {
    const row = document.createElement("div");
    row.className = `quest-row ${q.done ? "done" : ""}`;
    const pct = Math.round((q.progress / q.target) * 100);
    row.innerHTML = `
      <span class="quest-check">${q.done ? "✅" : "⬜"}</span>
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
    : `모두 완료하면 보상 상자: +${r.exp} EXP · 🪙${r.coins} · 💡힌트권 ${r.hint} · 랜덤 꾸미기 아이템`;
  el.appendChild(footer);
}

async function loadQuestsInto(listId) {
  try {
    renderQuestList(document.getElementById(listId), await api("/api/quests"));
  } catch (err) {
    console.error("Failed to load quests", err);
  }
}

async function doAttendance() {
  try {
    const res = await api("/api/user/attendance", { method: "POST" });
    applyRewardResponse(res, "출석 완료!");
    showToast(escapeHtml(res.message), "info", 4500);
    if (document.getElementById("daily-dashboard-modal").classList.contains("open")) {
      populateAndOpenDailyDashboard();
    }
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function claimQuestChest() {
  try {
    const res = await api("/api/quests/claim", { method: "POST" });
    applyRewardResponse(res, "🎁 보상 상자 개봉!");
    showToast(escapeHtml(res.message), "badge", 5000);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

// 호칭: 획득한 호칭을 누르면 닉네임 옆에 달거나 뗄 수 있다
function renderBadges() {
  const { user, catalog } = STATE.room;
  const grid = document.getElementById("room-badge-grid");
  grid.innerHTML = "";
  const entries = Object.entries(catalog.badges);
  document.getElementById("room-badge-count").textContent = `(${user.badges.length}/${entries.length})`;
  entries.forEach(([id, b]) => {
    const owned = user.badges.includes(id);
    const worn = user.title && user.title.id === id;
    const el = document.createElement(owned ? "button" : "div");
    el.className = `badge-tile ${owned ? "owned" : "locked"} ${worn ? "worn" : ""}`;
    el.title = owned ? (worn ? "눌러서 호칭 떼기" : "눌러서 닉네임 옆에 달기") : `획득 조건: ${b.desc}`;
    el.innerHTML = `<span class="badge-emoji">${owned ? b.emoji : "🔒"}</span><span class="badge-name">${escapeHtml(b.name)}</span><small>${worn ? "✅ 장착 중" : escapeHtml(b.desc)}</small>`;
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
    showToast(titleId ? `호칭 [${escapeHtml(user.title.name)}]을(를) 달았어요!` : "호칭을 뗐어요.", "success", 2500);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

// 아이템 상점: 힌트권 · 미니게임 찬스 아이템 · 묶음 · 스트릭 보호권
function renderItemShop() {
  const { user, catalog } = STATE.room;
  const grid = document.getElementById("room-item-grid");
  grid.innerHTML = "";
  const bag = user.consumables || {};

  const addCard = ({ id, emoji, name, desc, price, owned, disabledReason }) => {
    const card = document.createElement("div");
    card.className = "shop-card item-card";
    const poor = user.coins < price;
    card.innerHTML = `
      <span class="shop-emoji">${emoji}</span>
      <span class="shop-name">${escapeHtml(name)}</span>
      <small class="item-desc">${escapeHtml(desc)}</small>
      <small class="item-owned">${escapeHtml(owned)}</small>
      <button class="btn btn-run" type="button" ${disabledReason || poor ? "disabled" : ""}>${disabledReason || `🪙 ${price} 구매`}</button>
    `;
    card.querySelector("button").addEventListener("click", () => buyItem(id));
    grid.appendChild(card);
  };

  Object.entries(catalog.consumables).forEach(([id, it]) => {
    addCard({ id, emoji: it.emoji, name: it.name, desc: it.desc, price: it.price, owned: `보유 ${bag[id] || 0}개` });
  });
  Object.entries(catalog.bundles).forEach(([id, it]) => {
    addCard({ id, emoji: `${it.emoji}×3`, name: it.name, desc: it.desc, price: it.price, owned: `보유 힌트권 ${bag.hint || 0}장` });
  });
  const sf = catalog.streak_freeze;
  addCard({
    id: "streak_freeze", emoji: "🧊", name: "스트릭 보호권", price: sf.price,
    desc: "출석을 하루 놓쳐도 연속 기록을 지켜줘요",
    owned: `보유 ${user.streak_freezes}/${sf.max}`,
    disabledReason: user.streak_freezes >= sf.max ? "최대 보유" : ""
  });
}

function renderShop() {
  if (!STATE.room) return;
  const { user, catalog } = STATE.room;
  const grid = document.getElementById("room-shop-grid");
  const preview = document.getElementById("room-avatar-preview");
  grid.innerHTML = "";

  Object.entries(catalog.items)
    .filter(([, it]) => it.category === STATE.shopCategory)
    .forEach(([id, it]) => {
      const owned = user.inventory.includes(id);
      const equipped = user.equipped_items[it.category] === id;
      const card = document.createElement("div");
      card.className = `shop-card rarity-${it.rarity} ${equipped ? "equipped" : ""}`;
      let btnHtml;
      if (equipped) btnHtml = `<button class="btn btn-secondary" type="button" data-act="unequip">해제</button>`;
      else if (owned) btnHtml = `<button class="btn btn-submit" type="button" data-act="equip">장착</button>`;
      else btnHtml = `<button class="btn btn-run" type="button" data-act="buy" ${user.coins < it.price ? "disabled" : ""}>🪙 ${it.price}</button>`;
      card.innerHTML = `
        <span class="shop-emoji">${it.emoji}</span>
        <span class="shop-name">${escapeHtml(it.name)}</span>
        <small class="rarity-label">${{ common: "일반", rare: "희귀", epic: "전설" }[it.rarity]}${owned ? " · 보유" : ""}</small>
        ${btnHtml}
      `;
      const btn = card.querySelector("button");
      btn.addEventListener("click", () => {
        if (btn.dataset.act === "buy") buyItem(id);
        else equipItem(it.category, btn.dataset.act === "equip" ? id : "none");
      });
      // 마우스를 올리면 아바타에 미리 입혀보기
      card.addEventListener("mouseenter", () => renderAvatar(preview, user, { ...user.equipped_items, [it.category]: id }));
      card.addEventListener("mouseleave", () => renderAvatar(preview, user));
      grid.appendChild(card);
    });
}

async function buyItem(itemId) {
  try {
    const res = await api("/api/shop/buy", { method: "POST", body: { item_id: itemId } });
    showToast(escapeHtml(res.message), "success");
    applyRewardResponse(res);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function equipItem(category, itemId) {
  try {
    const res = await api("/api/user/equip", { method: "POST", body: { category, item_id: itemId } });
    applyRewardResponse(res);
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
    const medals = ["🥇", "🥈", "🥉"];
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
