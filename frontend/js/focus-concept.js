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

async function openConceptPicker({ onDone = null } = {}) {
  let picks = focusConcepts();
  let fromServer = [];
  try {
    const res = await api("/api/coursework/concepts");
    fromServer = (res && res.concepts) || [];
  } catch { /* 서버 목록이 없으면 기본 개념만 */ }
  const all = [...new Set([...picks, ...fromServer, ...FOCUS_BASE])];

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
          <p class="focus-lead">문제를 만들 때 함께 연습할 개념을 골라요 <strong>(최대 ${FOCUS_MAX}개 · ${picks.length}개 고름)</strong></p>
          ${fromServer.length ? `<div class="focus-group-title">배정 프로젝트에서 만난 개념</div>
          <div class="focus-grid">${fromServer.map(chip).join("")}</div>` : ""}
          <div class="focus-group-title">기본 개념</div>
          <div class="focus-grid">${all.filter(c => !fromServer.includes(c)).map(chip).join("")}</div>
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
    box.querySelector('[data-act="yes"]').addEventListener("click", () => close(true));
  };
  const chip = (c) => {
    const on = picks.includes(c);
    return `<button type="button" class="interest-chip focus-pick ${on ? "is-on" : ""}" data-focus="${escapeHtml(c)}" aria-pressed="${on}">${on ? "✓ " : ""}${escapeHtml(c)}</button>`;
  };
  const onKey = (e) => { if (e.key === "Escape") close(false); };
  const close = (save) => {
    box.hidden = true;
    document.removeEventListener("keydown", onKey);
    if (save) {
      saveFocusConcepts(picks);
      noticeToast(picks.length ? `관심 개념을 저장했어요: ${escapeHtml(picks.join(", "))}` : "관심 개념을 모두 지웠어요.", "success");
      if (onDone) onDone(picks);
    }
  };
  paint();
  box.hidden = false;
  box.onclick = (e) => { if (e.target === box) close(false); };
  document.addEventListener("keydown", onKey);
  const first = box.querySelector("[data-focus]");
  if (first) first.focus();
}
