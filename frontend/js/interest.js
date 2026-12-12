// src/js/interest.js - 관심사 선택 (중간보고서 3.3 학습자 정보: 관심사 유무 T/F + 관심사 텍스트)
//
// - 여러 관심사는 ", "로 이어 붙인다. 저장한 관심사는 새 프로젝트와 문제 생성에 사용한다.
// - 사용 API: GET /api/interests/topics (추천 주제) · POST /api/user/interest (저장 → User 객체)
// - 여는 곳: 회원가입 직후 · 정보 변경 · 가상 프로젝트 '새 의뢰 받기'

const INTEREST = {
  MAX_PICKS: 3,
  MAX_LEN: 20,            // 관심사 하나의 최대 글자 수
  MAX_TEXT: 200,          // interest_text 전체 최대 길이 (DB VARCHAR(200))
  topics: null,           // 추천 주제 (서버에서 한 번만 불러옴)
  picks: [],              // 지금 고르고 있는 관심사
  onDone: null,
  onboarding: false
};

// 추천 주제 아이콘 (목록에 없는 주제는 기본 아이콘)
const INTEREST_EMOJI = {
  "게임": "🎮", "지하철 길찾기": "🚇", "음악 플레이리스트": "🎵", "가계부": "💰", "날씨 알림": "🌤️",
  "도서관 대출 관리": "📚", "식당 웨이팅 줄": "🍜", "영화 추천": "🎬", "운동 기록": "🏃", "쇼핑몰 장바구니": "🛒",
  "메신저 채팅": "💬", "학점 계산기": "🎓", "택배 배송 추적": "📦", "일정 관리": "📅", "주식 차트": "📈"
};
const interestEmoji = (t) => INTEREST_EMOJI[t] || "✨";

// User 객체 → 관심사 배열
function userInterests(user) {
  if (!user || !user.has_interest || !user.interest_text) return [];
  return user.interest_text.split(",").map(s => s.trim()).filter(Boolean);
}

// 다른 화면(프로필 · 프로젝트)에 넣는 요약 칩
function interestSummaryHtml(user) {
  const list = userInterests(user);
  if (!list.length) return `<span class="interest-none">설정한 관심사가 없어요.</span>`;
  return list.map(t => `<span class="interest-chip is-static"><span aria-hidden="true">${interestEmoji(t)}</span>${escapeHtml(t)}</span>`).join("");
}

async function openInterestPicker({ onboarding = false, onDone = null } = {}) {
  INTEREST.onboarding = onboarding;
  INTEREST.onDone = onDone;
  INTEREST.picks = userInterests(STATE.user);
  const modal = document.getElementById("interest-modal");
  document.getElementById("interest-custom-input").value = "";
  document.getElementById("interest-error").textContent = "";
  const skip = document.getElementById("btn-interest-skip");
  skip.textContent = onboarding ? "나중에 고를게요" : "저장된 관심사 모두 지우기";
  skip.style.display = onboarding || STATE.user?.has_interest ? "" : "none";
  modal.classList.add("open");
  renderInterestPicker();
  document.getElementById("btn-close-interest").focus();
  if (!INTEREST.topics) {
    try {
      const res = await api("/api/interests/topics");
      INTEREST.topics = (res && res.topics) || [];
    } catch (err) {
      INTEREST.topics = [];
      document.getElementById("interest-error").textContent = "추천 주제를 불러오지 못했어요. 직접 입력해서 골라도 돼요.";
    }
    renderInterestPicker();
  }
}

function closeInterestPicker(result) {
  const modal = document.getElementById("interest-modal");
  if (modal.getAttribute("aria-busy") === "true") return;
  modal.classList.remove("open");
  const cb = INTEREST.onDone;
  INTEREST.onDone = null;
  if (cb) cb(result);
}

function addInterest(text) {
  const t = String(text || "").replace(/,/g, " ").replace(/\s+/g, " ").trim().slice(0, INTEREST.MAX_LEN);
  const err = document.getElementById("interest-error");
  err.textContent = "";
  if (!t) return false;
  if (INTEREST.picks.includes(t)) { err.textContent = "이미 고른 관심사예요."; return false; }
  if (INTEREST.picks.length >= INTEREST.MAX_PICKS) { err.textContent = `관심사는 ${INTEREST.MAX_PICKS}개까지 고를 수 있어요.`; return false; }
  INTEREST.picks.push(t);
  return true;
}

function toggleInterest(t) {
  const i = INTEREST.picks.indexOf(t);
  if (i >= 0) { INTEREST.picks.splice(i, 1); document.getElementById("interest-error").textContent = ""; }
  else addInterest(t);
  renderInterestPicker();
}

