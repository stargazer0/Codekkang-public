// 관심 개념은 계정에 저장되고 중급 함수 만들기에 사용된다.

const FOCUS_MAX = 3;
const FOCUS_PATH = "/api/coursework/focus-concepts";
const MOCK_FOCUS_BASE = ["조건문", "반복문", "리스트", "문자열", "딕셔너리", "집합", "함수", "정렬", "누적 계산", "산술 연산"];
let focusState;
let focusPickerOpen = false;

function activeFocusState() {
  const account = STATE.user;
  if (!account) {
    focusState = null;
    return null;
  }
  const key = `kk-focus-concepts:${account.id || account.username}`;
  const mock = !!window.APP_CONFIG?.USE_MOCK;
  if (focusState?.key !== key || focusState.mock !== mock) {
    focusState = {
      key, mock, learnerId: account.id, initialized: false, concepts: mock ? legacyFocus(key) : [],
      basic: mock ? MOCK_FOCUS_BASE : [], version: 0, loading: null, saving: null
    };
  }
  return focusState;
}

function legacyFocus(key) {
  try {
    const saved = JSON.parse(localStorage.getItem(key) || "[]");
    return Array.isArray(saved) ? [...new Set(saved.filter(x => typeof x === "string"))].slice(0, FOCUS_MAX) : [];
  } catch { return []; }
}

function focusConcepts() {
  return activeFocusState()?.concepts || [];
}

function acceptFocusResponse(state, data) {
  if (activeFocusState() !== state || data.learner_id !== state.learnerId) {
    throw new Error("로그인 계정이 바뀌었어요. 화면을 새로 불러와 주세요.");
  }
  state.concepts = data.concepts;
  state.basic = data.basic_concepts;
  state.initialized = data.initialized;
}

async function loadFocusConcepts() {
  const state = activeFocusState();
  if (!state || state.mock) return state;
  if (state.saving) return state.saving;
  if (!state.loading) {
    const version = state.version;
    state.loading = api(FOCUS_PATH).then(data => {
      if (version === state.version) acceptFocusResponse(state, data);
      return state;
    }).finally(() => { state.loading = null; });
  }
  return state.loading;
}

async function saveFocusConcepts(state, concepts) {
  if (activeFocusState() !== state) throw new Error("로그인 계정이 바뀌었어요. 다시 선택해 주세요.");
  if (state.mock) {
    localStorage.setItem(state.key, JSON.stringify(concepts));
    state.concepts = concepts;
    return state;
  }
  state.version += 1;
  state.saving = api(FOCUS_PATH, {
    method: "PUT", body: { learner_id: state.learnerId, concepts }
  }).then(data => {
    acceptFocusResponse(state, data);
    return state;
  }).finally(() => { state.saving = null; });
  return state.saving;
}

function focusSummaryHtml() {
  const list = focusConcepts();
  if (!list.length) return `<span class="interest-none">고른 개념이 없어요.</span>`;
  return list.map(t => `<span class="interest-chip is-static focus-chip">${escapeHtml(t)}</span>`).join("");
}

async function openConceptPicker({ onDone = null } = {}) {
  const state = activeFocusState();
  if (!state || focusPickerOpen) return;
  focusPickerOpen = true;
  let fromServer;
  try {
    const [, available] = await Promise.all([
      loadFocusConcepts(), api("/api/coursework/concepts").catch(() => ({ concepts: [] }))
    ]);
    if (activeFocusState() !== state) {
      focusPickerOpen = false;
      return;
    }
    fromServer = available.concepts.filter(c => !state.basic.includes(c));
  } catch (err) {
    focusPickerOpen = false;
    showToast(escapeHtml(err.message), "error");
    return;
  }
  const known = [...new Set([...state.concepts, ...fromServer, ...state.basic])];
  const previous = !state.mock && !state.initialized ? legacyFocus(state.key).filter(c => known.includes(c)) : [];
  let picks = previous.length ? previous : state.concepts;
  let saving = false;

  let box = document.getElementById("kkang-focus");
  if (!box) {
    box = document.createElement("div");
    box.id = "kkang-focus";
    box.className = "kkang-shutdown";
    document.body.appendChild(box);
  }
  const paint = () => {
    box.innerHTML = `
      <div class="kkang-off-dialog focus-dialog" role="dialog" aria-modal="true" aria-labelledby="kkang-focus-title">
        <div class="kkang-off-head"><span id="kkang-focus-title">관심 개념 고르기</span></div>
        <div class="kkang-off-body focus-body">
          <p class="focus-lead">중급 함수 만들기에서 먼저 연습할 개념을 골라요 <strong>(최대 ${FOCUS_MAX}개 · ${picks.length}개 고름)</strong></p>
          ${previous.length ? '<p class="room-note">이 브라우저의 이전 선택을 불러왔어요. 저장하면 계정에 적용돼요.</p>' : ""}
          ${fromServer.length ? `<div class="focus-group-title">학습 개념</div>
          <div class="focus-grid">${fromServer.map(chip).join("")}</div>` : ""}
          <div class="focus-group-title">기본 개념</div>
          <div class="focus-grid">${known.filter(c => !fromServer.includes(c)).map(chip).join("")}</div>
        </div>
        <div class="kkang-off-foot">
          <button type="button" class="btn btn-secondary" data-act="clear">모두 지우기</button>
          <span class="spacer"></span>
          <button type="button" class="btn btn-secondary" data-act="no">취소</button>
          <button type="button" class="btn btn-submit" data-act="yes">저장</button>
        </div>
      </div>`;
    box.querySelectorAll("[data-focus]").forEach(b => b.addEventListener("click", () => {
      const c = b.dataset.focus;
      if (picks.includes(c)) picks = picks.filter(x => x !== c);
      else if (picks.length < FOCUS_MAX) picks = [...picks, c];
      else { showToast(`관심 개념은 ${FOCUS_MAX}개까지 고를 수 있어요.`, "error"); return; }
      paint();
    }));
    box.querySelector('[data-act="clear"]').addEventListener("click", () => { picks = []; paint(); });
    box.querySelector('[data-act="no"]').addEventListener("click", () => close(false));
    box.querySelector('[data-act="yes"]').addEventListener("click", save);
  };
  const chip = (c) => {
    const on = picks.includes(c);
    return `<button type="button" class="interest-chip focus-pick ${on ? "is-on" : ""}" data-focus="${escapeHtml(c)}" aria-pressed="${on}">${on ? "✓ " : ""}${escapeHtml(c)}</button>`;
  };
  const onKey = (e) => { if (e.key === "Escape") close(false); };
  const close = (force) => {
    if (saving && !force) return;
    box.hidden = true;
    focusPickerOpen = false;
    document.removeEventListener("keydown", onKey);
  };
  const save = async () => {
    if (saving) return;
    saving = true;
    const buttons = box.querySelectorAll("button");
    buttons.forEach(button => { button.disabled = true; });
    try {
      await saveFocusConcepts(state, picks);
      close(true);
      noticeToast(picks.length ? `관심 개념을 저장했어요: ${escapeHtml(picks.join(", "))}` : "관심 개념을 모두 지웠어요.", "success");
      if (onDone) onDone(state.concepts);
    } catch (err) {
      showToast(escapeHtml(err.message), "error");
    } finally {
      saving = false;
      buttons.forEach(button => { button.disabled = false; });
    }
  };
  paint();
  box.hidden = false;
  box.onclick = (e) => { if (e.target === box) close(false); };
  document.addEventListener("keydown", onKey);
  const first = box.querySelector("[data-focus]");
  if (first) first.focus();
}
