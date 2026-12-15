// js/level.js - 내 수준(초급 · 중급 · 고급): 레벨 테스트를 건너뛰고 직접 고르기 · 직접 올리기 · 깡교수님의 난이도 조정 제안

const LEVEL_INFO = {
  1: { label: "초급", grade: "3급", task: "코드 빈칸 문제", desc: "완성된 프로젝트를 읽고, 핵심 함수에서 비워 둔 줄을 채워요." },
  2: { label: "중급", grade: "2급", task: "주요 함수 통으로 짜기", desc: "프로젝트 구조와 함수 설명을 보고 주요 함수 하나를 처음부터 작성해요." },
  3: { label: "고급", grade: "1급", task: "주제 + 요구사항", desc: "완성 코드 없이 주제와 요구사항만 받고 프로젝트 전체를 직접 설계 · 작성해요." }
};

// 초급 · 중급 · 고급 고르기 카드 (레벨 테스트 건너뛰기 · 마이 룸 공용)
function levelPickerHtml(current = 0) {
  return `<div class="level-pick-grid">${[1, 2, 3].map(lv => {
    const L = LEVEL_INFO[lv];
    return `<button class="level-pick ${current === lv ? "picked" : ""}" type="button" data-pick-level="${lv}" aria-pressed="${current === lv}">
      <span class="level-pick-name">${L.label} <small>${L.grade}</small></span>
      <span class="level-pick-task">${L.task}</span>
      <span class="level-pick-desc">${L.desc}</span>
      ${current === lv ? '<span class="level-pick-now">지금 수준</span>' : ""}
    </button>`;
  }).join("")}</div>`;
}

async function setMyLevel(level, source = "self") {
  const before = (STATE.user && STATE.user.skill_level) || 0;
  const res = await api("/api/user/level", { method: "POST", body: { level, source } });
  STATE.user = res.user;
  renderUserWidget(res.user);
  const L = LEVEL_INFO[level];
  if (before && level > before) {
    noticeToast(`난이도를 <strong>${L.label}</strong>(으)로 올렸어요! 새 수준의 학습 프로젝트를 확인해 보세요.`, "badge", 4000);
    if (window.KkangFace) KkangFace.react("wow", `${L.label}로 올라갔어요! 잘할 수 있어요`);
  } else {
    noticeToast(`내 수준을 <strong>${L.label}</strong>(으)로 정했어요. 새 수준의 학습 프로젝트를 확인해 보세요.`, "info", 3500);
  }
  window.dispatchEvent(new CustomEvent("kkang:level", { detail: { level, before } }));
  return res;
}

// 마이 룸 · 코치 창의 '내 난이도' 칸: 지금 수준 + 한 단계 올리기 + 직접 고르기 + 깡교수님 제안
async function renderLevelBox(box) {
  if (!box || !STATE.user) return;
  const cur = Number(STATE.user.skill_level) || 0;
  let sug = null;
  try { sug = await api("/api/user/level/suggestion"); } catch (e) { /* 제안이 없어도 칸은 보여준다 */ }
  const L = LEVEL_INFO[cur];
  box.innerHTML = `
    <div class="level-box-head">
      <span class="level-box-title">내 난이도</span>
      <strong class="level-box-now">${L ? `${L.label} <small>${L.task}</small>` : "레벨 테스트 전"}</strong>
    </div>
    ${sug && sug.direction ? `
      <div class="level-suggest ${sug.direction}">
        <div><strong>깡교수님 제안 · ${sug.direction === "up" ? "한 단계 올려볼까요?" : "한 단계 내려볼까요?"}</strong>
          <p>${escapeHtml(sug.reason)}</p></div>
        <div class="level-suggest-btns">
          <button class="btn btn-run" type="button" data-act="accept">${sug.direction === "up" ? "▲" : "▼"} ${escapeHtml(sug.suggested_label)}(으)로</button>
          <button class="btn btn-secondary" type="button" data-act="dismiss">지금 그대로</button>
        </div>
      </div>` : sug ? `<p class="level-note">${escapeHtml(sug.reason)}</p>` : ""}
    <div class="level-box-btns">
      ${cur && cur < 3 && !(sug && sug.direction === "up") ? `<button class="btn btn-submit" type="button" data-act="up">▲ ${LEVEL_INFO[cur + 1].label}(으)로 올리기</button>` : ""}
      <button class="btn btn-secondary" type="button" data-act="choose">${cur ? "직접 고르기" : "수준 직접 고르기"}</button>
    </div>
    <div class="level-box-picker" data-role="picker" hidden>${levelPickerHtml(cur)}</div>`;
  const reload = () => renderLevelBox(box);
  const run = async (lv, source) => {
    try {
      await setMyLevel(lv, source);
      if (typeof loadRoom === "function" && box.closest("#pane-room")) loadRoom(); else reload();
    }
    catch (err) { showToast(escapeHtml(err.message), "error"); }
  };
  const up = box.querySelector('[data-act="up"]');
  if (up) up.addEventListener("click", async () => {
    if (await kkConfirm(`난이도를 ${LEVEL_INFO[cur + 1].label}(으)로 올릴까요?`, { title: "난이도 올리기", yes: "올리기", sub: LEVEL_INFO[cur + 1].desc })) run(cur + 1, "self");
  });
  box.querySelector('[data-act="choose"]').addEventListener("click", () => {
    const p = box.querySelector('[data-role="picker"]');
    p.hidden = !p.hidden;
  });
  box.querySelectorAll("[data-pick-level]").forEach(b => b.addEventListener("click", () => {
    const lv = Number(b.dataset.pickLevel);
    if (lv !== cur) run(lv, "self");
  }));
  const accept = box.querySelector('[data-act="accept"]');
  if (accept) accept.addEventListener("click", () => run(sug.suggested, "suggestion"));
  const dismiss = box.querySelector('[data-act="dismiss"]');
  if (dismiss) dismiss.addEventListener("click", async () => {
    try { await api("/api/user/level/suggestion/dismiss", { method: "POST" }); } catch (e) { /* 무시 */ }
    reload();
  });
}

// 문제를 풀다가 난이도 조정 제안이 새로 생기면 왼쪽 아래 깡교수님이 한 번 알려준다
(function watchLevelSuggestion() {
  const ANSWER = /^\/api\/(quiz\/check|daily\/answer|tasks\/[^/]+\/submit|projects\/[^/]+\/quiz|coursework\/[^/]+\/submit|studio\/[^/]+\/steps\/\d+\/submit)$/;
  let told = "";
  window.addEventListener("kkang:api", async (e) => {
    const { path, method } = e.detail || {};
    if (method !== "POST" || !ANSWER.test(String(path || "").split("?")[0])) return;
    let sug;
    try { sug = await api("/api/user/level/suggestion"); } catch (err) { return; }
    if (!sug.direction) return;
    const key = `${sug.direction}:${sug.current}`;
    if (told === key) return;
    told = key;
    setTimeout(() => {
      if (window.CcleCcleUI && CcleCcleUI.showCoachBubble) {
        CcleCcleUI.showCoachBubble(`${escapeHtml(sug.reason)}<br><small>마이 룸 · 내 난이도에서 ${escapeHtml(sug.suggested_label)}(으)로 바꿀 수 있어요.</small>`, 9000, "level");
      }
    }, 1800);
  });
})();
