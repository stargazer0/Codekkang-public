// 관심 개념 고르기 (가상 프로젝트 > 내 학습)
// - 문제를 만들 때 함께 넣을 개념을 최대 3개 고른다.
// - 백엔드 API가 아직 없어서 브라우저(localStorage)에 계정별로 저장한다. (API_명세서.md '관심 개념' 참고)
// - 중급(함수 만들기)은 과제 만들기에서 고른 개념을 맨 앞·기본 선택으로 쓴다.

const FOCUS_MAX = 3;
// 서버 목록(/api/coursework/concepts)이 비어 있어도 고를 수 있는 기본 개념
const FOCUS_BASE = ["조건문", "반복문", "리스트", "문자열", "딕셔너리", "집합", "함수", "정렬", "누적 계산", "산술 연산"];

function focusKey() {
  const id = (STATE.user && (STATE.user.id || STATE.user.username)) || "guest";
  return `kk-focus-concepts:${id}`;
}

function focusConcepts() {
  try {
    const v = JSON.parse(localStorage.getItem(focusKey()) || "[]");
    return Array.isArray(v) ? v.filter(x => typeof x === "string").slice(0, FOCUS_MAX) : [];
  } catch { return []; }
}

function saveFocusConcepts(list) {
  localStorage.setItem(focusKey(), JSON.stringify(list.slice(0, FOCUS_MAX)));
}

function focusSummaryHtml() {
  const list = focusConcepts();
  if (!list.length) return `<span class="interest-none">고른 개념이 없어요.</span>`;
  return list.map(t => `<span class="interest-chip is-static focus-chip">${escapeHtml(t)}</span>`).join("");
}

// 관심사 고르기 창(interest-modal)과 같은 서식: 머리말 · 추천 칩 · 직접 입력 · 고른 항목 · 안내 문장 · 저장 버튼
const FOCUS_MAX_LEN = 20;

