// static/js/mentor.js - AI 깡쌤 학습 멘토
// 공부하는 동안 오른쪽 아래에 떠 있다가, 질문에 답하고(개념 · 오류 메시지),
// 퀴즈를 틀리거나 코드 과제가 실패하거나 단어를 '몰라요' 하면 먼저 말을 걸어 도와준다.
// 학습 결과에 따라 표정과 말투가 바뀐다:
//   정답 → 기쁨(연속 정답이면 놀람) · 오답 → 걱정 · 연속 오답 → 격려 · 답을 찾는 중 → 생각
// 서버: POST /api/mentor (지금은 규칙 기반, AI를 켜면 Qwen 이 답한다 — app/ai/mentor.py)
(() => {
  const AUTO_KEY = "kkang_mentor_auto";
  const PANE_NAMES = {
    "pane-daily": "하루 3제", "pane-vocab": "개념 단어장", "pane-project": "가상 프로젝트", "pane-algo": "알고리즘",
    "pane-ds": "자료구조", "pane-design": "설계 시뮬레이터", "pane-notes": "오답 노트", "pane-coach": "깡쌤 코치", "pane-room": "마이 룸"
  };
  const CHIPS = {
    "": ["오늘 뭘 공부하면 좋을까요?", "리스트랑 딕셔너리 차이?", "for랑 while 언제 써요?"],
    "pane-algo": ["이진 탐색은 왜 빨라요?", "재귀가 뭐예요?", "정렬은 어떻게 공부해요?"],
    "pane-ds": ["큐랑 스택 차이?", "집합은 언제 써요?", "딕셔너리는 왜 빨라요?"],
    "pane-vocab": ["enumerate는 언제 써요?", "split이랑 join 차이?", "외운 단어 오래 기억하는 법"],
    "pane-project": ["IndexError가 나요", "이 코드 어떻게 읽어요?", "deque가 뭐예요?"],
    "pane-design": ["어떤 그릇을 고를지 모르겠어요", "흐름도 순서 정하는 법", "큐랑 스택 차이?"],
    "pane-daily": ["틀린 문제 다시 보는 법", "for랑 while 언제 써요?", "리스트 인덱스가 헷갈려요"],
    "pane-notes": ["같은 걸 자꾸 틀려요", "KeyError가 뭐예요?", "오답 노트 활용법"],
  };
  // 표정(픽셀 아트 이름) · 말투
  const FACES = { idle: "bot", think: "bot_thinking", good: "bot_celebrate", wow: "bot_wow", wrong: "bot_worried", again: "bot_encourage" };
  const PRAISE = ["정답! 이해가 쏙쏙 되고 있어요 👏", "좋아요! 그 감각 그대로 가요 ✨", "맞았어요! 왜 맞았는지 한 번 더 떠올려 보면 완벽 😎", "정확해요! 다음 문제도 이 기세로 🚀"];
  const STREAK_PRAISE = ["연속 정답! 완전히 감 잡았네요 🔥", "와, 계속 맞히고 있어요! 이제 어려운 문제도 도전해볼까요? 🤩"];
  const COMEBACK = "방금 틀렸던 걸 이겨냈어요! 이렇게 다시 맞히는 게 진짜 실력이에요 💪";
  const WRONG_HEAD = ["❌ 아쉬워요! 같이 볼까요?", "😥 또 헷갈렸네요. 괜찮아요, 천천히 봐요", "💪 힘내요! 개념부터 차근차근 다시 봐요"];
  const WRONG_PEEK = ["아쉬워요! 왜 틀렸는지 같이 볼까요?", "괜찮아요, 헷갈리는 게 당연해요. 같이 봐요!", "연속으로 어렵죠? 쉬운 설명부터 다시 해줄게요 💪"];

  const $ = (id) => document.getElementById(id);
  let lastPane = null;
  let lastHelp = 0;
  let lastPraise = 0;
  let busy = false;
  let wrongStreak = 0;
  let rightStreak = 0;
  let moodTimer = null;

  const autoOn = () => { try { return localStorage.getItem(AUTO_KEY) !== "off"; } catch (e) { return true; } };
  const isOpen = () => !$("mentor-panel").hidden;
  const curPane = () => {
    const w = document.querySelector(".app-window.open.focused:not(.minimized)");
    return (w && w.dataset.app) || "";
  };
  const esc = (s) => (typeof escapeHtml === "function" ? escapeHtml(s) : String(s ?? ""));
  const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
  const draw = (root) => { if (window.CcleCcleUI) CcleCcleUI.drawAllPixels(root); };

  // 표정 바꾸기: 멘토 버튼 · 창 머리 · 바탕화면 깡쌤 모두. 잠시 뒤 기본 얼굴로
  function setMood(mood, holdMs = 7000) {
    const face = FACES[mood] || "bot";
    document.querySelectorAll("#mentor-btn svg, .mentor-head svg, #desk-coach-bot svg").forEach(svg => {
      svg.dataset.px = face;
      if (window.CcleCcleUI) CcleCcleUI.drawPixels(svg, face);
    });
    ["mentor", "desk-coach"].forEach(id => {
      const el = $(id);
      if (!el) return;
      el.classList.remove("mood-good", "mood-wrong");
      void el.offsetWidth;   // 애니메이션 다시 시작
      if (mood === "good" || mood === "wow") el.classList.add("mood-good");
      if (mood === "wrong" || mood === "again") el.classList.add("mood-wrong");
    });
    clearTimeout(moodTimer);
    if (mood !== "idle" && holdMs) moodTimer = setTimeout(() => setMood("idle", 0), holdMs);
  }

  function scrollLog() { const log = $("mentor-log"); log.scrollTop = log.scrollHeight; }

  function addMe(text) {
    const div = document.createElement("div");
    div.className = "mentor-msg me";
    div.textContent = text;
    $("mentor-log").appendChild(div);
    scrollLog();
  }

  // tone: idle(기본) · wrong(오답) · again(연속 오답) · good(정답)
  function addBot(r, head, tone = "idle") {
    const div = document.createElement("div");
    div.className = `mentor-msg bot tone-${tone}`;
    const face = FACES[tone === "good" && rightStreak >= 3 ? "wow" : tone] || "bot";
    div.innerHTML = `
      <svg class="mentor-face" data-px="${face}" aria-hidden="true"></svg>
      ${head ? `<div class="mentor-ctx">${esc(head)}</div>` : ""}
      <p>${esc(r.message).replace(/\n/g, "<br>")}</p>
      ${(r.tips || []).length ? `<ul>${r.tips.map(t => `<li>${esc(t).replace(/\n/g, "<br>")}</li>`).join("")}</ul>` : ""}
      ${r.question ? `<p class="mentor-q">🤔 ${esc(r.question)}</p>` : ""}
      ${(r.actions || []).length ? `<div class="mentor-acts">${r.actions.map((a, i) => `<button type="button" class="btn btn-secondary" data-act="${i}">${esc(a.label)}</button>`).join("")}</div>` : ""}
      ${r.engine && r.engine !== "rule" ? `<small class="mentor-eng">${esc(r.engine)}</small>` : ""}`;
    div.querySelectorAll("[data-act]").forEach(b => b.addEventListener("click", () => {
      const a = r.actions[Number(b.dataset.act)];
      if (a && a.open && typeof openTarget === "function") openTarget(a.open);
    }));
    $("mentor-log").appendChild(div);
    draw(div);
    scrollLog();
    return div;
  }

  function addTyping() {
    const div = document.createElement("div");
    div.className = "mentor-msg bot typing";
    div.innerHTML = `<svg class="mentor-face" data-px="bot_thinking" aria-hidden="true"></svg><p>깡쌤이 생각 중이에요<span>.</span><span>.</span><span>.</span></p>`;
    $("mentor-log").appendChild(div);
    draw(div);
    scrollLog();
    return div;
  }

  function showPeek(text, tone) {
    if (isOpen()) return;
    const p = $("mentor-peek");
    const face = FACES[tone === "good" && rightStreak >= 3 ? "wow" : tone] || "bot";
    p.className = `mentor-peek tone-${tone}`;
    p.innerHTML = `<svg class="mentor-face" data-px="${face}" aria-hidden="true"></svg>
      <span><strong>깡쌤</strong> ${esc(text)}${tone === "good" ? "" : ' <span class="mentor-peek-go">눌러서 보기 ▶</span>'}</span>`;
    draw(p);
    p.hidden = false;
    if (tone !== "good") $("mentor-dot").hidden = false;
    clearTimeout(showPeek.timer);
    showPeek.timer = setTimeout(() => { p.hidden = true; }, tone === "good" ? 3500 : 9000);
  }

  function renderChips() {
    const pane = curPane();
    $("mentor-pane").textContent = PANE_NAMES[pane] ? `· ${PANE_NAMES[pane]}` : "";
    const box = $("mentor-chips");
    box.dataset.pane = pane;
    box.innerHTML = (CHIPS[pane] || CHIPS[""]).map(c => `<button type="button" class="mentor-chip">${esc(c)}</button>`).join("");
    box.querySelectorAll(".mentor-chip").forEach(b => b.addEventListener("click", () => send(b.textContent)));
  }

  async function call(payload) {
    return api("/api/mentor", { method: "POST", body: { pane: curPane(), ...payload } });
  }

  async function send(text) {
    text = (text || "").trim();
    if (!text || busy) return;
    busy = true;
    addMe(text);
    $("mentor-input").value = "";
    const typing = addTyping();
    setMood("think", 0);
    try {
      addBot(await call({ event: "ask", question: text }));
      setMood("idle", 0);
    } catch (err) {
      addBot({ message: err.message || "잠깐 연결이 안 됐어요. 다시 물어봐 주세요." }, "", "wrong");
      setMood("wrong");
    } finally {
      typing.remove();
      busy = false;
    }
  }

  function open() {
    $("mentor-panel").hidden = false;
    $("mentor-peek").hidden = true;
    $("mentor-dot").hidden = true;
    $("mentor-btn").setAttribute("aria-expanded", "true");
    $("mentor").classList.add("open");
    renderChips();
    const pane = curPane();
    // 처음 열거나 다른 창으로 옮겨 왔으면 그 창의 공부 방법부터
    if (pane !== lastPane) {
      lastPane = pane;
      call({ event: "pane" }).then(r => addBot(r, PANE_NAMES[pane] ? `📍 ${PANE_NAMES[pane]}` : "👋 안녕하세요!")).catch(() => {});
    }
    setTimeout(() => $("mentor-input").focus(), 50);
  }

  function close() {
    $("mentor-panel").hidden = true;
    $("mentor-btn").setAttribute("aria-expanded", "false");
    $("mentor").classList.remove("open");
  }

  // 틀렸을 때: 표정은 늘 바뀌고, 자동 도움이 켜져 있으면 8초에 한 번 먼저 설명해준다
  async function onWrong(payload, peekOverride) {
    wrongStreak += 1;
    rightStreak = 0;
    const lvl = Math.min(wrongStreak, 3) - 1;
    const tone = wrongStreak >= 3 ? "again" : "wrong";
    setMood(tone);
    if (!payload || !autoOn() || Date.now() - lastHelp < 8000) return;
    lastHelp = Date.now();
    try {
      const r = await call(payload);
      if (wrongStreak >= 3) r.tips = ["잠깐 쉬었다 와도 괜찮아요. 개념 레슨을 먼저 보고 오면 훨씬 쉬워져요.", ...(r.tips || [])].slice(0, 3);
      addBot(r, WRONG_HEAD[lvl], tone);
      showPeek(peekOverride || WRONG_PEEK[lvl], tone);
    } catch (e) { /* 멘토링 실패는 학습을 막지 않는다 */ }
  }

  // 맞았을 때: 기뻐하는 표정 + 짧은 칭찬 (서버 호출 없음, 너무 자주 말하지 않게)
  function onRight(quiet = false) {
    const comeback = wrongStreak > 0;
    rightStreak += 1;
    wrongStreak = 0;
    setMood(rightStreak >= 3 ? "wow" : "good", 4000);
    if (quiet || !autoOn()) return;
    if (!comeback && Date.now() - lastPraise < 12000) return;
    lastPraise = Date.now();
    const text = comeback ? COMEBACK : rightStreak >= 3 ? pick(STREAK_PRAISE) : pick(PRAISE);
    if (isOpen()) addBot({ message: text }, "", "good");
    else showPeek(text, "good");
  }

  window.addEventListener("kkang:api", (e) => {
    const { path = "", method, body = {}, data } = e.detail || {};
    if (method !== "POST" || !data || path === "/api/mentor") return;
    if (path === "/api/quiz/check" || path === "/api/daily/answer") {
      if (data.correct) onRight();
      else onWrong({ event: "quiz_wrong", ref: body.ref || data.ref || "", choice: body.choice });
    } else if (/^\/api\/tasks\/[^/]+\/submit$/.test(path)) {
      if (data.passed) { onRight(); return; }
      const taskId = decodeURIComponent(path.split("/")[3]);
      const failed = (data.results || []).filter(r => !r.ok && !r.hidden).slice(0, 2)
        .map(r => `${r.call} → 기대 ${r.expected}, 내 결과 ${r.got}`).join(" / ");
      onWrong({ event: "task_fail", task_id: taskId, code: body.code || "", concept: data.concept || "",
        error: `${data.message || ""} ${data.output || ""} ${failed}`.slice(0, 3500) }, "코드가 아직 안 돌아가요. 어디서 막혔는지 같이 찾아봐요!");
    } else if (/^\/api\/vocab\/[^/]+\/review$/.test(path)) {
      if (body.known) onRight(true);
      else onWrong({ event: "vocab_unknown", word_id: decodeURIComponent(path.split("/")[3]) }, "헷갈리는 단어, 쉽게 풀어서 알려줄게요.");
    } else if (/^\/api\/design\/[^/]+\/grade$/.test(path)) {
      if (data.passed) onRight(); else onWrong(null);
    } else if (/^\/api\/projects\/[^/]+\/explain$/.test(path)) {
      if (data.passed) onRight(); else onWrong(null);
    } else if (path === "/api/speech/evaluate") {
      if (data.score >= 75) onRight(); else if (data.score < 55) onWrong(null);
    }
  });

  document.addEventListener("DOMContentLoaded", () => {
    if (!$("mentor")) return;
    draw($("mentor"));
    $("mentor-btn").addEventListener("click", () => (isOpen() ? close() : open()));
    $("mentor-close").addEventListener("click", close);
    $("mentor-peek").addEventListener("click", open);
    $("mentor-form").addEventListener("submit", (e) => { e.preventDefault(); send($("mentor-input").value); });
    const autoBtn = $("mentor-auto");
    const paintAuto = () => {
      autoBtn.textContent = autoOn() ? "자동 도움 ON" : "자동 도움 OFF";
      autoBtn.setAttribute("aria-pressed", String(autoOn()));
    };
    autoBtn.addEventListener("click", () => {
      try { localStorage.setItem(AUTO_KEY, autoOn() ? "off" : "on"); } catch (e) { /* 무시 */ }
      paintAuto();
    });
    paintAuto();
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && isOpen()) close(); });
    // 다른 창을 누르면 추천 질문을 그 창에 맞게
    document.addEventListener("pointerup", (e) => {
      if (!isOpen() || e.target.closest("#mentor")) return;
      setTimeout(() => { if ($("mentor-chips").dataset.pane !== curPane()) renderChips(); }, 50);
    });
  });

  // 다른 화면(바탕화면 깡쌤 등)에서 멘토 열기
  window.KkangMentor = { open, ask: (q) => { open(); send(q); }, setMood };
})();
