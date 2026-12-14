// src/js/ai-loading.js - AI 작업(문제 생성 · 채점 · 분석) 로딩 표시
//
// app.js 의 api() 가 요청마다 AiLoading.begin(path, method) 을 부르고, 끝나면 돌려받은 함수를 부른다.
// 아래 AI_TASKS 에 해당하는 요청일 때만 화면 위쪽에 "AI가 ~하고 있어요" 카드가 뜨고,
// 방금 누른 버튼에는 빙글 도는 표시가 붙는다. 새 AI 기능이 생기면 AI_TASKS 에 한 줄 추가하면 된다.

(function () {
  const AI_TASKS = [
    { method: "POST", re: /^\/api\/projects\/generate$/, minMs: 1500, title: "AI가 새 프로젝트를 만들고 있어요",
      steps: ["의뢰인을 찾는 중", "요구사항을 정리하는 중", "완성 코드와 과제를 준비하는 중"] },
    { method: "GET", re: /^\/api\/vocab\/[^/]+\/quiz$/, title: "AI가 문제를 만들고 있어요",
      steps: ["단어 뜻을 살펴보는 중", "헷갈리는 보기를 고르는 중"] },
    { method: "POST", re: /^\/api\/tasks\/[^/]+\/submit$/, title: "AI가 코드를 채점하고 있어요",
      steps: ["테스트 케이스를 실행하는 중", "결과를 비교하는 중", "피드백을 정리하는 중"] },
    { method: "POST", re: /^\/api\/design\/[^/]+\/grade$/, title: "AI가 설계를 채점하고 있어요",
      steps: ["선택한 설계를 확인하는 중", "흐름 순서를 검토하는 중", "피드백을 정리하는 중"] },
    { method: "POST", re: /^\/api\/projects\/[^/]+\/explain$/, title: "AI가 내 설명을 채점하고 있어요",
      steps: ["설명을 읽는 중", "핵심 개념을 확인하는 중", "점수를 매기는 중"] },
    { method: "POST", re: /^\/api\/speech\/evaluate$/, title: "AI가 말한 내용을 분석하고 있어요",
      steps: ["말한 내용을 정리하는 중", "핵심 개념을 확인하는 중", "피드백을 쓰는 중"] },
    { method: "POST", re: /^\/api\/placement$/, title: "AI가 실력을 분석하고 있어요",
      steps: ["답안을 채점하는 중", "수준을 판정하는 중", "맞춤 학습법을 고르는 중"] },
    { method: "POST", re: /^\/api\/studio\/generate$/, title: "AI가 맞춤 프로젝트를 만들고 있어요",
      steps: ["관심사를 살펴보는 중", "단계별 과제를 만드는 중", "예시 입출력을 준비하는 중"] },
    // 지금 백엔드는 후보 3개를 /api/studio/round 로 만들고, 한 칸씩 /reroll 로 다시 뽑는다
    // minMs: 서버가 빨리 답해도 화면이 그만큼 기다리는 작업은 깡교수님 로딩을 바로 띄우고 최소 그 시간 동안 보여준다
    { method: "POST", re: /^\/api\/studio\/round$/, minMs: 5000, title: "AI가 맞춤 프로젝트 후보를 만들고 있어요",
      steps: ["관심사를 살펴보는 중", "후보 프로젝트를 고르는 중", "단계별 과제를 준비하는 중"] },
    { method: "POST", re: /^\/api\/studio\/[^/]+\/reroll$/, minMs: 1500, title: "AI가 다른 후보를 뽑고 있어요",
      steps: ["새 주제를 고르는 중", "단계별 과제를 준비하는 중"] },
    { method: "POST", re: /^\/api\/studio\/[^/]+\/steps\/\d+\/submit$/, title: "AI가 코드를 채점하고 있어요",
      steps: ["테스트를 실행하는 중", "결과를 비교하는 중", "피드백을 정리하는 중"] },
    { method: "POST", re: /^\/api\/coursework\/generate$/, minMs: 1500, title: "AI가 개념 연습 과제를 만들고 있어요",
      steps: ["개념을 살펴보는 중", "과제 이야기를 쓰는 중", "시작 코드를 준비하는 중"] },
    { method: "POST", re: /^\/api\/coursework\/[^/]+\/submit$/, title: "AI가 과제를 채점하고 있어요",
      steps: ["코드를 실행하는 중", "의도와 맞는지 확인하는 중", "피드백을 정리하는 중"] },
    { method: "POST", re: /^\/api\/explanation-attempts\/[^/]+\/retry$/, title: "AI가 내 설명을 다시 채점하고 있어요",
      steps: ["설명을 읽는 중", "점수를 매기는 중"] },
    { method: "GET", re: /^\/api\/coach\/recommend$/, title: "AI가 맞춤 학습법을 고르고 있어요",
      steps: ["학습 기록을 살펴보는 중", "약한 개념을 찾는 중"] }
  ];

  const SHOW_DELAY_MS = 200;   // 이보다 빨리 끝나면 표시하지 않는다 (깜빡임 방지)
  const MIN_VISIBLE_MS = 600;  // 한 번 뜨면 최소 이만큼은 보여준다
  const STEP_MS = 1400;        // 진행 단계 문구가 바뀌는 간격

  const active = [];           // 진행 중인 AI 작업 (여러 개면 마지막 것을 보여준다)
  let card = null, shownAt = 0, showTimer = null, hideTimer = null, tickTimer = null;

  // 방금 누른 버튼 기억 (api 호출 전에 버튼이 disabled 되어 포커스가 사라지는 경우가 있어서 클릭으로 추적)
  let lastClick = { el: null, at: 0 };
  document.addEventListener("click", (e) => {
    const btn = e.target.closest && e.target.closest("button, .btn, [role=button]");
    if (btn) lastClick = { el: btn, at: Date.now() };
  }, true);

  function findTask(path, method) {
    const pathname = path.split("?")[0];
    return AI_TASKS.find(t => t.method === method && t.re.test(pathname)) || null;
  }

  function ensureCard() {
    if (card) return card;
    card = document.createElement("div");
    card.className = "ai-loading";
    card.setAttribute("role", "status");
    card.setAttribute("aria-live", "polite");
    card.innerHTML = `
      <div class="ai-loading-face"><svg data-px="bot_thinking" aria-hidden="true"></svg></div>
      <div class="ai-loading-body">
        <div class="ai-loading-title"><span data-role="title"></span><span class="ai-loading-dots" aria-hidden="true"><i>.</i><i>.</i><i>.</i></span></div>
        <div class="ai-loading-step"><span data-role="step"></span><span class="ai-loading-time" data-role="time"></span></div>
        <div class="ai-loading-bar" aria-hidden="true"><span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div>
      </div>`;
    document.body.appendChild(card);
    const svg = card.querySelector("svg[data-px]");
    if (window.CcleCcleUI && CcleCcleUI.drawPixels) CcleCcleUI.drawPixels(svg, "bot_thinking");
    return card;
  }

  function render() {
    const cur = active[active.length - 1];
    if (!cur || !card) return;
    const secs = Math.floor((Date.now() - cur.startedAt) / 1000);
    const stepIdx = Math.min(Math.floor((Date.now() - cur.startedAt) / STEP_MS), cur.task.steps.length - 1);
    card.querySelector('[data-role="title"]').textContent = cur.task.title;
    card.querySelector('[data-role="step"]').textContent = cur.task.steps[stepIdx] || "";
    card.querySelector('[data-role="time"]').textContent = secs >= 3 ? ` · ${secs}초` : "";
  }

  function show() {
    showTimer = null;
    if (!active.length) return;
    clearTimeout(hideTimer);
    ensureCard();
    render();
    if (!card.classList.contains("open")) {
      shownAt = Date.now();
      // 다음 프레임에 open → 등장 애니메이션
      requestAnimationFrame(() => card && card.classList.add("open"));
    }
    clearInterval(tickTimer);
    tickTimer = setInterval(render, 250);
  }

  function hide() {
    clearInterval(tickTimer); tickTimer = null;
    if (!card) return;
    const wait = Math.max(0, MIN_VISIBLE_MS - (Date.now() - shownAt));
    clearTimeout(hideTimer);
    hideTimer = setTimeout(() => { if (!active.length && card) card.classList.remove("open"); }, card.classList.contains("open") ? wait : 0);
  }

  function markButton(btn) {
    if (!btn || btn.classList.contains("ai-busy")) return null;
    const wasDisabled = btn.disabled;
    btn.classList.add("ai-busy");
    btn.setAttribute("aria-busy", "true");
    if ("disabled" in btn && !wasDisabled) btn.disabled = true;
    const spin = document.createElement("span");
    spin.className = "ai-btn-spin";
    spin.setAttribute("aria-hidden", "true");
    btn.prepend(spin);
    return () => {
      btn.classList.remove("ai-busy");
      btn.removeAttribute("aria-busy");
      spin.remove();
      // 우리가 막은 경우에만 다시 풀어준다 (원래 코드가 막아둔 버튼은 그대로)
      if ("disabled" in btn && !wasDisabled) btn.disabled = false;
    };
  }

  // 요청 시작 시 호출. AI 작업이 아니면 아무것도 하지 않는 함수를 돌려준다.
  function begin(path, method = "GET") {
    const task = findTask(path, method);
    if (!task) return () => {};
    const entry = { task, startedAt: Date.now() };
    active.push(entry);
    const btn = Date.now() - lastClick.at < 1500 && document.contains(lastClick.el) ? lastClick.el : null;
    const unmark = markButton(btn);
    if (!showTimer && !(card && card.classList.contains("open"))) showTimer = setTimeout(show, task.minMs ? 0 : SHOW_DELAY_MS);
    else render();

    let done = false;
    return () => {
      if (done) return;
      done = true;
      // 최소 표시 시간이 남았으면 그만큼 더 띄워 둔다 (버튼 표시는 바로 푼다)
      const left = task.minMs ? task.minMs - (Date.now() - entry.startedAt) : 0;
      if (left > 0) {
        if (unmark) unmark();
        setTimeout(() => finish(false), left);
        return;
      }
      finish(true);
    };
    function finish(unmarkNow) {
      const i = active.indexOf(entry);
      if (i >= 0) active.splice(i, 1);
      if (unmarkNow && unmark) unmark();
      if (!active.length) {
        if (showTimer) { clearTimeout(showTimer); showTimer = null; }
        hide();
      } else {
        render();
      }
    }
  }

  window.AiLoading = { begin, tasks: AI_TASKS, isAiRequest: (p, m) => !!findTask(p, m || "GET") };
})();