function renderInterestPicker() {
  const { picks, topics, MAX_PICKS, MAX_TEXT } = INTEREST;
  const full = picks.length >= MAX_PICKS;

  // 추천 주제
  const grid = document.getElementById("interest-topics");
  if (topics === null) {
    grid.innerHTML = `<div class="interest-loading text-dim">추천 주제를 불러오는 중...</div>`;
  } else {
    grid.innerHTML = topics.map(t => {
      const on = picks.includes(t);
      return `<button class="interest-chip ${on ? "on" : ""}" type="button" data-topic="${escapeHtml(t)}" aria-pressed="${on}" ${!on && full ? "disabled" : ""}>
        <span aria-hidden="true">${interestEmoji(t)}</span>${escapeHtml(t)}${on ? '<b aria-hidden="true">✓</b>' : ""}</button>`;
    }).join("");
    grid.querySelectorAll("[data-topic]").forEach(b => b.addEventListener("click", () => toggleInterest(b.dataset.topic)));
  }

  // 고른 관심사 (직접 입력한 것 포함)
  const picked = document.getElementById("interest-picked");
  document.getElementById("interest-count").textContent = `${picks.length} / ${MAX_PICKS}`;
  picked.innerHTML = picks.length
    ? picks.map(t => `<span class="interest-chip on is-picked"><span aria-hidden="true">${interestEmoji(t)}</span>${escapeHtml(t)}
        <button type="button" class="interest-remove" data-remove="${escapeHtml(t)}" aria-label="${escapeHtml(t)} 빼기">✕</button></span>`).join("")
    : `<span class="interest-none">아직 고르지 않았어요. 위에서 고르거나 직접 입력해 보세요.</span>`;
  picked.querySelectorAll("[data-remove]").forEach(b => b.addEventListener("click", () => toggleInterest(b.dataset.remove)));

  // 직접 입력
  const input = document.getElementById("interest-custom-input");
  input.disabled = full;
  input.placeholder = full ? `${MAX_PICKS}개를 모두 골랐어요` : "예) 축구 경기 기록, 버스 도착 알림";
  document.getElementById("btn-interest-add").disabled = full;

  // 미리보기 문장
  const preview = document.getElementById("interest-preview");
  const tooLong = picks.join(", ").length > MAX_TEXT;
  if (picks.length > MAX_PICKS) {
    preview.textContent = `저장하려면 관심사를 ${MAX_PICKS}개 이하로 줄여주세요.`;
  } else if (tooLong) {
    preview.textContent = `저장하려면 관심사를 전체 ${MAX_TEXT}자 이하로 줄여주세요.`;
  } else {
    preview.innerHTML = picks.length
      ? `🤖 깡교수님이 <strong>${picks.map(escapeHtml).join(", ")}</strong> 주제로 프로젝트와 문제를 만들어 드려요.`
      : "맞춤 프로젝트를 만들려면 관심사를 하나 이상 골라주세요.";
  }
  document.getElementById("btn-interest-save").disabled = !picks.length || picks.length > MAX_PICKS || tooLong;
}

async function saveInterest(interestText) {
  const modal = document.getElementById("interest-modal");
  const dialog = modal.querySelector('[role="dialog"]');
  if (dialog.inert) return;
  const errorEl = document.getElementById("interest-error");
  errorEl.textContent = "";
  dialog.inert = true;
  modal.setAttribute("aria-busy", "true");
  let user;
  try {
    user = await api("/api/user/interest", { method: "POST", body: { interest_text: interestText } });
  } catch (err) {
    errorEl.textContent = err.message;
    return;
  } finally {
    dialog.inert = false;
    modal.removeAttribute("aria-busy");
  }
  STATE.user = user;
  if (STATE.room) STATE.room.user = user;
  renderUserWidget(user);
  refreshInterestViews();
  showToast(user.has_interest ? "관심사를 저장했어요." : "저장된 관심사를 지웠어요.", "success", 3000);
  closeInterestPicker(user);
}

// 관심사가 보이는 다른 화면 갱신
function refreshInterestViews() {
  const summary = interestSummaryHtml(STATE.user);
  document.querySelectorAll('#profile-interest-summary, #project-view [data-role="interest"]').forEach(el => {
    el.innerHTML = summary;
  });
  const studio = document.querySelector('[data-role="studio-interest"]');
  if (studio) studio.textContent = `관심사(${STATE.user.interest_text || "없음"})에 맞는 단계별 코딩 프로젝트`;
}

function setupInterestUI() {
  const modal = document.getElementById("interest-modal");
  if (!modal) return;
  const form = document.getElementById("interest-custom-form");
  const input = document.getElementById("interest-custom-input");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (addInterest(input.value)) input.value = "";
    renderInterestPicker();
    input.focus();
  });
  document.getElementById("btn-interest-save").addEventListener("click", () => {
    const text = INTEREST.picks.join(", ");
    saveInterest(text || null);
  });
  document.getElementById("btn-interest-skip").addEventListener("click", () => {
    if (INTEREST.onboarding) {
      showToast("관심사는 프로필에서 언제든 고를 수 있어요.", "info", 3000);
      closeInterestPicker(null);
    } else {
      saveInterest(null);
    }
  });
  document.getElementById("btn-close-interest").addEventListener("click", () => closeInterestPicker(null));
  modal.addEventListener("click", (e) => { if (e.target === modal) closeInterestPicker(null); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && modal.classList.contains("open")) closeInterestPicker(null); });

}