async function openConceptPicker({ onDone = null } = {}) {
  let picks = focusConcepts();
  let fromServer = null;   // null = 불러오는 중

  let modal = document.getElementById("focus-modal");
  if (!modal) {
    modal = document.createElement("div");
    modal.className = "modal-overlay";
    modal.id = "focus-modal";
    modal.innerHTML = `
      <div class="modal-content interest-modal-content" role="dialog" aria-modal="true" aria-labelledby="focus-title">
        <div class="daily-modal-header">
          <div class="daily-header-left">
            <div class="daily-avatar-badge"><svg data-px="bot" width="38" height="38"></svg></div>
            <div>
              <h2 class="daily-modal-title" id="focus-title">관심 개념 고르기</h2>
              <div class="daily-modal-sub">문제를 만들 때 함께 연습할 개념을 골라요 · 최대 ${FOCUS_MAX}개</div>
            </div>
          </div>
          <button class="btn-close-modal" data-act="close" type="button" aria-label="닫기">✕</button>
        </div>
        <div class="interest-body">
          <div data-role="from-server"></div>
          <div class="room-card-title">기본 개념</div>
          <div class="interest-grid" data-role="base"></div>

          <div class="room-card-title">직접 입력</div>
          <form class="inline-form-row" data-role="custom" autocomplete="off">
            <input class="form-input" maxlength="${FOCUS_MAX_LEN}" aria-label="관심 개념 직접 입력">
            <button class="btn btn-run" type="submit">추가</button>
          </form>

          <div class="room-card-title interest-picked-title">고른 개념 <span class="interest-count" data-role="count">0 / ${FOCUS_MAX}</span></div>
          <div class="interest-picked" data-role="picked"></div>
          <p class="interest-preview" data-role="preview"></p>

          <div class="form-error" data-role="error" role="alert"></div>
          <button class="btn btn-submit btn-modal-full" data-act="save" type="button">이 개념으로 저장하기</button>
          <button class="btn btn-secondary btn-modal-full" data-act="clear" type="button">고른 개념 모두 지우기</button>
        </div>
      </div>`;
    document.body.appendChild(modal);
    if (window.CcleCcleUI && CcleCcleUI.drawAllPixels) CcleCcleUI.drawAllPixels(modal);
  }
  const $ = (sel) => modal.querySelector(sel);
  const err = $('[data-role="error"]');
  const input = $('[data-role="custom"] input');
  input.value = "";
  err.textContent = "";

  const toggle = (c) => {
    err.textContent = "";
    if (picks.includes(c)) picks = picks.filter(x => x !== c);
    else if (picks.length < FOCUS_MAX) picks = [...picks, c];
    else err.textContent = `관심 개념은 ${FOCUS_MAX}개까지 고를 수 있어요.`;
    paint();
  };
  const chip = (c, full) => {
    const on = picks.includes(c);
    return `<button class="interest-chip ${on ? "on" : ""}" type="button" data-focus="${escapeHtml(c)}" aria-pressed="${on}" ${!on && full ? "disabled" : ""}>${escapeHtml(c)}${on ? '<b aria-hidden="true">✓</b>' : ""}</button>`;
  };
  const paint = () => {
    const full = picks.length >= FOCUS_MAX;
    const server = fromServer || [];
    $('[data-role="from-server"]').innerHTML = fromServer === null
      ? `<div class="room-card-title">배정 프로젝트에서 만난 개념</div><div class="interest-grid"><div class="interest-loading text-dim">개념을 불러오는 중...</div></div>`
      : server.length ? `<div class="room-card-title">배정 프로젝트에서 만난 개념</div><div class="interest-grid">${server.map(c => chip(c, full)).join("")}</div>` : "";
    const base = [...new Set([...FOCUS_BASE, ...picks])].filter(c => !server.includes(c));
    $('[data-role="base"]').innerHTML = base.map(c => chip(c, full)).join("");
    modal.querySelectorAll("[data-focus]").forEach(b => b.addEventListener("click", () => toggle(b.dataset.focus)));

    $('[data-role="count"]').textContent = `${picks.length} / ${FOCUS_MAX}`;
    const picked = $('[data-role="picked"]');
    picked.innerHTML = picks.length
      ? picks.map(t => `<span class="interest-chip on is-picked">${escapeHtml(t)}
          <button type="button" class="interest-remove" data-remove="${escapeHtml(t)}" aria-label="${escapeHtml(t)} 빼기">✕</button></span>`).join("")
      : `<span class="interest-none">아직 고르지 않았어요. 위에서 고르거나 직접 입력해 보세요.</span>`;
    picked.querySelectorAll("[data-remove]").forEach(b => b.addEventListener("click", () => toggle(b.dataset.remove)));

    input.disabled = full;
    input.placeholder = full ? `${FOCUS_MAX}개를 모두 골랐어요` : "예) 재귀, 2차원 리스트";
    $('[data-role="custom"] button').disabled = full;
    $('[data-role="preview"]').innerHTML = picks.length
      ? `깡교수님이 <strong>${picks.map(escapeHtml).join(", ")}</strong> 개념을 넣어 문제를 만들어 드려요.`
      : "고른 개념이 없으면 내 수준에 맞는 개념으로 문제를 만들어요.";
    $('[data-act="clear"]').style.display = picks.length || focusConcepts().length ? "" : "none";
  };

  const close = (save) => {
    modal.classList.remove("open");
    if (save) {
      saveFocusConcepts(picks);
      noticeToast(picks.length ? `관심 개념을 저장했어요: ${escapeHtml(picks.join(", "))}` : "관심 개념을 모두 지웠어요.", "success", 3000);
      if (onDone) onDone(picks);
    }
  };
  // 버튼 연결은 열 때마다 새로 (onDone이 바뀔 수 있으므로)
  $('[data-act="close"]').onclick = () => close(false);
  $('[data-act="save"]').onclick = () => close(true);
  $('[data-act="clear"]').onclick = () => { picks = []; close(true); };
  $('[data-role="custom"]').onsubmit = (e) => {
    e.preventDefault();
    const t = input.value.replace(/,/g, " ").replace(/\s+/g, " ").trim().slice(0, FOCUS_MAX_LEN);
    err.textContent = "";
    if (!t) return;
    if (picks.includes(t)) { err.textContent = "이미 고른 개념이에요."; return; }
    if (picks.length >= FOCUS_MAX) { err.textContent = `관심 개념은 ${FOCUS_MAX}개까지 고를 수 있어요.`; return; }
    picks = [...picks, t];
    input.value = "";
    paint();
    input.focus();
  };
  modal.onclick = (e) => { if (e.target === modal) close(false); };
  if (!modal.dataset.esc) {
    modal.dataset.esc = "1";
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && modal.classList.contains("open")) $('[data-act="close"]').click(); });
  }

  paint();
  modal.classList.add("open");
  $('[data-act="close"]').focus();
  try {
    const res = await api("/api/coursework/concepts");
    fromServer = ((res && res.concepts) || []).filter(Boolean);
  } catch { fromServer = []; }
  if (modal.classList.contains("open")) paint();
}
