// static/js/learn.js - 학습 메뉴
// 하루 3제 · 개념 단어장 · 가상 프로젝트(Top-down) · 알고리즘 모드 · 자료구조 모드 · 설계 시뮬레이터
// app.js의 STATE / api / escapeHtml / fmt / showToast / applyRewardResponse / showModal / openPane 을 사용한다.

const LEARN = {
  pending: null,          // 다른 창에서 '바로 열기'를 눌렀을 때 열어야 할 대상 { kind, id, step, task }

  // 하루 3제
  daily: null,

  // 개념 단어장
  vocab: null,
  vocabMode: "card",      // card / quiz / list
  vocabFilter: "all",     // all / wrong / mine / mastered / 카테고리 id
  vocabIdx: 0,
  vocabFlipped: false,

  // 알고리즘 / 자료구조 레슨
  lessons: { algo: null, ds: null },
  current: { algo: null, ds: null },
  step: { algo: "concept", ds: "concept" },
  traceTimer: null,
  sims: {},

  // 설계 시뮬레이터
  designList: null,
  design: null,
  designPicks: [],
  designFlow: [],
  designResult: null,

  // 가상 프로젝트
  projects: null,
  project: null,
  projectStep: "brief",
  projectTaskIdx: 0,
  brief: null,
  genTheme: "any",
  genLevel: 0
};

const FLOW_KIND_LABEL = { start: "시작", end: "끝", io: "입력/출력", process: "처리", decision: "판단" };
const DAILY_LABELS = ["① 개념 단어", "② 알고리즘·자료구조", "③ 설계"];
const LEVEL_NAME = { 1: "하", 2: "중", 3: "상" };

// 난이도 배지: 상 / 중 / 하
function levelBadge(level, prefix = "난이도 ") {
  const lv = Math.max(1, Math.min(3, Number(level) || 1));
  return `<span class="level-badge lv-${lv}" title="난이도 ${LEVEL_NAME[lv]}">${prefix}${LEVEL_NAME[lv]}</span>`;
}

/* --------------------------------------------------------
   모르는 단어 → 내 단어장에 추가 (퀴즈 · 과제 · 설계 화면 공용)
   -------------------------------------------------------- */
function selectedTextIn(el) {
  const sel = window.getSelection && window.getSelection();
  if (!sel || sel.isCollapsed || !el) return "";
  const node = sel.anchorNode && (sel.anchorNode.nodeType === 1 ? sel.anchorNode : sel.anchorNode.parentElement);
  return node && el.contains(node) ? sel.toString().trim().slice(0, 40) : "";
}

function addWordButton(source) {
  // 개념 단어장의 [＋ 내 단어 추가]와 같은 초록 버튼으로 통일
  return `<button class="btn btn-run addword-btn" type="button" data-addword="${escapeHtml(source || "")}" title="모르는 단어를 드래그해서 고른 뒤 누르면 그 단어가 바로 들어가요">＋ 내 단어 추가</button>`;
}

// 화면 안의 [모르는 단어 추가] 버튼을 연결한다
function bindAddWord(root) {
  root.querySelectorAll("[data-addword]").forEach(btn => {
    if (btn.dataset.bound) return;
    btn.dataset.bound = "1";
    // 버튼을 누르는 순간 선택이 풀리지 않도록 미리 기억
    let picked = "";
    btn.addEventListener("pointerdown", () => { picked = selectedTextIn(root); });
    btn.addEventListener("click", () => openAddWord({ term: picked || selectedTextIn(root), source: btn.dataset.addword }));
  });
}

let addWordSetup = false;
function openAddWord({ term = "", source = "" } = {}) {
  const modal = document.getElementById("addword-modal");
  const form = document.getElementById("addword-form");
  const termEl = document.getElementById("addword-term");
  const meanEl = document.getElementById("addword-meaning");
  const noteEl = document.getElementById("addword-note");
  const matchEl = document.getElementById("addword-match");
  const errEl = document.getElementById("addword-error");
  if (!addWordSetup) {
    addWordSetup = true;
    let timer = null;
    const lookup = async () => {
      const q = termEl.value.trim();
      matchEl.hidden = true;
      if (q.length < 2) return;
      try {
        const res = await api(`/api/vocab/lookup?q=${encodeURIComponent(q)}`);
        if (res.match && termEl.value.trim() === q) {
          matchEl.hidden = false;
          matchEl.innerHTML = `단어장에 이미 <strong>${escapeHtml(res.match.term)}</strong>이(가) 있어요 — ${escapeHtml(res.match.meaning)}
            <button class="btn-clear" type="button" data-act="open-match">카드 보기 ▶</button>`;
          matchEl.querySelector('[data-act="open-match"]').addEventListener("click", () => {
            modal.classList.remove("open");
            openTarget({ kind: "vocab", id: res.match.id });
          });
          if (!meanEl.value) meanEl.value = res.match.meaning;
        }
      } catch (e) { /* 찾기 실패는 무시 */ }
    };
    termEl.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(lookup, 350); });
    document.getElementById("btn-close-addword").addEventListener("click", () => modal.classList.remove("open"));
    modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.remove("open"); });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      errEl.textContent = "";
      try {
        const res = await api("/api/vocab/custom", { method: "POST", body: {
          term: termEl.value.trim(), meaning: meanEl.value.trim(), note: noteEl.value.trim(), source: form.dataset.source || ""
        } });
        modal.classList.remove("open");
        showToast(`'${escapeHtml(res.word.term)}'을(를) 내 단어장에 넣었어요! ${res.generated ? "AI가 작성한 뜻을 확인해 주세요." : "개념 단어장 > 내 단어에서 외워요."}`, "success");
        // 단어장에서 바로 보이게 '내 단어' 탭으로
        LEARN.vocabMode = "mine";
        LEARN.vocabIdx = 0;
        LEARN.vocabFlipped = false;
        if (LEARN.vocab) loadVocab(true);
      } catch (err) {
        errEl.textContent = err.message;
      }
    });
  }
  form.reset();
  form.dataset.source = source || "";
  errEl.textContent = "";
  matchEl.hidden = true;
  termEl.value = term || "";
  document.getElementById("addword-source").textContent = source ? `어디서: ${source}` : "";
  modal.classList.add("open");
  setTimeout(() => (term ? meanEl : termEl).focus(), 50);
  if (term) termEl.dispatchEvent(new Event("input"));
}

function initLearning() {
  document.querySelectorAll("#vocab-mode-nav [data-vmode]").forEach(btn => {
    btn.addEventListener("click", () => {
      LEARN.vocabMode = btn.dataset.vmode;
      LEARN.vocabFlipped = false;
      renderVocab();
    });
  });
  // 단어 카드: Space = 뒤집기, ← / → = 이전 / 다음
  document.addEventListener("keydown", (e) => {
    const pane = document.getElementById("pane-vocab");
    const active = document.activeElement;
    if (!pane.classList.contains("active") || LEARN.vocabMode !== "card" || !LEARN.vocab) return;
    if (active && /^(INPUT|TEXTAREA|SELECT)$/.test(active.tagName)) return;
    if (e.key === " ") { e.preventDefault(); LEARN.vocabFlipped = !LEARN.vocabFlipped; renderVocabCard(); }
    else if (e.key === "ArrowRight") { LEARN.vocabIdx += 1; LEARN.vocabFlipped = false; renderVocabCard(); }
    else if (e.key === "ArrowLeft") { LEARN.vocabIdx -= 1; LEARN.vocabFlipped = false; renderVocabCard(); }
  });
}

/* ========================================================
   공통 도구: 힌트 · 파이썬 편집기 · 객관식 카드 · 코드 실행기 · 과제 채점기
   ======================================================== */
function codeBlock(code) {
  return `<pre class="hint-pre learn-code">${escapeHtml(code)}</pre>`;
}

function isHintUnlocked(scope, targetId, level) {
  return (STATE.unlockedHints[`${scope}:${targetId}`] || []).includes(level);
}

// 단계별 힌트: 1단계 방향 잡기 → 2단계 개념(1단계보다 자세히) → 3단계 자세히(2단계보다 더)
const HINT_STEPS = [
  { lv: 1, name: "방향 잡기" },
  { lv: 2, name: "개념" },
  { lv: 3, name: "자세히" }
];
function hintStepLabel(lv, extra = "") {
  const s = HINT_STEPS[lv - 1];
  return `${lv}단계 힌트 <small>${s.name}${extra ? ` · ${extra}` : ""}</small>`;
}
// 저장된 힌트 목록(최대 3개)을 1 · 2 · 3단계 버튼으로 보여준다. 없는 단계는 '준비 중' 안내
//   (힌트 내용은 백엔드가 채운다. 프론트는 버튼과 보여주기만 담당)
function hintLadderHtml(hints) {
  const list = (Array.isArray(hints) ? hints : [hints]).filter(h => h !== undefined && h !== null && String(h).trim() !== "");
  return `<div class="hint-ladder">
    <div class="hint-ladder-btns">${HINT_STEPS.map(s => `<button class="hint-req-btn" type="button" data-hint-lv="${s.lv}" aria-expanded="false">${hintStepLabel(s.lv)}</button>`).join("")}</div>
    <div class="game-hint-box hint-ladder-body" data-role="hint-body" hidden></div>
    ${HINT_STEPS.map(s => `<template data-hint-tpl="${s.lv}">${list[s.lv - 1] !== undefined ? fmt(String(list[s.lv - 1]))
      : `<span class="text-dim">이 문제에는 아직 ${s.lv}단계 힌트가 없어요. ${s.lv > 1 ? "앞 단계 힌트를 먼저 참고해 보세요." : ""}</span>`}</template>`).join("")}
  </div>`;
}
// 힌트 단계 버튼: 누르면 그 단계 힌트를 보여주고, 같은 버튼을 다시 누르면 닫는다
document.addEventListener("click", (e) => {
  const btn = e.target.closest(".hint-ladder [data-hint-lv]");
  if (!btn) return;
  const root = btn.closest(".hint-ladder");
  const body = root.querySelector('[data-role="hint-body"]');
  const lv = btn.dataset.hintLv;
  const open = btn.classList.contains("active");
  root.querySelectorAll("[data-hint-lv]").forEach(b => { b.classList.remove("active"); b.setAttribute("aria-expanded", "false"); });
  if (open) { body.hidden = true; return; }
  btn.classList.add("active");
  btn.setAttribute("aria-expanded", "true");
  body.innerHTML = `<strong>${lv}단계 힌트 · ${HINT_STEPS[lv - 1].name}</strong><div>${root.querySelector(`[data-hint-tpl="${lv}"]`).innerHTML}</div>`;
  body.hidden = false;
});

// 힌트는 무제한 (힌트권 없음): 연 적 있으면 '다시 보기'
function hintCostLabel(scope, targetId, level) {
  return isHintUnlocked(scope, targetId, level) ? "다시 보기" : "보기";
}

async function unlockHint(scope, targetId, level) {
  const res = await api("/api/hints/unlock", { method: "POST", body: { scope, target_id: targetId, level } });
  const key = `${scope}:${targetId}`;
  if (!STATE.unlockedHints[key]) STATE.unlockedHints[key] = [];
  if (!STATE.unlockedHints[key].includes(level)) STATE.unlockedHints[key].push(level);
  if (res.user) {
    STATE.user = res.user;
    renderUserWidget(res.user);
  }
  return res.hint;
}

// 파이썬 편집기: Tab = 4칸, Enter = 윗줄 들여쓰기 유지 (콜론으로 끝나면 4칸 더)
function attachPythonEditor(textarea) {
  attachTabIndent(textarea);
  textarea.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.isComposing || e.shiftKey || e.ctrlKey || e.metaKey) return;
    const start = textarea.selectionStart;
    const before = textarea.value.slice(0, start);
    const line = before.slice(before.lastIndexOf("\n") + 1);
    let indent = (line.match(/^[ \t]*/) || [""])[0];
    if (/:\s*$/.test(line)) indent += "    ";
    e.preventDefault();
    textarea.setRangeText("\n" + indent, start, textarea.selectionEnd, "end");
    textarea.dispatchEvent(new Event("input"));
  });
}

function fitEditorHeight(textarea, minLines = 6, maxLines = 24) {
  const lines = Math.min(maxLines, Math.max(minLines, textarea.value.split("\n").length + 1));
  textarea.closest(".editor-container").style.height = `${lines * 22 + 28}px`;
}

/**
 * 객관식 카드 (하루 3제 · 레슨 퀴즈 · 단어 퀴즈 공용)
 * onAnswer(choice) → { correct, answer, explain } 를 돌려주는 async 함수
 */
function renderQuizCard(box, quiz, { label = "", answered = null, onAnswer, open = null, note = "" }) {
  box.classList.add("card", "quiz-card");
  box.innerHTML = `
    <div class="quiz-card-head">
      ${label ? `<span class="code-mission-badge">${escapeHtml(label)}</span>` : ""}
      ${quiz.title ? `<span class="concept-pill">${escapeHtml(quiz.title)}</span>` : ""}
      ${note ? `<span class="cleared-tag">${escapeHtml(note)}</span>` : ""}
    </div>
    <div class="tracer-question-banner">${escapeHtml(quiz.question)}</div>
    ${quiz.code ? codeBlock(quiz.code) : ""}
    <div class="tracer-options-grid quiz-options"></div>
  `;
  const grid = box.querySelector(".quiz-options");
  let locked = false;

  quiz.options.forEach((opt, i) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "tracer-option-card";
    card.innerHTML = `<span class="opt-no">${i + 1}.</span><span>${escapeHtml(opt)}</span>`;
    card.addEventListener("click", () => choose(i));
    grid.appendChild(card);
  });

  // 정답 · 오답은 보기 색으로만 표시한다 (아래 해설 칸 없음)
  const reveal = (choice, res) => {
    locked = true;
    grid.querySelectorAll(".tracer-option-card").forEach((c, idx) => {
      c.disabled = true;
      if (idx === res.answer) c.classList.add("correct");
      else if (idx === choice) c.classList.add("wrong");
    });
  };

  // 오답일 때만: 닫기 전까지 남아 있는 메모지 (정답 · 해설 · 관련 학습)
  const missNote = (choice, res) => {
    const wrongPick = choice >= 0 && choice < quiz.options.length ? quiz.options[choice] : "";
    const memo = CcleCcleUI.fx.miss(box, {
      title: `아쉬워요! 정답은 ${res.answer + 1}번`,
      html: `
        ${res.explain ? `<p>${fmt(res.explain)}</p>` : ""}
        ${wrongPick ? `<p class="miss-sub">고른 답 <strong>${escapeHtml(wrongPick)}</strong>은(는) 오답 노트에 모아뒀어요.</p>` : ""}
        <div class="miss-actions">
          ${open ? '<button class="btn btn-secondary quiz-open-link" type="button">관련 학습 열기 ▶</button>' : ""}
          ${addWordButton(quiz.title || "퀴즈")}
        </div>`
    });
    const link = memo.querySelector(".quiz-open-link");
    if (link) link.addEventListener("click", () => openTarget(open));
    bindAddWord(memo);
  };

  async function choose(i) {
    if (locked) return;
    locked = true;
    try {
      const res = await onAnswer(i);
      reveal(i, res);
      if (!res.correct) missNote(i, res);
    } catch (err) {
      locked = false;
      showToast(escapeHtml(err.message), "error");
    }
  }

  if (answered) reveal(answered.choice, answered);
}

async function checkQuiz(ref, choice, revision) {
  const res = await api("/api/quiz/check", { method: "POST", body: { ref, choice, revision } });
  applyRewardResponse(res, res.first_clear ? "퀴즈 첫 정답!" : null);
  if (!res.correct) loadWrongNotes();
  return res;
}

// 직접 고쳐서 실행해볼 수 있는 코드 상자
function mountCodeRunner(box, code, { title = "핵심 코드", note = "코드를 바꿔서 실행해봐도 돼요." } = {}) {
  box.innerHTML = `
    <div class="code-mission runner-box">
      <div class="code-mission-head">
        <span class="code-mission-badge">${escapeHtml(title)}</span>
        <small class="text-dim">${escapeHtml(note)}</small>
      </div>
      <div class="editor-container code-mission-editor"><textarea class="code-textarea" spellcheck="false" aria-label="${escapeHtml(title)}"></textarea></div>
      <div class="code-mission-actions">
        <button class="btn btn-secondary" data-act="reset" type="button">원래대로</button>
        <span class="spacer"></span>
        <button class="btn btn-run" data-act="run" type="button">▶ 실행</button>
      </div>
      <div class="terminal-card runner-terminal">
        <div class="terminal-header"><span class="terminal-tag">실행 결과</span></div>
        <div class="terminal-content" data-role="out">&gt; [실행]을 누르면 결과가 여기에 나와요.</div>
      </div>
    </div>
  `;
  const textarea = box.querySelector("textarea");
  const out = box.querySelector('[data-role="out"]');
  textarea.value = code;
  attachPythonEditor(textarea);
  fitEditorHeight(textarea, 6, 30);
  box.querySelector('[data-act="reset"]').addEventListener("click", () => {
    textarea.value = code;
    CcleCcleUI.clearError(textarea);
  });
  box.querySelector('[data-act="run"]').addEventListener("click", async () => {
    out.className = "terminal-content";
    out.textContent = "> 실행 중...";
    try {
      const data = await api("/api/run", { method: "POST", body: { code: textarea.value } });
      if (data.success) {
        CcleCcleUI.clearError(textarea);
        out.className = "terminal-content success";
        out.textContent = data.output ? data.output : "(출력 내용 없음)";
      } else {
        out.className = "terminal-content error";
        out.textContent = `[${data.concept || "오류"}] ${data.message}${data.output ? `\n\n[오류 전까지 출력]\n${data.output}` : ""}`;
        CcleCcleUI.markError(textarea, data.line, data.concept, data.message);
      }
    } catch (err) {
      out.className = "terminal-content error";
      out.textContent = `서버 통신 오류: ${err.message}`;
    }
  });
}

function draftKey(taskId) {
  return `pystep_${APP_CONFIG.USE_MOCK ? "mock" : "live"}_${STATE.user.id}_draft_${taskId}`;
}

// 코드 과제: 예시 테스트 + 숨은 테스트로 채점, 첫 통과 보상
function mountTaskEditor(box, task, { onPassed } = {}) {
  const rewardTag = () => task.cleared
    ? '<span class="cleared-tag">✓ 통과함</span>'
    : `<span class="reward-tag">첫 통과 +${task.exp} EXP</span>`;
  box.innerHTML = `
    <div class="code-mission task-box">
      <div class="code-mission-head">
        <span class="code-mission-badge">코드 과제</span>
        <strong>${escapeHtml(task.title)}</strong>
        <span data-role="tag">${rewardTag()}</span>
      </div>
      <p class="code-mission-inst">${fmt(task.desc)}</p>
      ${task.rules.length ? `<ul class="task-rules">${task.rules.map(r => `<li>${escapeHtml(r)}</li>`).join("")}</ul>` : ""}
      <div class="task-examples">
        <strong>예시 테스트</strong>
        ${task.examples.map(e => `<code>${escapeHtml(e.call)} → ${escapeHtml(e.expected)}</code>`).join("")}
        <small class="text-dim">+ 숨은 테스트 ${task.hidden_count}개로 함께 채점해요</small>
      </div>
      <div class="editor-container code-mission-editor"><textarea class="code-textarea" spellcheck="false" aria-label="과제 코드 입력"></textarea></div>
      <div class="code-mission-actions">
        ${HINT_STEPS.map(s => `<button class="hint-req-btn" data-hint="${s.lv}" type="button">${hintStepLabel(s.lv)}</button>`).join("")}
        <span class="spacer"></span>
        <button class="btn btn-secondary" data-act="reset" type="button">초기화</button>
        <button class="btn btn-secondary" data-act="run" type="button">▶ 실행만</button>
        <button class="btn btn-submit" data-act="check" type="button">채점하기</button>
      </div>
      <div class="game-hint-box" data-role="hint" style="display:none;"></div>
      <div class="code-mission-result" data-role="result" style="display:none;"></div>
    </div>
  `;

  const textarea = box.querySelector("textarea");
  const hintBox = box.querySelector('[data-role="hint"]');
  const resultBox = box.querySelector('[data-role="result"]');
  const checkBtn = box.querySelector('[data-act="check"]');
  let draft = null;
  try { draft = localStorage.getItem(draftKey(task.id)); } catch (e) { /* 저장소 차단 환경 */ }
  textarea.value = draft || task.starter;
  attachPythonEditor(textarea);
  fitEditorHeight(textarea, 8, 26);
  // 출근길에 중간에 끊겨도 이어서 쓸 수 있게 이 기기에 임시 저장
  textarea.addEventListener("input", () => {
    try { localStorage.setItem(draftKey(task.id), textarea.value); } catch (e) { /* 무시 */ }
  });

  box.querySelectorAll("[data-hint]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const level = Number(btn.dataset.hint);
      // 같은 단계를 다시 누르면 닫는다
      if (btn.classList.contains("active")) { btn.classList.remove("active"); hintBox.style.display = "none"; return; }
      box.querySelectorAll("[data-hint]").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      hintBox.style.display = "block";
      try {
        const hint = await unlockHint("task", task.id, level);
        hintBox.innerHTML = `<strong>${escapeHtml(hint.title)}</strong><pre class="hint-pre">${escapeHtml(hint.message)}</pre>`;
      } catch (err) {
        hintBox.innerHTML = `<strong>힌트를 열 수 없어요</strong><br>${escapeHtml(err.message)}`;
      }
    });
  });

  box.querySelector('[data-act="reset"]').addEventListener("click", async () => {
    if (!(await kkConfirm("코드를 처음 상태로 되돌릴까요?", { title: "코드 초기화", yes: "되돌리기", sub: "지금 작성한 코드는 지워져요.", danger: true }))) return;
    textarea.value = task.starter;
    try { localStorage.removeItem(draftKey(task.id)); } catch (e) { /* 무시 */ }
    resultBox.style.display = "none";
    CcleCcleUI.clearError(textarea);
  });

  box.querySelector('[data-act="run"]').addEventListener("click", async () => {
    resultBox.style.display = "block";
    resultBox.className = "code-mission-result";
    resultBox.textContent = "실행 중...";
    try {
      const data = await api("/api/run", { method: "POST", body: { code: textarea.value } });
      if (data.success) {
        CcleCcleUI.clearError(textarea);
        resultBox.innerHTML = `<strong>실행 완료</strong> (함수만 만들었다면 출력이 없는 게 정상이에요. 채점은 [채점하기]로!)<pre class="hint-pre">${escapeHtml(data.output || "(출력 없음)")}</pre>`;
      } else {
        resultBox.className = "code-mission-result error";
        resultBox.innerHTML = `${data.line ? `<strong>${Number(data.line)}번째 줄</strong> · ` : ""}${escapeHtml(data.message)}`;
        CcleCcleUI.markError(textarea, data.line, data.concept, data.message);
      }
    } catch (err) {
      resultBox.className = "code-mission-result error";
      resultBox.textContent = err.message;
    }
  });

  checkBtn.addEventListener("click", async () => {
    checkBtn.disabled = true;
    resultBox.style.display = "block";
    resultBox.className = "code-mission-result";
    resultBox.textContent = "채점 중...";
    try {
      const res = await api(`/api/tasks/${encodeURIComponent(task.id)}/submit`, { method: "POST", body: { code: textarea.value } });
      const rows = res.results.map(r => r.hidden
        ? `<li class="${r.ok ? "ok" : "bad"}">${r.ok ? "" : ""} 🔒 ${escapeHtml(r.call)}</li>`
        : `<li class="${r.ok ? "ok" : "bad"}">${r.ok ? "" : ""} <code>${escapeHtml(r.call)}</code><span>기대: <code>${escapeHtml(r.expected)}</code></span><span>내 결과: <code>${escapeHtml(r.got)}</code></span></li>`).join("");
      resultBox.className = `code-mission-result ${res.passed ? "success" : "error"}`;
      resultBox.innerHTML = `
        <strong>${res.passed ? "" : ""}${res.line ? `${Number(res.line)}번째 줄 · ` : ""}${escapeHtml(res.message)}</strong>
        ${rows ? `<ul class="test-results">${rows}</ul>` : ""}
        ${res.output ? `<div class="room-note">print 출력</div><pre class="hint-pre">${escapeHtml(res.output)}</pre>` : ""}
        ${res.passed && !res.first_clear ? "<small>이미 통과한 과제라 이번엔 보상이 없어요.</small>" : ""}
        ${typeof gradeDetailHtml === "function" ? gradeDetailHtml(res.grade_detail) : ""}
        <div class="exp-actions">${addWordButton(`과제 · ${task.title}`)}</div>
      `;
      bindAddWord(box);
      if (typeof bindGradeDetail === "function") bindGradeDetail(resultBox);
      if (!res.passed && window.CcleCcleUI && CcleCcleUI.pushTip) {
        CcleCcleUI.pushTip(res.concept
          ? `'${task.title}'에서 ${res.concept} 문제가 났어요. ${res.line ? `${res.line}번째 줄부터 ` : ""}값을 하나씩 print 해서 따라가 봐요.`
          : `'${task.title}' — 기대값과 내 결과가 다른 첫 테스트를 손으로 따라가 보세요. 빈 입력도 꼭 확인!`, { show: false });
      }
      applyRewardResponse(res, res.first_clear ? "과제 첫 통과 보상!" : null);
      if (res.passed) {
        CcleCcleUI.clearError(textarea);
        CcleCcleUI.fx.good(box, res.first_clear ? `통과! ${formatRewards(res.rewards)}` : "통과!");
        task.cleared = true;
        box.querySelector('[data-role="tag"]').innerHTML = rewardTag();
        if (res.project_completed) {
          showModal("프로젝트 완성!", `과제를 모두 통과해서 가상 프로젝트를 완성했어요!<br><strong>${formatRewards(res.project_rewards)}</strong>`, "계속 학습하기");
        }
        if (onPassed) onPassed(res);
        loadHome();
      } else {
        if (res.line) CcleCcleUI.markError(textarea, res.line, res.concept, res.message);
        CcleCcleUI.fx.bad(box, res.line ? `${res.line}번째 줄을 확인해보세요` : "");
        // 오답: 모르는 단어를 바로 단어장에 담을 수 있게
        resultBox.insertAdjacentHTML("beforeend", `<div class="miss-actions">${addWordButton(task.title)}</div>`);
        bindAddWord(resultBox);
      }
      loadWrongNotes();
    } catch (err) {
      resultBox.className = "code-mission-result error";
      resultBox.textContent = err.message;
    } finally {
      checkBtn.disabled = false;
    }
  });
}

function renderFlowChart(steps) {
  return `<ol class="flow-chart">${steps.map((s, i) => {
    const kind = i === 0 || i === steps.length - 1 ? "start" : "process";
    return `<li class="flow-node kind-${kind}">${escapeHtml(s)}</li>`;
  }).join("")}</ol>`;
}

// 다른 창(오답 노트 · 하루 3제 · 프로젝트 핵심 코드)에서 학습 화면을 바로 연다
function openTarget(open) {
  if (!open) return;
  LEARN.pending = open;
  const tab = {
    lesson: open.id && open.id.startsWith("ds_") ? "tab-nav-ds" : "tab-nav-algo",
    project: "tab-nav-project", design: "tab-nav-design", vocab: "tab-nav-vocab"
  }[open.kind];
  if (tab) openPane(tab);
}

function takePending(kind) {
  const p = LEARN.pending;
  if (p && p.kind === kind) {
    LEARN.pending = null;
    return p;
  }
  return null;
}

/* ========================================================
   하루 3제 (출근길 루틴)
   ======================================================== */
async function loadDaily() {
  const list = document.getElementById("daily3-list");
  try {
    LEARN.daily = await api("/api/daily");
    renderDaily();
  } catch (err) {
    list.innerHTML = `<div class="room-note">문제를 불러오지 못했어요: ${escapeHtml(err.message)}</div>`;
  }
}

function renderDailyProgress() {
  const d = LEARN.daily;
  const answered = d.items.filter(it => it.result).length;
  const r = d.reward;
  document.getElementById("daily3-progress").innerHTML = `
    <div class="daily3-steps">${d.items.map((it, i) =>
      `<span class="daily3-step ${it.result ? (it.result.correct ? "ok" : "miss") : ""}" title="${escapeHtml(DAILY_LABELS[i] || "")}">${it.result ? (it.result.correct ? "✓" : "✗") : i + 1}</span>`).join("")}</div>
    <div class="daily3-status">${d.completed
      ? "오늘의 3제 완주! 틀린 문제는 오답 노트에 모아뒀어요. 내일 또 만나요."
      : `${answered} / ${d.items.length} 풀었어요 · 완주하면 +${r.exp} EXP`}</div>
  `;
}

function renderDaily() {
  const d = LEARN.daily;
  renderDailyProgress();
  const list = document.getElementById("daily3-list");
  list.innerHTML = "";
  d.items.forEach((it, i) => {
    const box = document.createElement("div");
    list.appendChild(box);
    renderQuizCard(box, it, {
      label: DAILY_LABELS[i] || `${i + 1}번`,
      answered: it.result,
      open: it.open,
      onAnswer: async (choice) => {
        const res = await api("/api/daily/answer", { method: "POST", body: { idx: it.idx, choice, date: d.date, revision: it.revision } });
        it.result = { choice, correct: res.correct, answer: res.answer, explain: res.explain };
        applyRewardResponse(res, res.completed ? "하루 3제 완주!" : null);
        if (res.completed) {
          d.completed = true;
          const right = d.items.filter(x => x.result && x.result.correct).length;
          showModal("하루 3제 완주!", `오늘의 3문제 중 <strong>${right}문제</strong>를 맞혔어요.<br>${formatRewards(res.rewards)}<br><small>틀린 문제의 개념은 개념 단어장 틀린 개념에 모아뒀어요.</small>`);
        }
        if (!res.correct) loadWrongNotes();
        renderDailyProgress();
        loadHome();
        return res;
      }
    });
  });
}

/* ========================================================
   1. 개념 단어장 (라이트너 상자)
   ======================================================== */
// 틀린 개념 → 개념 단어장 자동 추가 (일종의 오답 노트)
// 채점 API(퀴즈 · 하루 3제 · 코드 과제) 응답에 vocab_added 가 오면 알려주고 단어장을 새로 불러온다.
window.addEventListener("kkang:api", (e) => {
  const { data } = e.detail || {};
  const added = data && Array.isArray(data.vocab_added) ? data.vocab_added : [];
  if (!added.length) return;
  added.forEach(w => showToast(w.is_new || w.wrong_count <= 1
    ? `틀린 개념 <strong>${escapeHtml(w.term)}</strong>을(를) 개념 단어장에 담았어요`
    : `<strong>${escapeHtml(w.term)}</strong> · ${w.wrong_count}번째 틀렸어요. 단어장 틀린 개념에서 복습해요`, "info", 4500));
  if (LEARN.vocabMode === "quiz" && LEARN.vocab) {
    api("/api/vocab").then(data => { LEARN.vocab = data; }).catch(() => {});
    return;
  }
  LEARN.vocab = null;   // 다음에 열 때 새로 불러온다
  const pane = document.getElementById("pane-vocab");
  if (pane && pane.classList.contains("active")) loadVocab(true);
});
async function loadVocab(force = false) {
  const view = document.getElementById("vocab-view");
  try {
    if (!LEARN.vocab || force) LEARN.vocab = await api("/api/vocab");
  } catch (err) {
    view.innerHTML = `<div class="room-note">단어장을 불러오지 못했어요: ${escapeHtml(err.message)}</div>`;
    return;
  }
  const p = takePending("vocab");
  if (p) {
    LEARN.vocabMode = "card";
    LEARN.vocabFilter = "all";
    LEARN.vocabIdx = Math.max(0, LEARN.vocab.words.findIndex(w => w.id === p.id));
    LEARN.vocabFlipped = true;
  }
  renderVocab();
}

function isDue(w) {
  return !w.progress || (w.progress.next_review || "") <= LEARN.vocab.today;
}

// '다시보기'로 모아 둔 헷갈리는 단어 (서버에 저장, 체험 모드만 브라우저에 저장). '외웠어요'를 누르면 빠진다
const vocabAgainKey = () => `kkang_vocab_again_${(STATE.user && STATE.user.username) || "guest"}`;
function vocabAgainIds() {
  if (!APP_CONFIG.USE_MOCK) return (LEARN.vocab?.words || []).filter(w => w.progress?.box === 1).map(w => w.id);
  try { return JSON.parse(localStorage.getItem(vocabAgainKey())) || []; } catch (e) { return []; }
}
function setVocabAgain(id, on) {
  if (!APP_CONFIG.USE_MOCK) return;
  const ids = new Set(vocabAgainIds());
  if (on) ids.add(id); else ids.delete(id);
  try { localStorage.setItem(vocabAgainKey(), JSON.stringify([...ids])); } catch (e) { /* 저장 못 해도 이번 화면에서는 동작 */ }
}

function isMastered(w) {
  return !!(w.progress && w.progress.box >= LEARN.vocab.mastered_box);
}

function vocabWords() {
  const v = LEARN.vocab;
  const f = LEARN.vocabFilter;
  if (f === "wrong") return v.words.filter(w => w.wrong).sort((a, b) => (b.wrong.last_at || "").localeCompare(a.wrong.last_at || ""));
  if (f === "mine") return v.words.filter(w => w.custom);
  if (f === "mastered") return v.words.filter(isMastered);
  if (f === "again") { const ids = new Set(vocabAgainIds()); return v.words.filter(w => ids.has(w.id)); }
  if (f === "all") return v.words;
  return v.words.filter(w => w.cat === f);
}

function renderVocab() {
  const v = LEARN.vocab;
  if (!v) return;
  const mine = v.words.filter(w => w.custom).length;
  const wrong = v.words.filter(w => w.wrong).length;
  document.getElementById("vocab-stats").innerHTML = `
    <span class="game-item-chip wrong-chip" title="퀴즈·과제에서 틀린 개념이 자동으로 모여요">틀린 개념 <strong>${wrong}</strong></span>
    <span class="game-item-chip">외운 단어 <strong>${v.words.filter(isMastered).length}</strong> / ${v.words.length}</span>
    <button class="btn btn-run addword-btn vocab-add-btn" type="button" data-act="add-word">＋ 내 단어 추가${mine ? ` (${mine})` : ""}</button>
  `;
  document.querySelector('#vocab-stats [data-act="add-word"]').addEventListener("click", () => openAddWord({ source: "개념 단어장" }));
  document.querySelectorAll("#vocab-mode-nav [data-vmode]").forEach(b => b.classList.toggle("active", b.dataset.vmode === LEARN.vocabMode));

  // '오늘 복습'은 전체와 겹쳐서 뺐다. 내가 추가한 단어는 늘 '내 단어' 칸에서 본다
  if (LEARN.vocabFilter === "due") LEARN.vocabFilter = "all";
  // '전체 목록' 탭은 없앴다 → 카드 외우기로
  if (LEARN.vocabMode === "list") LEARN.vocabMode = "card";
  const mineTab = document.querySelector('#vocab-mode-nav [data-vmode="mine"]');
  if (mineTab) mineTab.textContent = `내 단어 (${mine})`;
  const again = vocabAgainIds().filter(id => v.words.some(w => w.id === id)).length;
  // 한 줄로 길게 늘어서 옆으로 스크롤되지 않게 두 줄로 나눈다: 모아 보기(내 학습 상태) / 분류(주제)
  const groups = [
    ["모아 보기", [["all", "전체"], ["wrong", `틀린 개념 (${wrong})`], ["again", `다시 볼 단어 (${again})`], ["mastered", "외운 단어"]]],
    // 내 단어는 위쪽 '내 단어' 탭에서 따로 본다
    // '기타'는 분류로 보여주지 않는다 (전체에서는 그대로 보임)
    ["분류", Object.entries(v.categories).filter(([id, label]) => id !== "mine" && label !== "기타")]
  ];
  const pills = document.getElementById("vocab-filter-pills");
  pills.innerHTML = "";
  // '내 단어' 탭: 분류 줄 없이 내가 추가한 단어만 모아서 본다
  pills.hidden = LEARN.vocabMode === "mine";
  if (LEARN.vocabMode === "mine") { renderMyWords(); return; }
  groups.forEach(([name, items]) => {
    const row = document.createElement("div");
    row.className = "vocab-filter-row";
    row.innerHTML = `<span class="vocab-filter-label">${name}</span>`;
    items.forEach(([id, label]) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `stage-pill-btn ${LEARN.vocabFilter === id ? "active" : ""}`;
      btn.textContent = label;
      btn.addEventListener("click", () => {
        LEARN.vocabFilter = id;
        LEARN.vocabIdx = 0;
        LEARN.vocabFlipped = false;
        renderVocab();
      });
      row.appendChild(btn);
    });
    pills.appendChild(row);
  });

  if (LEARN.vocabMode === "quiz") renderVocabQuiz();
  else if (LEARN.vocabMode === "list") renderVocabList();
  else renderVocabCard();
}

function renderVocabCard() {
  const view = document.getElementById("vocab-view");
  const words = vocabWords();
  if (!words.length) {
    view.innerHTML = `
      <div class="vocab-empty">
        <div class="hud-stage-title">${LEARN.vocabFilter === "due" ? "오늘 복습할 단어를 모두 끝냈어요!"
          : LEARN.vocabFilter === "wrong" ? "아직 틀린 개념이 없어요!" : "이 목록엔 아직 단어가 없어요."}</div>
        ${LEARN.vocabFilter === "wrong" ? '<p class="room-note">퀴즈 · 하루 3제 · 코드 과제에서 틀린 개념은 여기에 자동으로 모여요. 일종의 오답 노트예요.</p>' : ""}
        <p class="room-note">외운 단어는 1일 → 3일 → 7일 간격으로 다시 나와요. 잊기 전에 복습하는 게 핵심이에요.</p>
        <button class="btn btn-secondary" type="button" data-act="all">전체 단어 보기</button>
      </div>`;
    view.querySelector('[data-act="all"]').addEventListener("click", () => { LEARN.vocabFilter = "all"; renderVocab(); });
    return;
  }
  LEARN.vocabIdx = ((LEARN.vocabIdx % words.length) + words.length) % words.length;
  const w = words[LEARN.vocabIdx];
  const flipped = LEARN.vocabFlipped;
  view.innerHTML = `
    <div class="vocab-card-wrap">
      <div class="vocab-nav-row">
        <button class="nav-arrow-btn" type="button" data-act="prev" aria-label="이전 단어">◀</button>
        <span class="stage-step-badge"><span class="stage-step-curr">${LEARN.vocabIdx + 1}</span> / ${words.length}</span>
        <button class="nav-arrow-btn" type="button" data-act="next" aria-label="다음 단어">▶</button>
      </div>
      <button class="flashcard ${flipped ? "flipped" : ""}" type="button" data-act="flip" aria-expanded="${flipped}">
        <span class="flashcard-cat">${escapeHtml(LEARN.vocab.categories[w.cat] || "")}${isMastered(w) ? " · 외운 단어" : vocabAgainIds().includes(w.id) ? " · 다시 볼 단어" : ""}</span>
        ${w.wrong ? `<span class="wrong-badge">틀린 개념 · ${w.wrong.count}번 틀림${(w.wrong.sources || []).length ? ` · ${escapeHtml(w.wrong.sources.join(", "))}` : ""}</span>` : ""}
        <span class="flashcard-term">${escapeHtml(w.term)}</span>
        <span class="flashcard-tap">${flipped ? "다시 누르면 접혀요" : "뜻이 떠오르면 눌러서 확인 (Space)"}</span>
      </button>
      <div class="flashcard-back" ${flipped ? "" : "hidden"}>
        <div class="flashcard-meaning">${escapeHtml(w.meaning)}</div>
        ${w.concept ? `<p class="flashcard-concept">${fmt(w.concept)}</p>` : ""}
        ${w.example ? codeBlock(w.example) : ""}
        ${w.output ? `<div class="room-note">실행 결과</div><pre class="hint-pre">${escapeHtml(w.output)}</pre>` : ""}
        ${w.custom ? `<div class="room-note">내가 추가한 단어${w.source ? ` · ${escapeHtml(w.source)}에서` : ""}</div>` : ""}
      </div>
      <div class="vocab-actions">
        <button class="btn btn-secondary" type="button" data-known="0" title="헷갈리는 단어를 '다시 볼 단어'에 저장하고 다음 카드로 넘어가요">다시보기</button>
        <button class="btn btn-run" type="button" data-known="1" title="'외운 단어'로 옮기고 다음 카드로 넘어가요">외웠어요</button>
        ${w.custom ? '<button class="btn btn-danger" type="button" data-act="del-word">내 단어에서 삭제</button>' : ""}
      </div>
      <p class="vocab-actions-help">헷갈리는 단어는 <strong>다시보기</strong>를 누르면 위의 <strong>다시 볼 단어</strong> 칸에 저장돼요. 외웠으면 <strong>외웠어요</strong>를 눌러 옮겨요.</p>
    </div>
  `;
  view.querySelector('[data-act="flip"]').addEventListener("click", () => { LEARN.vocabFlipped = !LEARN.vocabFlipped; renderVocabCard(); });
  view.querySelector('[data-act="prev"]').addEventListener("click", () => { LEARN.vocabIdx -= 1; LEARN.vocabFlipped = false; renderVocabCard(); });
  view.querySelector('[data-act="next"]').addEventListener("click", () => { LEARN.vocabIdx += 1; LEARN.vocabFlipped = false; renderVocabCard(); });
  view.querySelectorAll("[data-known]").forEach(btn => btn.addEventListener("click", () => reviewWord(w, btn.dataset.known === "1")));
  const del = view.querySelector('[data-act="del-word"]');
  if (del) del.addEventListener("click", () => deleteMyWord(w));
}

// 내 단어 삭제 (카드 · 목록 공용)
async function deleteMyWord(w) {
  if (!(await kkConfirm(`'${w.term}'을(를) 내 단어에서 삭제할까요?`, { title: "내 단어 삭제", yes: "삭제", danger: true }))) return;
  try {
    await api(`/api/vocab/custom/${encodeURIComponent(w.id)}`, { method: "DELETE" });
    showToast(`'${escapeHtml(w.term)}'을(를) 내 단어에서 삭제했어요.`, "info", 2000);
    loadVocab(true);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function reviewWord(w, known) {
  const view = document.getElementById("vocab-view");
  view.querySelectorAll("[data-known]").forEach(b => { b.disabled = true; });
  // 지금 보고 있는 목록에서 이 단어가 빠지는지 (빠지면 같은 자리에 다음 단어가 온다)
  const leaves = (LEARN.vocabFilter === "again" && known) || (LEARN.vocabFilter === "due" && known);
  try {
    const res = await api(`/api/vocab/${encodeURIComponent(w.id)}/review`, { method: "POST", body: { known } });
    w.progress = { ...(w.progress || {}), box: res.box, next_review: res.next_review };
    setVocabAgain(w.id, !known);
    applyRewardResponse(res, res.first_mastered ? `'${w.term}' 외운 단어 등록!` : null);
    showToast(known
      ? `'${escapeHtml(w.term)}' 외웠어요! ${isMastered(w) ? "'외운 단어'에 들어갔어요." : "한 번 더 외우면 '외운 단어'가 돼요."}`
      : `'${escapeHtml(w.term)}'을(를) '다시 볼 단어'에 넣었어요. 위의 칸에서 모아 볼 수 있어요.`, "info", 2600);
    if (!leaves) LEARN.vocabIdx += 1;
    LEARN.vocabFlipped = false;
    renderVocab();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    view.querySelectorAll("[data-known]").forEach(b => { b.disabled = false; });
  }
}

async function renderVocabQuiz() {
  const view = document.getElementById("vocab-view");
  // 내 단어는 보기를 만들 수 없어서 '뜻 보고 고르기'에서는 빼고 낸다
  const words = vocabWords().filter(x => !x.custom);
  const pool = words.length ? words : LEARN.vocab.words.filter(x => !x.custom);
  const w = pool[Math.floor(Math.random() * pool.length)];
  view.innerHTML = `<div class="room-note">문제 만드는 중...</div>`;
  try {
    const quiz = await api(`/api/vocab/${encodeURIComponent(w.id)}/quiz`);
    view.innerHTML = `<div data-role="quiz"></div><div class="vocab-quiz-next"><button class="btn btn-run" type="button" data-act="next">다음 문제 ▶</button></div>`;
    renderQuizCard(view.querySelector('[data-role="quiz"]'), { ...quiz, title: LEARN.vocab.categories[w.cat] }, {
      label: "뜻 보고 고르기",
      open: { kind: "vocab", id: w.id },
      onAnswer: (choice) => checkQuiz(quiz.ref, choice)
    });
    view.querySelector('[data-act="next"]').addEventListener("click", () => renderVocabQuiz());
  } catch (err) {
    view.innerHTML = `<div class="room-note">${escapeHtml(err.message)}</div>`;
  }
}

// '내 단어' 탭: 내가 추가한 단어 모음 (추가 · 삭제 · 눌러서 카드로 외우기)
function renderMyWords() {
  const view = document.getElementById("vocab-view");
  const words = LEARN.vocab.words.filter(w => w.custom);
  view.innerHTML = `
    <div class="myword-head">
      <div><strong>내가 추가한 단어 ${words.length}개</strong>
        <p class="room-note">문제를 풀다 모르는 단어를 [＋ 내 단어 추가]로 담으면 여기에 모여요. 단어를 누르면 카드로 외울 수 있어요.</p></div>
      <button class="btn btn-run addword-btn" type="button" data-act="add-mine">＋ 내 단어 추가</button>
    </div>
    <div data-role="mine-list"></div>`;
  view.querySelector('[data-act="add-mine"]').addEventListener("click", () => openAddWord({ source: "개념 단어장" }));
  renderVocabList(words, view.querySelector('[data-role="mine-list"]'), "mine");
  if (!words.length) view.querySelector('[data-role="mine-list"]').innerHTML = '<div class="vocab-empty"><div class="hud-stage-title">아직 추가한 단어가 없어요.</div></div>';
}

function renderVocabList(list, target, openFilter) {
  const view = target || document.getElementById("vocab-view");
  const words = list || vocabWords();
  const againIds = new Set(vocabAgainIds());
  view.innerHTML = `<div class="vocab-grid">${words.map(w => `<div class="vocab-tile-wrap">
    <button class="vocab-tile ${isMastered(w) ? "mastered" : ""} ${w.wrong ? "is-wrong" : ""}" type="button" data-id="${escapeHtml(w.id)}">
      <span class="vocab-tile-term">${escapeHtml(w.term)}</span>
      <span class="vocab-tile-meaning">${escapeHtml(w.meaning)}</span>
      <small>${w.wrong ? `${w.wrong.count}번 틀림 · ` : ""}${isMastered(w) ? "외움" : againIds.has(w.id) ? "다시 볼 단어" : w.custom ? "내 단어" : (w.progress && w.progress.box) ? "외우는 중" : "새 단어"}</small>
    </button>
    ${w.custom ? `<button class="vocab-del" type="button" data-del="${escapeHtml(w.id)}" title="내 단어에서 삭제" aria-label="${escapeHtml(w.term)} 삭제">삭제</button>` : ""}
  </div>`).join("") || '<div class="room-note">이 목록엔 아직 단어가 없어요.</div>'}</div>`;
  view.querySelectorAll("[data-del]").forEach(b => b.addEventListener("click", () => {
    const w = words.find(x => x.id === b.dataset.del);
    if (w) deleteMyWord(w);
  }));
  view.querySelectorAll(".vocab-tile").forEach(tile => {
    tile.addEventListener("click", () => {
      LEARN.vocabMode = "card";
      if (openFilter) LEARN.vocabFilter = openFilter;
      LEARN.vocabIdx = vocabWords().findIndex(w => w.id === tile.dataset.id);
      LEARN.vocabFlipped = true;
      renderVocab();
    });
  });
}

/* ========================================================
   2·3. 알고리즘 모드 / 자료구조 모드 (같은 레슨 화면을 공유)
   ======================================================== */
async function loadLessons(mode) {
  const view = document.getElementById(`${mode}-lesson-view`);
  try {
    LEARN.lessons[mode] = await api(`/api/lessons?mode=${mode}`);
  } catch (err) {
    view.innerHTML = `<div class="room-note">레슨을 불러오지 못했어요: ${escapeHtml(err.message)}</div>`;
    return;
  }
  const p = takePending("lesson");
  if (p) {
    await openLesson(mode, p.id, p.task ? "task" : (p.step || "quiz"));
  } else if (!LEARN.current[mode]) {
    const first = LEARN.lessons[mode].find(l => !l.task_cleared) || LEARN.lessons[mode][0];
    await openLesson(mode, first.id, "concept");
  } else {
    renderLessonPills(mode);
  }
}

async function openLesson(mode, id, step = "concept") {
  try {
    LEARN.current[mode] = await api(`/api/lessons/${encodeURIComponent(id)}`);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    return;
  }
  LEARN.step[mode] = step;
  renderLessonPills(mode);
  renderLesson(mode);
}

function renderLessonPills(mode) {
  const box = document.getElementById(`${mode}-lesson-pills`);
  const cur = LEARN.current[mode];
  box.innerHTML = "";
  (LEARN.lessons[mode] || []).forEach(l => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `stage-pill-btn ${cur && cur.id === l.id ? "active" : ""} ${l.task_cleared ? "cleared" : ""}`;
    btn.innerHTML = `${l.task_cleared ? "✓ " : ""}${escapeHtml(l.title)} <small class="pill-lv lv-${l.level}">${LEVEL_NAME[l.level] || "하"}</small>`;
    btn.title = `난이도 ${LEVEL_NAME[l.level] || "하"} · ${l.summary}`;
    btn.addEventListener("click", () => openLesson(mode, l.id, "concept"));
    box.appendChild(btn);
  });
}

function lessonSteps(mode, L) {
  return [
    ["concept", "① 개념"],
    ["flow", "② 흐름도"],
    mode === "algo" ? ["trace", "③ 따라가기"] : ["sim", "③ 직접 넣고 빼기"],
    ["code", "④ 핵심 코드"],
    ["quiz", `⑤ 퀴즈 ${L.quiz.filter(q => q.cleared).length}/${L.quiz.length}`],
    ["task", `⑥ 과제${L.task.cleared ? " ✓" : ""}`]
  ];
}

function renderLesson(mode) {
  const L = LEARN.current[mode];
  const view = document.getElementById(`${mode}-lesson-view`);
  clearInterval(LEARN.traceTimer);
  const steps = lessonSteps(mode, L);
  const idx = Math.max(0, steps.findIndex(s => s[0] === LEARN.step[mode]));
  view.innerHTML = `
    <div class="game-area-box lesson-box">
      <div class="game-hud lesson-hud">
        <div>
          <span class="hud-stage-title">${escapeHtml(L.title)}</span>
          <span class="concept-pill">${escapeHtml(L.complexity)}</span>
          <div class="hud-stage-desc">${escapeHtml(L.summary)}</div>
        </div>
        ${levelBadge(L.level)}
      </div>
      <div class="games-subnav lesson-steps">${steps.map(([id, label]) =>
        `<button class="game-subtab-btn ${id === steps[idx][0] ? "active" : ""}" type="button" data-step="${id}">${label}</button>`).join("")}</div>
      <div class="lesson-step-body" data-role="body"></div>
      <div class="lesson-step-nav">
        <button class="btn btn-secondary" type="button" data-act="prev" ${idx === 0 ? "disabled" : ""}>◀ 이전 단계</button>
        <button class="btn btn-next-stage-action" type="button" data-act="next" ${idx === steps.length - 1 ? "disabled" : ""}>다음 단계 ▶</button>
      </div>
    </div>
  `;
  view.querySelectorAll("[data-step]").forEach(b => b.addEventListener("click", () => { LEARN.step[mode] = b.dataset.step; renderLesson(mode); }));
  view.querySelector('[data-act="prev"]').addEventListener("click", () => { LEARN.step[mode] = steps[idx - 1][0]; renderLesson(mode); });
  view.querySelector('[data-act="next"]').addEventListener("click", () => { LEARN.step[mode] = steps[idx + 1][0]; renderLesson(mode); });

  const body = view.querySelector('[data-role="body"]');
  const step = steps[idx][0];
  if (step === "concept") {
    body.innerHTML = `
      <div class="lesson-concept">${fmt(L.concept)}</div>
      <div class="game-feedback-banner lesson-real"><strong>일상 속 예시</strong> · ${escapeHtml(L.real_life)}</div>`;
  } else if (step === "flow") {
    body.innerHTML = `<p class="room-note">코드를 쓰기 전에 단계부터 말로 정리해요. 이 순서가 그대로 코드의 뼈대가 돼요.</p>${renderFlowChart(L.flow)}`;
  } else if (step === "trace") {
    renderTrace(body, L.trace);
  } else if (step === "sim") {
    renderSim(body, L.sim);
  } else if (step === "code") {
    mountCodeRunner(body, L.code, { title: `${L.title} 핵심 코드`, note: "숫자를 바꿔서 실행해보며 동작을 확인해보세요." });
  } else if (step === "quiz") {
    L.quiz.forEach((q, i) => {
      const box = document.createElement("div");
      body.appendChild(box);
      renderQuizCard(box, q, {
        label: `퀴즈 ${i + 1}`,
        note: q.cleared ? "✓ 맞힌 문제" : "",
        onAnswer: async (choice) => {
          const res = await checkQuiz(q.ref, choice, q.revision);
          if (res.correct && !q.cleared) {
            q.cleared = true;
            view.querySelector('[data-step="quiz"]').textContent = lessonSteps(mode, L)[4][1];
          }
          return res;
        }
      });
    });
  } else if (step === "task") {
    mountTaskEditor(body, L.task, {
      onPassed: () => {
        view.querySelector('[data-step="task"]').textContent = "⑥ 과제 ✓";
        loadLessons(mode);
      }
    });
  }
}

function renderTrace(body, trace) {
  let i = 0;
  body.innerHTML = `
    <p class="room-note">한 단계씩 넘기며 값이 어떻게 바뀌는지 눈으로 따라가요. 노란 칸 = 지금 보는 곳, 초록 칸 = 확정, 흐린 칸 = 탐색 범위 밖.</p>
    <div class="trace-viz" data-role="viz"></div>
    <div class="game-feedback-banner trace-note" data-role="note"></div>
    <div class="trace-controls">
      <button class="btn btn-secondary" type="button" data-act="prev">◀ 이전</button>
      <span class="stage-step-badge" data-role="count"></span>
      <button class="btn btn-secondary" type="button" data-act="next">다음 ▶</button>
      <button class="btn btn-run" type="button" data-act="play">▶ 자동 재생</button>
    </div>
  `;
  const viz = body.querySelector('[data-role="viz"]');
  const draw = () => {
    const f = trace.frames[i];
    const cls = (idx) => [(f.hl || []).includes(idx) ? "hl" : "", (f.ok || []).includes(idx) ? "ok" : "", (f.dim || []).includes(idx) ? "dim" : ""].join(" ");
    if (trace.kind === "stack") {
      const cells = f.arr.map((v, idx) => `<div class="stack-cell ${cls(idx)}">${escapeHtml(String(v))}${idx === f.arr.length - 1 ? '<small>← 맨 위</small>' : ""}</div>`);
      viz.innerHTML = `<div class="stack-viz">${cells.reverse().join("")}<div class="stack-floor">호출 스택</div></div>`;
    } else {
      viz.innerHTML = `<div class="array-viz">${f.arr.map((v, idx) =>
        `<div class="arr-cell ${cls(idx)}"><span class="arr-val">${escapeHtml(String(v))}</span><small>${idx}</small></div>`).join("")}</div>`;
    }
    body.querySelector('[data-role="note"]').innerHTML = `<strong>${i + 1}단계</strong> · ${escapeHtml(f.note)}`;
    body.querySelector('[data-role="count"]').textContent = `${i + 1} / ${trace.frames.length}`;
    body.querySelector('[data-act="prev"]').disabled = i === 0;
    body.querySelector('[data-act="next"]').disabled = i === trace.frames.length - 1;
  };
  const stop = () => {
    clearInterval(LEARN.traceTimer);
    LEARN.traceTimer = null;
    body.querySelector('[data-act="play"]').textContent = "▶ 자동 재생";
  };
  body.querySelector('[data-act="prev"]').addEventListener("click", () => { stop(); i = Math.max(0, i - 1); draw(); });
  body.querySelector('[data-act="next"]').addEventListener("click", () => { stop(); i = Math.min(trace.frames.length - 1, i + 1); draw(); });
  body.querySelector('[data-act="play"]').addEventListener("click", (e) => {
    if (LEARN.traceTimer) return stop();
    if (i === trace.frames.length - 1) i = 0;
    draw();
    e.target.textContent = "멈춤";
    LEARN.traceTimer = setInterval(() => {
      if (!body.isConnected || i >= trace.frames.length - 1) return stop();
      i += 1;
      draw();
    }, 1400);
  });
  draw();
}

/* --------------------------------------------------------
   자료구조 시뮬레이터: 버튼을 누르면 파이썬 코드 한 줄과 결과가 기록된다
   -------------------------------------------------------- */
const SIM_MAX = 10;

function simInitial(kind) {
  return {
    list: { items: [10, 20, 30] },
    stack: { items: ["홈", "검색"] },
    queue: { items: ["아메리카노", "라떼"] },
    dict: { map: [["사과", 3], ["배", 0]] },
    set: { items: ["게임", "음악"] }
  }[kind] || { items: [] };
}

function pyLiteral(v) {
  return typeof v === "number" ? String(v) : `"${String(v).replace(/"/g, '\\"')}"`;
}

function parseSimValue(raw) {
  const t = String(raw || "").trim().slice(0, 12);
  return t !== "" && !isNaN(Number(t)) ? Number(t) : t;
}

function pyRepr(items) {
  return `[${items.map(pyLiteral).join(", ")}]`;
}

function renderSim(body, kind) {
  const sim = LEARN.sims[kind] || (LEARN.sims[kind] = { ...simInitial(kind), log: [] });
  const ui = {
    list: { name: "nums", hint: "번호(인덱스)로 칸을 읽고, 맨 뒤/맨 앞에 넣고 빼보세요. 맨 앞 작업은 모든 칸이 움직여요.",
      buttons: [["append", "맨 뒤에 추가 append(x)"], ["insert0", "맨 앞에 넣기 insert(0, x)"], ["pop", "맨 뒤 꺼내기 pop()"], ["pop0", "맨 앞 꺼내기 pop(0)"], ["read", "x번 칸 읽기 nums[x]"]] },
    stack: { name: "stack", hint: "넣는 곳과 꺼내는 곳이 '맨 위' 한 군데뿐이에요. 넣은 순서와 꺼내지는 순서를 비교해보세요.",
      buttons: [["push", "넣기 append(x)"], ["pop", "꺼내기 pop()"], ["peek", "맨 위 보기 stack[-1]"]] },
    queue: { name: "q", hint: "뒤로 들어와서 앞으로 나가요. 먼저 줄 선 손님이 먼저 나가는지 확인해보세요.",
      buttons: [["enqueue", "줄 서기 append(x)"], ["dequeue", "앞에서 꺼내기 popleft()"]] },
    dict: { name: "d", hint: "키(이름표)로 값을 넣고 찾아요. 같은 키에 다시 넣으면 값이 바뀌고, 없는 키를 찾으면 어떻게 되는지 보세요.",
      buttons: [["set", "넣기/바꾸기 d[키] = 값"], ["get", "찾기 d.get(키)"], ["del", "지우기 del d[키]"]] },
    set: { name: "s", hint: "같은 값을 두 번 넣어보세요. 집합은 중복을 저절로 막아요.",
      buttons: [["add", "넣기 add(x)"], ["remove", "빼기 discard(x)"], ["has", "있나? x in s"]] }
  }[kind];

  body.innerHTML = `
    <p class="room-note">${escapeHtml(ui.hint)}</p>
    <div class="sim-viz" data-role="viz"></div>
    <div class="sim-controls">
      ${kind === "dict"
        ? '<input class="form-input sim-input" data-role="key" maxlength="12" placeholder="키 (예: 귤)"><input class="form-input sim-input" data-role="val" maxlength="12" placeholder="값 (예: 5)">'
        : `<input class="form-input sim-input" data-role="val" maxlength="12" placeholder="${kind === "list" ? "값 또는 번호" : "값"}">`}
      <div class="sim-buttons">${ui.buttons.map(([act, label]) => `<button class="cmd-chip" type="button" data-act="${act}">${escapeHtml(label)}</button>`).join("")}
        <button class="btn-clear" type="button" data-act="reset">처음 상태로</button></div>
    </div>
    <div class="sim-log" data-role="log"></div>
  `;
  const valEl = body.querySelector('[data-role="val"]');
  const keyEl = body.querySelector('[data-role="key"]');

  const draw = (flash) => {
    const viz = body.querySelector('[data-role="viz"]');
    if (kind === "stack") {
      viz.innerHTML = `<div class="stack-viz">${sim.items.map((v, i) =>
        `<div class="stack-cell ${i === sim.items.length - 1 ? "hl" : ""}">${escapeHtml(String(v))}${i === sim.items.length - 1 ? "<small>← 맨 위</small>" : ""}</div>`).reverse().join("") || '<div class="room-note">비어 있어요</div>'}<div class="stack-floor">바닥</div></div>`;
    } else if (kind === "dict") {
      viz.innerHTML = `<div class="dict-viz">${sim.map.map(([k, v]) =>
        `<div class="dict-row ${flash === k ? "hl" : ""}"><span class="dict-key">${escapeHtml(pyLiteral(k))}</span><span class="dict-arrow">→</span><span class="dict-val">${escapeHtml(String(v))}</span></div>`).join("") || '<div class="room-note">{} 비어 있어요</div>'}</div>`;
    } else if (kind === "set") {
      viz.innerHTML = `<div class="set-viz">${sim.items.map(v => `<span class="set-chip ${flash === v ? "hl" : ""}">${escapeHtml(String(v))}</span>`).join("") || '<div class="room-note">set() 비어 있어요</div>'}</div>`;
    } else {
      const cells = sim.items.map((v, i) => `<div class="arr-cell ${flash === i ? "hl" : ""}"><span class="arr-val">${escapeHtml(String(v))}</span><small>${i}</small></div>`).join("");
      viz.innerHTML = kind === "queue"
        ? `<div class="queue-viz"><span class="queue-end">나가는 곳<br>(앞)</span><div class="array-viz">${cells || '<div class="room-note">비어 있어요</div>'}</div><span class="queue-end">들어오는 곳<br>(뒤)</span></div>`
        : `<div class="array-viz">${cells || '<div class="room-note">[] 비어 있어요</div>'}</div>`;
    }
    body.querySelector('[data-role="log"]').innerHTML = sim.log.slice(-6).reverse().map(l =>
      `<div class="sim-log-row ${l.bad ? "bad" : ""}"><code>${escapeHtml(l.code)}</code><span>${escapeHtml(l.result)}</span>${l.cost ? `<small>${escapeHtml(l.cost)}</small>` : ""}</div>`).join("")
      || '<div class="room-note">버튼을 누르면 같은 동작의 파이썬 코드가 여기에 기록돼요.</div>';
  };

  const log = (code, result, cost = "", bad = false) => sim.log.push({ code, result, cost, bad });
  const n = ui.name;

  body.querySelectorAll("[data-act]").forEach(btn => btn.addEventListener("click", () => {
    const act = btn.dataset.act;
    const v = parseSimValue(valEl.value);
    const needsValue = ["append", "insert0", "push", "enqueue", "add", "remove", "has", "read"].includes(act);
    if (needsValue && v === "") { showToast("값을 먼저 입력해주세요.", "info", 2000); valEl.focus(); return; }
    const full = ["append", "insert0", "push", "enqueue", "add"].includes(act) && (sim.items || sim.map).length >= SIM_MAX;
    if (full) { showToast(`연습용 그릇은 ${SIM_MAX}칸까지예요. 먼저 몇 개 꺼내보세요.`, "info", 2200); return; }
    let flash = null;

    if (act === "reset") {
      Object.assign(sim, simInitial(kind), { log: [] });
    } else if (kind === "list") {
      if (act === "append") { sim.items.push(v); flash = sim.items.length - 1; log(`${n}.append(${pyLiteral(v)})`, `→ ${pyRepr(sim.items)}`, "O(1) 맨 뒤라 바로 추가"); }
      if (act === "insert0") { const moved = sim.items.length; sim.items.unshift(v); flash = 0; log(`${n}.insert(0, ${pyLiteral(v)})`, `→ ${pyRepr(sim.items)}`, `O(n) 기존 ${moved}칸이 한 칸씩 뒤로 밀림`); }
      if (act === "pop") {
        if (!sim.items.length) log(`${n}.pop()`, "IndexError: 빈 리스트에서 꺼낼 수 없어요", "", true);
        else { const x = sim.items.pop(); log(`${n}.pop()`, `→ ${pyLiteral(x)} 꺼냄, 남은 ${pyRepr(sim.items)}`, "O(1)"); }
      }
      if (act === "pop0") {
        if (!sim.items.length) log(`${n}.pop(0)`, "IndexError: 빈 리스트에서 꺼낼 수 없어요", "", true);
        else { const x = sim.items.shift(); log(`${n}.pop(0)`, `→ ${pyLiteral(x)} 꺼냄, 남은 ${pyRepr(sim.items)}`, `O(n) 남은 ${sim.items.length}칸이 앞으로 당겨짐`); }
      }
      if (act === "read") {
        const i = Number(v);
        if (!Number.isInteger(i) || i < -sim.items.length || i >= sim.items.length) log(`${n}[${v}]`, `IndexError: 0 ~ ${sim.items.length - 1} 사이 번호만 쓸 수 있어요`, "", true);
        else { flash = i < 0 ? sim.items.length + i : i; log(`${n}[${i}]`, `→ ${pyLiteral(sim.items[flash])}`, "O(1) 번호로 바로 찾아감"); }
      }
    } else if (kind === "stack") {
      if (act === "push") { sim.items.push(v); log(`${n}.append(${pyLiteral(v)})`, `→ 맨 위에 ${pyLiteral(v)}`, "O(1)"); }
      if (act === "pop") {
        if (!sim.items.length) log(`${n}.pop()`, "IndexError: 빈 스택이에요 (꺼내기 전에 if stack: 으로 확인!)", "", true);
        else { const x = sim.items.pop(); log(`${n}.pop()`, `→ ${pyLiteral(x)} 꺼냄 (가장 나중에 넣은 것)`, "O(1)"); }
      }
      if (act === "peek") {
        if (!sim.items.length) log(`${n}[-1]`, "IndexError: 빈 스택이에요", "", true);
        else log(`${n}[-1]`, `→ ${pyLiteral(sim.items[sim.items.length - 1])} (꺼내지 않고 보기만)`, "O(1)");
      }
    } else if (kind === "queue") {
      if (act === "enqueue") { sim.items.push(v); flash = sim.items.length - 1; log(`${n}.append(${pyLiteral(v)})`, `→ 맨 뒤에 줄 섬`, "O(1)"); }
      if (act === "dequeue") {
        if (!sim.items.length) log(`${n}.popleft()`, "IndexError: 빈 큐예요 (꺼내기 전에 if q: 로 확인!)", "", true);
        else { const x = sim.items.shift(); log(`${n}.popleft()`, `→ ${pyLiteral(x)} 나감 (가장 먼저 온 것)`, "O(1) deque는 앞에서 꺼내도 빨라요"); }
      }
    } else if (kind === "dict") {
      const k = parseSimValue(keyEl.value);
      if (k === "") { showToast("키를 먼저 입력해주세요.", "info", 2000); keyEl.focus(); return; }
      const idx = sim.map.findIndex(([key]) => key === k);
      flash = k;
      if (act === "set") {
        if (v === "") { showToast("값을 입력해주세요.", "info", 2000); valEl.focus(); return; }
        if (idx >= 0) { sim.map[idx][1] = v; log(`${n}[${pyLiteral(k)}] = ${pyLiteral(v)}`, "→ 이미 있는 키라 값만 바뀜", "평균 O(1)"); }
        else { if (sim.map.length >= SIM_MAX) { showToast(`연습용 사전은 ${SIM_MAX}개까지예요.`, "info"); return; } sim.map.push([k, v]); log(`${n}[${pyLiteral(k)}] = ${pyLiteral(v)}`, "→ 새 키 추가", "평균 O(1) 해시로 칸을 바로 계산"); }
      }
      if (act === "get") log(`${n}.get(${pyLiteral(k)})`, idx >= 0 ? `→ ${pyLiteral(sim.map[idx][1])}` : "→ None (d[키]로 꺼냈다면 KeyError!)", "평균 O(1)", idx < 0);
      if (act === "del") {
        if (idx < 0) log(`del ${n}[${pyLiteral(k)}]`, "KeyError: 없는 키예요", "", true);
        else { sim.map.splice(idx, 1); flash = null; log(`del ${n}[${pyLiteral(k)}]`, "→ 지움", "평균 O(1)"); }
      }
    } else if (kind === "set") {
      const has = sim.items.includes(v);
      flash = v;
      if (act === "add") { if (!has) sim.items.push(v); log(`${n}.add(${pyLiteral(v)})`, has ? "→ 이미 있어서 아무 일도 안 일어남 (중복 X)" : "→ 추가", "평균 O(1)"); }
      if (act === "remove") { if (has) sim.items.splice(sim.items.indexOf(v), 1); flash = null; log(`${n}.discard(${pyLiteral(v)})`, has ? "→ 뺌" : "→ 없어서 그대로 (remove였다면 KeyError)", "평균 O(1)"); }
      if (act === "has") log(`${pyLiteral(v)} in ${n}`, `→ ${has ? "True" : "False"}`, "평균 O(1) 리스트였다면 O(n)");
    }
    draw(flash);
  }));
  draw();
}

/* ========================================================
   4. 설계 시뮬레이터
   ======================================================== */
async function loadDesignList() {
  const view = document.getElementById("design-view");
  try {
    LEARN.designList = await api("/api/design");
  } catch (err) {
    view.innerHTML = `<div class="room-note">시나리오를 불러오지 못했어요: ${escapeHtml(err.message)}</div>`;
    return;
  }
  const p = takePending("design");
  if (p) await openDesign(p.id);
  else if (!LEARN.design) await openDesign((LEARN.designList.find(s => !s.passed) || LEARN.designList[0]).id);
  else renderDesignPills();
}

async function openDesign(id) {
  try {
    LEARN.design = await api(`/api/design/${encodeURIComponent(id)}`);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    return;
  }
  LEARN.designPicks = LEARN.design.decisions.map(() => null);
  LEARN.designFlow = LEARN.design.flow.blocks.map(b => b.id);
  LEARN.designResult = null;
  renderDesignPills();
  renderDesign();
}

function renderDesignPills() {
  const box = document.getElementById("design-pills");
  box.innerHTML = "";
  (LEARN.designList || []).forEach(s => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `stage-pill-btn ${LEARN.design && LEARN.design.id === s.id ? "active" : ""} ${s.passed ? "cleared" : ""}`;
    btn.innerHTML = `${s.passed ? "✓ " : ""}${escapeHtml(s.title)} <small class="pill-lv lv-${s.level}">${LEVEL_NAME[s.level] || "하"}</small>`;
    btn.addEventListener("click", () => openDesign(s.id));
    box.appendChild(btn);
  });
}

function renderDesign() {
  const S = LEARN.design;
  const R = LEARN.designResult;
  const view = document.getElementById("design-view");
  const blockById = Object.fromEntries(S.flow.blocks.map(b => [b.id, b]));
  view.innerHTML = `
    <div class="game-area-box design-box">
      <div class="game-hud">
        <div>
          <span class="hud-stage-title">${escapeHtml(S.title)}</span>
          ${S.passed ? '<span class="cleared-tag">✓ 합격한 설계</span>' : '<span class="reward-tag">첫 합격 +30 EXP</span>'}
          <div class="hud-stage-desc">${levelBadge(S.level)} · 80점 이상이면 합격</div>
        </div>
      </div>
      <div class="design-brief">
        <div class="room-card-title">의뢰 내용</div>
        <p>${escapeHtml(S.brief)}</p>
        <ul class="design-reqs">${S.requirements.map((r, i) => `<li><span class="req-no">${i + 1}</span>${escapeHtml(r)}</li>`).join("")}</ul>
      </div>

      <h3 class="design-step-title">STEP 1 · 자료구조와 책임 정하기</h3>
      <div class="design-decisions">${S.decisions.map((d, i) => {
        const g = R && R.decisions[i];
        const wrong = g && !g.ok;
        return `<div class="card quiz-card design-decision ${wrong ? "is-wrong" : ""}">
          <div class="design-decision-main">
            <div class="tracer-question-banner">${escapeHtml(d.question)}</div>
            <div class="tracer-options-grid">${d.options.map((o, j) => {
              const cls = g ? (j === g.answer ? "correct" : (j === g.picked ? "wrong" : "")) : (LEARN.designPicks[i] === j ? "picked" : "");
              return `<button class="tracer-option-card ${cls}" type="button" data-q="${i}" data-o="${j}" ${R ? "disabled" : ""}><span class="opt-no">${j + 1}.</span><span>${escapeHtml(o)}</span></button>`;
            }).join("")}</div>
            ${g ? `<div class="tracer-explanation"><div class="exp-title">${g.ok ? "좋은 결정!" : "다시 생각해봐요"}</div>
              ${wrong && g.wrong_why ? `<div class="exp-wrong">${escapeHtml(g.wrong_why)}</div>` : ""}
              <div class="exp-body">${fmt(g.explain)}</div></div>` : ""}
          </div>
          ${wrong && g.concept ? conceptCard(g.concept) : ""}
        </div>`;
      }).join("")}</div>

      <h3 class="design-step-title">STEP 2 · 흐름도 순서 맞추기 — ${escapeHtml(S.flow.title)}</h3>
      <p class="room-note">${R ? "초록 = 맞는 자리, 빨강 = 틀린 자리예요." : "블록을 <strong>끌어서</strong> 실행 순서대로 놓으세요. (키보드는 ▲ ▼) 판단(마름모) 블록의 괄호 안은 그 경우에 가는 길이에요."}</p>
      <div class="design-flow-wrap ${R && !R.flow_ok ? "is-wrong" : ""}">
        <div class="puzzle-list flow-puzzle ${R ? "" : "is-draggable"}" data-role="flow">${LEARN.designFlow.map((bid, i) => {
          const b = blockById[bid];
          const mark = R ? (R.flow_position_ok[i] ? "pos-ok" : "pos-bad") : "";
          return `<div class="puzzle-item flow-item ${mark}" data-id="${escapeHtml(bid)}">
            ${R ? "" : '<span class="flow-grip" aria-hidden="true">⠿</span>'}
            <span class="flow-no">${i + 1}</span>
            <span class="flow-kind kind-${escapeHtml(b.kind)}">${FLOW_KIND_LABEL[b.kind] || b.kind}</span>
            <span class="flow-text">${escapeHtml(b.text)}</span>
            ${R ? "" : `<span class="flow-move"><button class="btn btn-secondary" type="button" data-move="-1" data-i="${i}" aria-label="위로">▲</button><button class="btn btn-secondary" type="button" data-move="1" data-i="${i}" aria-label="아래로">▼</button></span>`}
          </div>`;
        }).join("")}</div>
        ${R && !R.flow_ok && R.flow_concept ? conceptCard(R.flow_concept) : ""}
      </div>

      <div class="design-submit-row">
        ${R ? '<button class="btn btn-secondary" type="button" data-act="retry">다시 설계하기</button>'
            : `<span class="room-note" data-role="left"></span><button class="btn btn-submit" type="button" data-act="grade">설계 채점받기</button>`}
      </div>
      <div data-role="result">${R ? `
        <div class="game-feedback-banner design-result ${R.passed ? "pass" : "fail"}">
          <strong>${R.passed ? "합격!" : "아쉬워요, 불합격"} · ${R.score} / ${R.total}점</strong>
          ${R.flow_ok ? "" : `<div class="room-note">흐름도 정답 순서: ${R.correct_flow.map(id => escapeHtml(blockById[id].text)).join(" → ")}</div>`}
          <p>${escapeHtml(R.takeaway)}</p>
          <div class="exp-actions">${addWordButton(`설계 · ${S.title}`)}</div>
        </div>` : ""}</div>
    </div>
  `;
  bindAddWord(view);
  view.querySelectorAll("[data-concept-open]").forEach(btn => btn.addEventListener("click", () => {
    try { openTarget(JSON.parse(btn.dataset.conceptOpen)); } catch (e) { /* 무시 */ }
  }));
  if (!R) enableFlowDrag(view.querySelector('[data-role="flow"]'));

  const left = view.querySelector('[data-role="left"]');
  const updateLeft = () => {
    if (!left) return;
    const n = LEARN.designPicks.filter(p => p === null).length;
    left.textContent = n ? `아직 고르지 않은 결정 ${n}개` : "모든 결정을 골랐어요!";
  };
  updateLeft();

  view.querySelectorAll("[data-q]").forEach(btn => btn.addEventListener("click", () => {
    const q = Number(btn.dataset.q);
    LEARN.designPicks[q] = Number(btn.dataset.o);
    btn.parentElement.querySelectorAll(".tracer-option-card").forEach(c => c.classList.toggle("picked", c === btn));
    updateLeft();
  }));
  view.querySelectorAll("[data-move]").forEach(btn => btn.addEventListener("click", () => {
    const i = Number(btn.dataset.i);
    const j = i + Number(btn.dataset.move);
    if (j < 0 || j >= LEARN.designFlow.length) return;
    [LEARN.designFlow[i], LEARN.designFlow[j]] = [LEARN.designFlow[j], LEARN.designFlow[i]];
    renderDesign();
  }));
  const gradeBtn = view.querySelector('[data-act="grade"]');
  if (gradeBtn) gradeBtn.addEventListener("click", () => gradeDesign(gradeBtn));
  const retry = view.querySelector('[data-act="retry"]');
  if (retry) retry.addEventListener("click", () => openDesign(S.id));
}

// 틀린 문제 옆에 다시 설명하는 핵심 개념 카드
function conceptCard(c) {
  return `<aside class="concept-card" aria-label="핵심 개념 다시 보기">
    <div class="concept-card-head">핵심 개념 다시 보기</div>
    <strong class="concept-card-name">${escapeHtml(c.name)}</strong>
    <p>${escapeHtml(c.text)}</p>
    ${c.signal ? `<div class="concept-card-signal"><span>이런 말이 보이면</span>${escapeHtml(c.signal)}</div>` : ""}
    ${c.open ? `<button class="btn-clear" type="button" data-concept-open='${escapeHtml(JSON.stringify(c.open))}'>레슨에서 자세히 ▶</button>` : ""}
  </aside>`;
}

// 흐름도 블록 끌어서 순서 바꾸기 (마우스 · 터치 · 펜 공용)
function enableFlowDrag(list) {
  if (!list) return;
  const scroller = list.closest(".app-window-body") || document.scrollingElement;
  let drag = null;

  const reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  // 순서 번호 · ▲▼ 버튼 번호를 지금 놓인 순서로 (화면 전체를 다시 그리지 않아 깜빡이지 않는다)
  const renumber = () => {
    list.querySelectorAll(".flow-item").forEach((el, i) => {
      const no = el.querySelector(".flow-no");
      if (no) no.textContent = i + 1;
      el.querySelectorAll("[data-i]").forEach(btn => { btn.dataset.i = i; });
    });
  };
  const commit = () => {
    LEARN.designFlow = [...list.querySelectorAll(".flow-item")].map(el => el.dataset.id);
    renumber();
  };
  // 자리를 내준 이웃 블록은 원래 자리에서 새 자리로 미끄러지듯 옮긴다 (FLIP)
  const slide = (el, fromTop) => {
    if (reduce) return;
    const dy = fromTop - el.getBoundingClientRect().top;
    if (!dy) return;
    el.style.transition = "none";
    el.style.transform = `translateY(${dy}px)`;
    el.getBoundingClientRect();
    el.style.transition = "transform .16s ease-out";
    el.style.transform = "";
  };
  const finish = () => {
    if (!drag) return;
    const { item, moved } = drag;
    clearInterval(drag.scrollTimer);
    drag = null;
    list.classList.remove("is-sorting");
    // 놓은 블록도 손을 뗀 위치에서 빈 자리로 부드럽게 내려앉는다
    const done = () => {
      item.removeEventListener("transitionend", done);
      item.classList.remove("dragging", "settling");
      item.style.transition = "";
      item.style.transform = "";
    };
    if (reduce || !item.style.transform || item.style.transform === "translateY(0px)") done();
    else {
      item.classList.add("settling");
      item.style.transition = "transform .18s cubic-bezier(.2, .8, .3, 1), box-shadow .18s";
      item.style.transform = "translateY(0)";
      item.addEventListener("transitionend", done);
      setTimeout(done, 260);
    }
    if (moved) commit();
  };

  list.addEventListener("pointerdown", (e) => {
    const item = e.target.closest(".flow-item");
    if (!item || e.button !== 0 || e.target.closest("button")) return;
    e.preventDefault();
    // 끌고 있는 블록 대신 목록에 포인터를 잡아둔다 (블록 자리를 옮겨도 끊기지 않게)
    list.setPointerCapture(e.pointerId);
    drag = { item, startY: e.clientY, moved: false, scrollTimer: null };
    item.classList.add("dragging");
    list.classList.add("is-sorting");
  });

  list.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const { item } = drag;
    // 포인터가 이웃 블록의 가운데를 넘으면 그 이웃을 반대편으로 옮긴다 (끄는 블록은 그대로 두고)
    const mid = (el) => { const r = el.getBoundingClientRect(); return r.top + r.height / 2; };
    const before = item.offsetTop;
    for (let guard = 0; guard < 20; guard++) {
      const prev = item.previousElementSibling;
      const next = item.nextElementSibling;
      if (prev && e.clientY < mid(prev)) { const t = prev.getBoundingClientRect().top; item.after(prev); slide(prev, t); continue; }
      if (next && e.clientY > mid(next)) { const t = next.getBoundingClientRect().top; item.before(next); slide(next, t); continue; }
      break;
    }
    const shift = item.offsetTop - before;
    if (shift) { drag.startY += shift; drag.moved = true; renumber(); }
    item.style.transform = `translateY(${e.clientY - drag.startY}px)`;
    // 창 위·아래 끝에 가까우면 자동으로 스크롤
    const box = scroller.getBoundingClientRect ? scroller.getBoundingClientRect() : { top: 0, bottom: innerHeight };
    clearInterval(drag.scrollTimer);
    const edge = e.clientY < box.top + 40 ? -12 : e.clientY > box.bottom - 40 ? 12 : 0;
    if (edge) drag.scrollTimer = setInterval(() => { scroller.scrollTop += edge; }, 30);
  });
  list.addEventListener("pointerup", finish);
  list.addEventListener("pointercancel", finish);
  list.addEventListener("lostpointercapture", finish);
}

async function gradeDesign(btn) {
  if (LEARN.designPicks.some(p => p === null)) {
    showToast("STEP 1의 결정을 모두 골라주세요.", "info", 2500);
    return;
  }
  btn.disabled = true;
  try {
    const res = await api(`/api/design/${encodeURIComponent(LEARN.design.id)}/grade`, {
      method: "POST", body: { choices: LEARN.designPicks, flow: LEARN.designFlow }
    });
    LEARN.designResult = res;
    if (res.passed) LEARN.design.passed = true;
    applyRewardResponse(res, res.first_clear ? "설계 첫 합격!" : null);
    renderDesign();
    const resultBox = document.querySelector("#design-view [data-role='result']");
    if (res.passed) CcleCcleUI.fx.good(resultBox, `${res.score} / ${res.total}점`, "PASS!");
    else {
      CcleCcleUI.fx.bad(resultBox, `${res.score} / ${res.total}점`);
      if (resultBox) { resultBox.insertAdjacentHTML("beforeend", `<div class="miss-actions">${addWordButton(LEARN.design.title || "설계 시뮬레이터")}</div>`); bindAddWord(resultBox); }
    }
    // 깡교수님 훈수도 방금 틀린 개념으로 맞춘다
    const missed = res.decisions.find(d => !d.ok && d.concept);
    const tipConcept = missed ? missed.concept : (!res.flow_ok ? res.flow_concept : null);
    if (tipConcept && CcleCcleUI.pushTip) {
      CcleCcleUI.pushTip(`${tipConcept.name} — ${tipConcept.signal ? `'${tipConcept.signal}' 같은 말이 보이면 떠올려요.` : tipConcept.text}`);
    }
    resultBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
    const s = LEARN.designList.find(x => x.id === LEARN.design.id);
    if (s && res.passed) s.passed = true;
    renderDesignPills();
    loadWrongNotes();
    loadHome();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    btn.disabled = false;
  }
}

/* ========================================================
   5. 가상 프로젝트 생성 모드 (Top-down: 큰 그림 → 세부 개념)
   ======================================================== */
async function loadProjects() {
  const view = document.getElementById("project-view");
  try {
    LEARN.projects = await api("/api/projects");
  } catch (err) {
    view.innerHTML = `<div class="room-note">프로젝트를 불러오지 못했어요: ${escapeHtml(err.message)}</div>`;
    return;
  }
  const p = takePending("project");
  if (p) await openProject(p.id, null, p.task ? "tasks" : (p.step || null), p.task);
  else if (!LEARN.project) renderProjectHome();
}

// Top-down 6단계: [id, 이름, 이 단계에서 하는 일]
const TD_STEPS = [
  ["brief", "의뢰서", "결과부터 보기"],
  ["blueprint", "설계도", "구조 예상하기"],
  ["code", "전체 코드", "실행하며 읽기"],
  ["core", "핵심 코드", "막힌 개념 채우기"],
  ["tasks", "과제", "직접 고치고 늘리기"],
  ["final", "완성 실행", "내 코드로 돌리기"]
];
const TD_NO = ["①", "②", "③", "④", "⑤", "⑥"];
const TD_GUIDE = {
  brief: "완성 결과 미리보기와 의뢰인의 추가 요청(과제)을 읽고, '무엇을 만드는 프로그램인지' 한 문장으로 말해보세요.",
  blueprint: "코드를 보기 전에 데이터마다 어떤 그릇(자료구조)에 담을지 먼저 예상해보세요. 다 고르면 정답이 공개돼요.",
  code: "▶ 실행으로 결과를 먼저 확인하고, 오른쪽 '부분별 설명'을 눌러 그 함수 위치로 이동하며 읽어보세요.",
  core: "왼쪽 맵에서 함수를 하나 고르고, 노란 줄과 밑줄 친 개념을 살펴본 뒤 아래 칸에 '이 함수가 하는 일'을 내 말로 설명해 채점받으세요.",
  tasks: "과제를 하나씩 통과하세요. 통과한 코드는 완성본에 자동으로 합쳐져요.",
  final: "내 코드가 합쳐진 완성본을 ▶ 실행해서 최종 결과를 확인하세요. 이게 Top-down의 마지막 단계예요!"
};
const BP_CHOICES = ["리스트", "딕셔너리", "스택", "큐", "집합", "2차원 리스트"];

function tdDots(p) {
  const done = p.steps_done || [];
  return `<div class="td-dots" title="Top-down ${done.length}/6 단계">${TD_STEPS.map(([id, name], i) =>
    `<span class="td-dot ${done.includes(id) ? "on" : ""} ${p.next_step === id ? "next" : ""}" title="${TD_NO[i]} ${name}"></span>`).join("")}
    <small>${done.length}/6</small></div>`;
}

// 단계 진행 칸 (종합 실습의 tdDots와 같은 모양): 끝낸 단계 초록, 다음 단계 노랑
function stepDots(done, total) {
  return `<div class="td-dots" title="${done}/${total} 단계">${Array.from({ length: total }, (_, i) =>
    `<span class="td-dot ${i < done ? "on" : ""} ${i === done ? "next" : ""}"></span>`).join("")}
    <small>${done}/${total}</small></div>`;
}

// 난이도별 문제 형태: 초급 · 중급은 빈칸 문제, 고급은 관심사 주제 + 요구사항
const GEN_LEVEL_DESC = {
  0: "내 수준에 맞는 난이도로 만들어요.",
  1: "초급 · 한 줄 빈칸 문제: 코드 한 줄을 채워요.",
  2: "중급 · 함수 빈칸 문제: 함수 하나를 채워요.",
  3: "고급 · 관심사 프로젝트: 내 관심사로 정한 주제와, 그 주제에 맞는 요구사항을 받아요."
};

// 고급 프로젝트의 요구사항 목록 (없으면 빈 문자열)
function projectReqsHtml(reqs, topic) {
  if (!Array.isArray(reqs) || !reqs.length) return "";
  return `<div class="brief-reqs">
    <div class="brief-tasks-title">요구사항 ${topic ? `<small class="text-dim">· '${escapeHtml(topic)}' 주제에 맞춰 정리했어요</small>` : ""}</div>
    <ul class="design-reqs">${reqs.map((r, i) => `<li><span class="req-no">${i + 1}</span>${escapeHtml(r)}</li>`).join("")}</ul>
  </div>`;
}

function renderProjectHome() {
  LEARN.project = null;
  const view = document.getElementById("project-view");
  const { themes, projects, current, my_level: myLv } = LEARN.projects;
  const levelPills = [[0, "아무거나"], [1, "하"], [2, "중"], [3, "상"]].map(([id, label]) =>
    [id, id && id === myLv ? `${label} · 내 수준` : label]);
  // 내 수준에 맞는 프로젝트를 앞에, 완성한 프로젝트는 뒤로
  const ordered = [...projects].sort((a, b) =>
    (a.completed - b.completed) || ((myLv ? Math.abs(a.level - myLv) : 0) - (myLv ? Math.abs(b.level - myLv) : 0)) || (a.level - b.level));
  const nextName = (p) => { const s = TD_STEPS.find(x => x[0] === p.next_step); return s ? `${TD_NO[TD_STEPS.indexOf(s)]} ${s[1]}` : "완성!"; };
  const courses = LEARN.projects.courses;   // 실제 백엔드 프로젝트 (없으면 mock 모드)

  // 기능을 분류별 탭으로 나눈다 (한 줄로 길게 늘어놓지 않게). 고른 탭은 다시 그려도 유지
  const bk = !!(courses && window.BackendFeatures);
  const tabs = [
    ...(courses ? [["mine", "내 학습"]] : []),
    ["new", "종합 실습"], ["shelf", "보관함"]
  ];
  if (!tabs.some(([k]) => k === LEARN.projTab)) LEARN.projTab = tabs[0][0];
  const pane = (key, html) => `<section class="proj-tab-pane" data-ptab="${key}" ${LEARN.projTab === key ? "" : "hidden"}>${html}</section>`;

  view.innerHTML = `
    <div class="notes-header">
      <div>
        <h2 class="section-title">가상 프로젝트 <span class="core-tag">핵심 학습</span></h2>
      </div>
    </div>
    <nav class="games-subnav proj-tabs" role="tablist" aria-label="가상 프로젝트 분류">${tabs.map(([k, label]) =>
      `<button type="button" role="tab" class="game-subtab-btn ${LEARN.projTab === k ? "active" : ""}" data-ptab-btn="${k}" aria-selected="${LEARN.projTab === k}">${label}</button>`).join("")}</nav>
    ${courses ? pane("mine", myLearnHtml(courses, bk)) : ""}
    ${pane("new", `
    <ol class="td-roadmap">${TD_STEPS.map(([, name], i) => `<li><strong>${TD_NO[i]} ${name}</strong></li>`).join("")}</ol>
    ${current ? `
      <div class="td-continue">
        <div class="td-continue-body">
          <small>이어서 하기</small>
          <strong>${escapeHtml(current.title)}</strong>
          ${tdDots(current)}
          <span class="text-dim">다음 단계: <strong>${nextName(current)}</strong></span>
        </div>
        <button class="btn btn-submit" type="button" data-continue="${escapeHtml(current.id)}">${nextName(current)} 하러 가기 ▶</button>
      </div>` : ""}
    <div class="card room-card project-gen">
      <!-- 주제는 내 관심사로 정해진다 (없으면 서버가 랜덤 주제). AI 맞춤 탭과 같은 자리: 제목 옆 관심사 칩 + [관심사 변경] -->
      <!-- '종합 실습' (예전 '새 의뢰'): 설계 → 코드 → 검토까지 한 프로젝트에서 모두 해 보는 탭 -->
      <div class="room-card-title studio-title">종합 실습 의뢰 받기
        <span class="studio-interest-row"><span class="selector-label">관심사</span>
          <span class="interest-summary" data-role="interest">${interestSummaryHtml(STATE.user)}</span>
          <button class="btn btn-secondary btn-sm" type="button" data-act="interest">관심사 변경</button></span></div>
      <div class="gen-row"><span class="selector-label">난이도</span><div class="gen-pills" data-role="level">${levelPills.map(([id, label]) =>
        `<button class="stage-pill-btn ${LEARN.genLevel === id ? "active" : ""}" type="button" data-level="${id}">${label}</button>`).join("")}</div></div>
      <button class="btn btn-submit btn-modal-full" type="button" data-act="gen">가상 프로젝트 생성하기</button>
      <div data-role="brief"></div>
    </div>`)}
    ${pane("shelf", `
    ${bk ? '<div class="studio-shelf" data-role="studio-shelf"></div>' : ""}
    <div class="shelf-head">종합 실습 프로젝트 <small>보관 ${trialKept().length} / ${SHELF_MAX}개</small></div>
    ${trialKept().length ? "" : '<div class="room-note">아직 보관한 종합 실습 프로젝트가 없어요. 종합 실습에서 의뢰를 받아 시작하면 여기에 모여요.</div>'}
    <div class="project-grid">${ordered.filter(p => trialKept().includes(p)).map(p => {
      const fit = myLv && p.level === myLv && !p.completed;
      return `
      <div class="card project-card ${p.completed ? "completed" : ""} ${fit ? "recommended" : ""}">
        ${fit ? '<span class="project-fit">내 수준 추천</span>' : ""}
        <div class="project-card-top"><span class="concept-pill">${escapeHtml(themes[p.theme] || p.theme)}</span>${levelBadge(p.level, "")}
          <button class="shelf-del" type="button" data-trial-del="${escapeHtml(p.id)}" aria-label="${escapeHtml(p.title)} 보관함에서 삭제" title="보관함에서 삭제"></button></div>
        <div class="note-title">${escapeHtml(p.title)}</div>
        <p class="rec-desc">${escapeHtml(p.goal)}</p>
        <div class="uses-row">${p.uses.map(u => `<span class="game-item-chip">${escapeHtml(u)}</span>`).join("")}</div>
        ${tdDots(p)}
        <div class="project-card-foot"><small>${p.completed && !p.next_step ? "완성 실행까지 끝!" : p.completed ? "과제 완료 · 완성 실행만 남았어요" : `과제 ${p.tasks_cleared} / ${p.tasks_total} · 다음: ${nextName(p)}`}</small>
          <button class="btn btn-run" type="button" data-open="${escapeHtml(p.id)}">${(p.steps_done || []).length ? "이어서 하기" : "시작하기"} ▶</button></div>
      </div>`;
    }).join("")}</div>`)}
  `;
  view.querySelectorAll("[data-ptab-btn]").forEach(b => b.addEventListener("click", () => {
    LEARN.projTab = b.dataset.ptabBtn;
    view.querySelectorAll("[data-ptab-btn]").forEach(x => { const on = x === b; x.classList.toggle("active", on); x.setAttribute("aria-selected", String(on)); });
    view.querySelectorAll("[data-ptab]").forEach(p => { p.hidden = p.dataset.ptab !== LEARN.projTab; });
    mountProjTab(view, bk);
  }));
  if (window.CcleCcleUI && CcleCcleUI.drawAllPixels) CcleCcleUI.drawAllPixels(view);
  // 보관함: 종합 실습 프로젝트 삭제
  view.querySelectorAll("[data-trial-del]").forEach(b => b.addEventListener("click", async () => {
    const p = projects.find(x => x.id === b.dataset.trialDel);
    if (!p || !(await confirmShelfDelete(p.title))) return;
    hideFromShelf("trial", p.id);
    showToast("보관함에서 삭제했어요.", "success");
    renderProjectHome();
  }));
  // 내 학습: 난이도 고르기 · 관심 개념 고르기
  view.querySelectorAll("[data-mine-lv]").forEach(b => b.addEventListener("click", () => {
    LEARN.mineLevel = Number(b.dataset.mineLv);
    renderProjectHome();
  }));
  const focusBtn = view.querySelector('[data-act="focus"]');
  if (focusBtn) focusBtn.addEventListener("click", () => openConceptPicker({ onDone: () => {
    const el = view.querySelector('[data-role="focus"]');
    if (el) el.innerHTML = focusSummaryHtml();
    // 중급은 과제 만들기 목록 순서가 관심 개념에 따라 바뀌므로 다시 그린다
    if (mineLevel() === 2) renderProjectHome();
  } }));
  view.querySelectorAll("[data-level]").forEach(b => b.addEventListener("click", () => { LEARN.genLevel = Number(b.dataset.level); renderProjectHome(); }));
  view.querySelectorAll("[data-open], [data-continue]").forEach(b => b.addEventListener("click", () => openProject(b.dataset.open || b.dataset.continue, null, null)));
  view.querySelector('[data-act="gen"]').addEventListener("click", (e) => generateProject(e.currentTarget));
  view.querySelector('[data-act="interest"]').addEventListener("click", () => openInterestPicker());
  view.querySelectorAll("[data-course]").forEach(b => b.addEventListener("click", () => openCourse(b.dataset.course)));
  const placementBtn = view.querySelector('[data-act="placement"]');
  if (placementBtn) placementBtn.addEventListener("click", () => openPlacement(true, { onDone: () => loadProjects() }));
  // 내 학습의 중급(함수 만들기) · 고급(AI 맞춤) 화면은 backend-features.js 기능을 그대로 붙인다
  if (bk) BackendFeatures.mountHome({
    coursework: view.querySelector('[data-role="mine-cw"]'),
    studio: view.querySelector('[data-role="mine-studio"]')
  });
  mountProjTab(view, bk);
}

// AI 맞춤 · 개념 연습은 내 학습(고급 · 중급)으로 옮겨서 따로 탭이 없다
function mountProjTab(view, bk) {
  if (!bk) return;
  const tab = LEARN.projTab;
  // 보관함 탭은 열 때마다 새로 불러온다 (AI 맞춤에서 방금 보관한 것도 보이게)
  const shelf = view.querySelector('[data-ptab="shelf"] [data-role="studio-shelf"]');
  if (tab === "shelf" && shelf && BackendFeatures.renderStudioShelf) BackendFeatures.renderStudioShelf(shelf);
}

// ── 내 학습: 내 수준에 맞는 문제 방식 하나만 보여준다 ──
// 초급 = 빈칸 맞추기(배정 프로젝트) · 중급 = 함수 만들기(개념 연습) · 고급 = AI 맞춤 프로젝트
const MINE_MODES = {
  1: { name: "초급", mode: "빈칸 맞추기", desc: "코드 속 노란 빈칸에 들어갈 말을 채워요." },
  2: { name: "중급", mode: "함수 만들기", desc: "개념 하나를 골라 함수를 직접 만들어요." },
  3: { name: "고급", mode: "AI 맞춤 프로젝트", desc: "관심사로 만든 프로젝트를 단계별로 완성해요." }
};

// 초급 화면: 중급 · 고급과 같은 카드 서식 (제목 / 이어서 하기 띠 / 프로젝트 카드)
function blankLearnHtml(courses, placementDone) {
  const title = `<div class="room-card-title studio-title">빈칸 맞추기 프로젝트</div>`;
  if (!courses.length) {
    return `<div class="card room-card bk-feature">${title}<div class="room-note">${placementDone === false
      ? '레벨 테스트를 보면 수준에 맞는 프로젝트가 배정돼요. <button class="btn btn-secondary btn-sm" type="button" data-act="placement">레벨 테스트 보기</button>'
      : "아직 배정된 프로젝트가 없어요."}</div></div>`;
  }
  const cur = courses.find(c => c.current && !c.completed);
  const rest = courses.filter(c => c !== cur);
  const banner = cur ? `
    <div class="td-continue">
      <div class="td-continue-body">
        <small>${cur.progress && cur.progress.completed ? "이어서 하기" : "지금 배정된 프로젝트"}</small>
        <strong>${escapeHtml(cur.title)}</strong>
        ${cur.progress ? `${stepDots(cur.progress.completed, cur.progress.total)}
        <span class="text-dim">다음 단계: <strong>${cur.progress.completed + 1}단계</strong></span>` : ""}
      </div>
      <button class="btn btn-submit" type="button" data-course="${escapeHtml(cur.id)}">${cur.progress && cur.progress.completed ? `${cur.progress.completed + 1}단계 하러 가기` : "시작하기"} ▶</button>
    </div>` : "";
  const cards = rest.map(c => {
    const pr = c.progress;
    return `
    <div class="card project-card ${c.completed ? "completed" : ""}">
      <div class="project-card-top">
        <span class="project-emoji"><svg data-px="blueprint" width="30" height="30" aria-hidden="true"></svg></span>
        <span class="concept-pill">${c.completed ? "완성" : c.is_sample ? "샘플" : c.current ? "배정" : "지난 프로젝트"}</span>
      </div>
      <div class="note-title">${escapeHtml(c.title)}</div>
      ${c.overview ? `<p class="rec-desc">${escapeHtml(c.overview)}</p>` : ""}
      ${pr ? stepDots(pr.completed, pr.total) : ""}
      <div class="project-card-foot">
        <small>${!pr ? "" : c.completed ? "모든 단계 완료!" : `다음: ${pr.completed + 1}단계`}</small>
        <button class="btn btn-run" type="button" data-course="${escapeHtml(c.id)}">${c.completed ? "다시 보기" : pr && pr.completed ? "이어서 하기" : "열기"} ▶</button>
      </div>
    </div>`;
  }).join("");
  return `<div class="card room-card bk-feature">${title}${banner}
    ${rest.length ? `<div class="project-grid">${cards}</div>` : ""}</div>`;
}

function myLevelNo() {
  const lv = Number(STATE.user && STATE.user.skill_level) || 1;
  return Math.min(3, Math.max(1, lv));
}

function mineLevel() {
  return LEARN.mineLevel || myLevelNo();
}

function myLearnHtml(courses, bk) {
  const lv = mineLevel();
  const M = MINE_MODES[lv];
  const mine = myLevelNo();
  const head = `
    <div class="card room-card mine-head">
      <div class="room-card-title studio-title">내 학습
        <span class="studio-interest-row"><span class="selector-label">관심 개념</span>
          <span class="interest-summary" data-role="focus">${focusSummaryHtml()}</span>
          <button class="btn btn-secondary btn-sm" type="button" data-act="focus">관심 개념 선택</button></span></div>
      <div class="mine-level-row">
        <span class="selector-label">난이도</span>
        <div class="gen-pills">${[1, 2, 3].map(n => `<button class="stage-pill-btn ${n === lv ? "active" : ""}" type="button" data-mine-lv="${n}">${MINE_MODES[n].name}${n === mine ? " · 내 수준" : ""}</button>`).join("")}</div>
      </div>
      <div class="mine-mode"><span class="code-mission-badge">${M.name}</span><strong>${M.mode}</strong><span>${M.desc}</span></div>
    </div>`;
  let body;
  if (lv === 1) body = blankLearnHtml(courses, LEARN.projects.placement_done);
  else if (!bk) body = `<div class="room-note">서버에 연결되면 ${M.mode} 문제를 풀 수 있어요.</div>`;
  else body = lv === 2 ? '<div data-role="mine-cw"></div>' : '<div data-role="mine-studio"></div>';
  return `${head}<div class="mine-body">${body}</div>`;
}

// 종합 실습 보관함 = 시작했거나 완성한 프로젝트 중 삭제하지 않은 것 (최대 SHELF_MAX개)
function trialKept() {
  const list = (LEARN.projects && LEARN.projects.projects) || [];
  return list.filter(p => !isShelfHidden("trial", p.id) && ((p.steps_done || []).length || p.completed)).slice(0, SHELF_MAX);
}
function trialKeptAll() {
  const list = (LEARN.projects && LEARN.projects.projects) || [];
  return list.filter(p => !isShelfHidden("trial", p.id) && ((p.steps_done || []).length || p.completed));
}

async function generateProject(btn) {
  // 보관함이 가득 차면(3개) 새 의뢰를 받지 않는다
  if (trialKeptAll().length >= SHELF_MAX) {
    showToast(`<strong>보관함이 가득 찼어요 (${SHELF_MAX}개)</strong><br>가상 프로젝트 &gt; 보관함에서 종합 실습 프로젝트를 하나 삭제한 뒤 새 의뢰를 받아 주세요.`, "error", 5000);
    return;
  }
  const briefBox = document.querySelector('#project-view [data-role="brief"]');
  btn.disabled = true;
  const steps = ["의뢰인을 찾는 중...", "요구사항을 정리하는 중...", "완성 코드와 과제를 준비하는 중..."];
  let s = 0;
  briefBox.innerHTML = `<div class="game-feedback-banner gen-loading">${steps[0]}</div>`;
  const ticker = setInterval(() => {
    s = Math.min(s + 1, steps.length - 1);
    const el = briefBox.querySelector(".gen-loading");
    if (el) el.textContent = steps[s];
  }, 450);
  try {
    const [res] = await Promise.all([
      // 주제는 서버가 DB의 내 관심사(interest_text)로 정한다. 관심사가 없으면 랜덤 주제
      api("/api/projects/generate", { method: "POST", body: { level: LEARN.genLevel } }),
      new Promise(r => setTimeout(r, 1300))
    ]);
    const p = res.project;
    const topic = res.topic || null;
    briefBox.innerHTML = `
      <div class="project-brief">
        <div class="room-card-title">새 의뢰가 도착했어요!</div>
        ${topic ? `<div class="topic-badge ${topic.source === "interest" ? "is-interest" : "is-random"}">${topic.source === "interest"
          ? `내 관심사 <strong>${escapeHtml(topic.text)}</strong> 맞춤 의뢰`
          : `랜덤 주제 <strong>${escapeHtml(topic.text)}</strong> <small>(관심사를 고르면 그 주제로 만들어요)</small>`}</div>` : ""}
        <p><strong>${escapeHtml(res.client)}</strong>의 의뢰 · <strong>${escapeHtml(p.title)}</strong> ${levelBadge(p.level)}</p>
        <p>“${escapeHtml(p.goal)}”</p>
        <p class="room-note">${escapeHtml(res.situation)}</p>
        <div class="uses-row">${p.uses.map(u => `<span class="game-item-chip">${escapeHtml(u)}</span>`).join("")}</div>
        ${projectReqsHtml(res.requirements, topic && topic.text)}
        <button class="btn btn-run btn-modal-full" type="button" data-act="start">의뢰 수락하고 시작 ▶</button>
      </div>`;
    briefBox.querySelector('[data-act="start"]').addEventListener("click", () =>
      openProject(p.id, { client: res.client, situation: res.situation, topic, requirements: res.requirements || null }, "brief"));
  } catch (err) {
    briefBox.innerHTML = `<div class="room-note">${escapeHtml(err.message)}</div>`;
  } finally {
    clearInterval(ticker);
    btn.disabled = false;
  }
}

// step이 없으면 다음에 할 단계(이어서 하기)로 연다
async function openProject(id, brief, step = null, taskId = null) {
  if (String(id).startsWith(COURSE_ID_PREFIX)) return openCourse(id, step);
  try {
    LEARN.project = await api(`/api/projects/${encodeURIComponent(id)}`);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    return;
  }
  if (brief) LEARN.brief = { id, ...brief };
  else if (!LEARN.brief || LEARN.brief.id !== id) LEARN.brief = null;
  LEARN.projectStep = step || LEARN.project.next_step || "brief";
  LEARN.projectTaskIdx = Math.max(0, LEARN.project.tasks.findIndex(t => (taskId ? t.id === taskId : !t.cleared)));
  renderProject();
}

// 단계 완료 기록 (처음 한 번만 서버에 보냄)
async function markProjectStep(P, step) {
  if ((P.steps_done || []).includes(step)) return;
  try {
    const res = await api(`/api/projects/${encodeURIComponent(P.id)}/step`, { method: "POST", body: { step } });
    if (LEARN.project !== P) return;
    P.steps_done = res.progress.steps_done;
    P.next_step = res.progress.next_step;
    renderTopdownBar(P);
    if (res.first) {
      const i = TD_STEPS.findIndex(s => s[0] === step);
      showToast(`${TD_NO[i]} ${TD_STEPS[i][1]} 단계 완료! ${P.next_step ? `다음은 ${TD_NO[TD_STEPS.findIndex(s => s[0] === P.next_step)]} ${TD_STEPS.find(s => s[0] === P.next_step)[1]}` : "Top-down 6단계를 모두 끝냈어요!"}`, "success", 2600);
    }
    loadHome();
  } catch (err) { /* 기록 실패는 학습을 막지 않는다 */ }
}

// 상단 Top-down 진행 막대 + 단계 버튼 (✓ = 끝낸 단계, 깜빡임 = 다음 할 단계)
function renderTopdownBar(P) {
  const bar = document.querySelector('#project-view [data-role="td-bar"]');
  if (!bar) return;
  const done = P.steps_done || [];
  const cur = LEARN.projectStep;
  const cleared = P.tasks.filter(t => t.cleared).length;
  bar.innerHTML = `
    <div class="td-progress"><i style="width:${Math.round(done.length / 6 * 100)}%"></i><span>Top-down ${done.length} / 6 단계</span></div>
    <div class="td-steps">${TD_STEPS.map(([id, name, what], i) => `
      <button class="td-step ${id === cur ? "active" : ""} ${done.includes(id) ? "done" : ""} ${P.next_step === id && id !== cur ? "next" : ""}" type="button" data-step="${id}">
        <span class="td-step-no">${done.includes(id) ? "✓" : TD_NO[i]}</span>
        <span class="td-step-name">${name}${id === "tasks" ? ` ${cleared}/${P.tasks.length}` : ""}</span>
        <small>${what}</small>
      </button>`).join("")}</div>
    <div class="td-guide"><strong>지금 할 일</strong> · ${escapeHtml(TD_GUIDE[cur] || "")}</div>`;
  bar.querySelectorAll("[data-step]").forEach(b => b.addEventListener("click", () => { LEARN.projectStep = b.dataset.step; renderProject(); }));
}

function renderProject() {
  stopFxMic();
  const P = LEARN.project;
  const view = document.getElementById("project-view");
  const themes = (LEARN.projects && LEARN.projects.themes) || {};
  const idx = Math.max(0, TD_STEPS.findIndex(s => s[0] === LEARN.projectStep));
  LEARN.projectStep = TD_STEPS[idx][0];
  view.innerHTML = `
    <button class="btn-clear project-back" type="button" data-act="back">◀ 프로젝트 목록</button>
    <div class="game-hud lesson-hud">
      <div>
        <span class="hud-stage-title">${escapeHtml(P.title)}</span>
        <span class="concept-pill">${escapeHtml(themes[P.theme] || P.theme)}</span>
        ${P.completed ? '<span class="cleared-tag">과제 완료</span>' : '<span class="reward-tag">완성 보상 +50 EXP</span>'}
        <div class="hud-stage-desc">${escapeHtml(P.goal)}</div>
      </div>
      ${levelBadge(P.level)}
    </div>
    <div class="td-bar" data-role="td-bar"></div>
    <div class="lesson-step-body" data-role="body"></div>
    <div class="lesson-step-nav">
      <button class="btn btn-secondary" type="button" data-act="prev" ${idx === 0 ? "disabled" : ""}>◀ 이전 단계</button>
      <button class="btn btn-next-stage-action" type="button" data-act="next" ${idx === TD_STEPS.length - 1 ? "disabled" : ""}>${idx < TD_STEPS.length - 1 ? `다음: ${TD_NO[idx + 1]} ${TD_STEPS[idx + 1][1]} ▶` : "마지막 단계"}</button>
    </div>
  `;
  renderTopdownBar(P);
  view.querySelector('[data-act="back"]').addEventListener("click", async () => {
    LEARN.project = null;
    await loadProjects();
  });
  view.querySelector('[data-act="prev"]').addEventListener("click", () => { LEARN.projectStep = TD_STEPS[idx - 1][0]; renderProject(); });
  view.querySelector('[data-act="next"]').addEventListener("click", () => { LEARN.projectStep = TD_STEPS[idx + 1][0]; renderProject(); });
  const scroller = view.closest(".app-window-body");
  if (scroller) scroller.scrollTop = 0;

  const body = view.querySelector('[data-role="body"]');
  const step = TD_STEPS[idx][0];
  if (step === "brief") renderProjectBrief(body, P);
  else if (step === "blueprint") renderProjectBlueprint(body, P);
  else if (step === "code") renderProjectCode(body, P);
  else if (step === "core") renderProjectCore(body, P);
  else if (step === "tasks") renderProjectTasks(body, P, view);
  else if (step === "final") renderProjectFinal(body, P);
}

// ① 의뢰서: 완성 결과(큰 그림)와 의뢰인의 추가 요청(과제)
function renderProjectBrief(body, P) {
  const b = LEARN.brief;
  body.innerHTML = `
    <div class="project-brief">
      <div class="room-card-title">의뢰서</div>
      <p>${b ? `<strong>${escapeHtml(b.client)}</strong>의 의뢰예요.` : "가상의 의뢰인이 이런 프로그램을 원해요."}</p>
      <p>“${escapeHtml(P.goal)}”</p>
      ${b ? `<p class="room-note">${escapeHtml(b.situation)}</p>` : ""}
      <div class="uses-row">${P.uses.map(u => `<span class="game-item-chip">${escapeHtml(u)}</span>`).join("")}</div>
      ${projectReqsHtml((b && b.requirements) || P.requirements, ((b && b.topic) || P.topic || {}).text)}
      <div class="brief-tasks">
        <div class="brief-tasks-title">의뢰인의 추가 요청 (과제 ${P.tasks.length}개)</div>
        <ol>${P.tasks.map(t => `<li class="${t.cleared ? "done" : ""}">
          <strong>${t.cleared ? "✓ " : ""}${escapeHtml(t.title)}</strong>
          <span>${fmt(t.desc.split("\n")[0])}</span></li>`).join("")}</ol>
        <small class="text-dim">과제를 모두 통과하면 ⑥ 완성 실행에서 내 코드가 합쳐진 프로그램을 돌려볼 수 있어요.</small>
      </div>
    </div>
    ${P.level === 3 && P.topic && window.BackendFeatures ? '<section class="card room-card" data-role="advanced-topic"></section>' : ""}
    <div class="room-card-title">완성 결과 미리보기 (큰 그림)</div>
    <div class="terminal-card runner-terminal"><div class="terminal-header"><span class="terminal-tag">python main.py</span></div>
      <div class="terminal-content success">${escapeHtml(P.preview || "(미리보기를 만들지 못했어요)")}</div></div>`;
  const extra = body.querySelector('[data-role="advanced-topic"]');
  if (extra) showAdvancedTopic(extra, P);
  markProjectStep(P, "brief");
}

function showAdvancedTopic(box, project) {
  const task = project.topic.challenge;
  if (!task) {
    box.innerHTML = `
      <div class="room-card-title">고급 응용 연습</div>
      <p class="room-note">같은 주제로 자유롭게 풀어 볼 AI 과제를 받아 보세요. 의뢰 완성에는 영향을 주지 않아요.</p>
      <button type="button" class="btn btn-secondary" data-act="topic">AI 응용 과제 받기</button>
      <span role="status" class="room-note"></span>`;
    const btn = box.querySelector("button");
    const status = box.querySelector('[role="status"]');
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      status.textContent = "요구사항과 힌트 3개를 준비하고 있어요.";
      try {
        const challenge = await api(`/api/trial/${encodeURIComponent(project.id)}/topic`, { method: "POST", body: {} });
        if (project !== LEARN.project) return;
        project.topic.challenge = challenge;
        const target = document.querySelector('#project-view [data-role="advanced-topic"]');
        if (target) showAdvancedTopic(target, project);
      } catch (err) {
        btn.disabled = false;
        status.textContent = err.message;
      }
    });
    return;
  }
  box.innerHTML = `
    <div class="room-card-title">고급 응용 연습 · ${escapeHtml(task.title)}</div>
    <p>${fmt(task.description)}</p>
    <ol>${task.requirements.map(r => `<li>${escapeHtml(r)}</li>`).join("")}</ol>
    ${task.constraints.map(r => `<p class="room-note">${escapeHtml(r)}</p>`).join("")}
    ${task.examples.map(e => `<p>예시 입력 <code>${escapeHtml(e.input)}</code> → 출력 <code>${escapeHtml(e.output)}</code></p>`).join("")}
    ${window.BackendFeatures.renderHints(task.hints)}
    <div data-role="practice-runner"></div>`;
  mountCodeRunner(box.querySelector('[data-role="practice-runner"]'), "", {
    title: "응용 과제 실행", note: "과제와 힌트는 저장돼요. 이 연습 창의 코드는 자동 저장되지 않아요."
  });
}

function bpAnswer(type) {
  const t = String(type || "");
  if (/2차원|격자/.test(t)) return "2차원 리스트";
  for (const k of ["스택", "큐", "집합", "딕셔너리"]) if (t.includes(k)) return k;
  return "리스트";
}

// ② 설계도: 데이터를 어떤 그릇에 담을지 먼저 예상 → 정답 공개 → 함수 · 흐름
function renderProjectBlueprint(body, P) {
  const bp = P.blueprint;
  LEARN.bpGuess = LEARN.bpGuess || {};
  const guess = LEARN.bpGuess[P.id] || (LEARN.bpGuess[P.id] = {});
  const doneBefore = (P.steps_done || []).includes("blueprint");
  const allPicked = bp.data.every(d => guess[d.name]);
  const reveal = allPicked || guess.__revealed;
  const right = bp.data.filter(d => guess[d.name] === bpAnswer(d.type)).length;
  body.innerHTML = `
    <div class="room-card-title">데이터 · 어떤 그릇에 담을까? ${reveal ? "" : '<small class="text-dim">먼저 예상해보세요</small>'}</div>
    ${reveal && allPicked ? `<div class="bp-score ${right === bp.data.length ? "perfect" : ""}">${right === bp.data.length ? "" : ""} 예상 ${right} / ${bp.data.length}개 적중! ${right === bp.data.length ? "설계 감각이 좋아요." : "틀린 칸의 설명을 읽고 왜 그 그릇인지 확인해보세요."}</div>` : ""}
    <div class="blueprint-table">${bp.data.map(d => {
      const ans = bpAnswer(d.type);
      const mine = guess[d.name];
      return `<div class="bp-row bp-guess ${reveal ? (mine === ans ? "ok" : mine ? "bad" : "") : ""}">
        <code>${escapeHtml(d.name)}</code>
        <span>${escapeHtml(d.desc)}</span>
        ${reveal
          ? `<span class="concept-pill">${escapeHtml(d.type)}</span>${mine && mine !== ans ? `<small class="bp-mine">내 예상: ${escapeHtml(mine)}</small>` : ""}`
          : `<div class="bp-choices">${BP_CHOICES.map(c => `<button class="bp-choice ${mine === c ? "picked" : ""}" type="button" data-name="${escapeHtml(d.name)}" data-pick="${c}">${c}</button>`).join("")}</div>`}
      </div>`;
    }).join("")}</div>
    ${reveal ? `<button class="btn-clear" type="button" data-act="regues">↺ 다시 예상해보기</button>`
             : `<button class="btn-clear" type="button" data-act="reveal">${doneBefore ? "정답 바로 보기" : "모르겠어요, 정답 보기"}</button>`}
    <div class="${reveal ? "" : "bp-locked"}">
      <div class="room-card-title">함수 · 누가 무슨 일을 맡을까?</div>
      <div class="bp-funcs">${bp.functions.map(f => `
        <div class="bp-func"><code>${escapeHtml(f.name)}</code><span>${escapeHtml(f.role)}</span><small class="text-dim">예: ${escapeHtml(f.io)}</small></div>`).join("")}</div>
      <div class="room-card-title">흐름</div>
      ${renderFlowChart(bp.flow)}
    </div>`;
  body.querySelectorAll("[data-pick]").forEach(btn => btn.addEventListener("click", () => {
    guess[btn.dataset.name] = btn.dataset.pick;
    renderProjectBlueprint(body, P);
    if (bp.data.every(d => guess[d.name])) markProjectStep(P, "blueprint");
  }));
  const rev = body.querySelector('[data-act="reveal"]');
  if (rev) rev.addEventListener("click", () => { guess.__revealed = true; renderProjectBlueprint(body, P); markProjectStep(P, "blueprint"); });
  const again = body.querySelector('[data-act="regues"]');
  if (again) again.addEventListener("click", () => { LEARN.bpGuess[P.id] = {}; renderProjectBlueprint(body, P); });
}

// ③ 전체 코드: 실행 + 부분별 설명 (누르면 코드에서 그 위치로 이동)
function renderProjectCode(body, P) {
  const parts = [
    ...P.blueprint.data.map(d => ({ key: d.name, label: d.name, tag: d.type, text: d.desc, find: new RegExp(`^\\s*${d.name.replace(/[^\w]/g, "")}\\s*=`, "m") })),
    ...P.blueprint.functions.map((f, i) => ({ key: f.name, label: f.name, tag: `함수 ${i + 1}`, text: f.role, io: f.io,
      find: new RegExp(`^\\s*def\\s+${f.name.split("(")[0].replace(/[^\w]/g, "")}\\s*\\(`, "m") }))
  ];
  body.innerHTML = `<div class="code-explain-layout"><div data-role="runner"></div>
    <aside class="code-parts">
      <div class="room-card-title">부분별 설명 <small class="text-dim">누르면 코드로 이동</small></div>
      ${parts.map((p, i) => `<button class="code-part" type="button" data-part="${i}">
        <code>${escapeHtml(p.label)}</code><span class="concept-pill">${escapeHtml(p.tag)}</span>
        <p>${escapeHtml(p.text)}</p>${p.io ? `<small class="text-dim">예: ${escapeHtml(p.io)}</small>` : ""}</button>`).join("")}
      <p class="room-note">이해가 안 되는 줄은 ④ 핵심 코드에서 개념을 바로 배울 수 있어요.</p>
    </aside></div>`;
  mountCodeRunner(body.querySelector('[data-role="runner"]'), P.code, { title: "전체 코드 (main.py)", note: "▶ 실행으로 결과를 먼저 보고, 오른쪽 설명을 눌러 함수 하나씩 읽어보세요." });
  const textarea = body.querySelector("textarea");
  body.querySelector('[data-act="run"]').addEventListener("click", () => markProjectStep(P, "code"));
  body.querySelectorAll("[data-part]").forEach(btn => btn.addEventListener("click", () => {
    const part = parts[Number(btn.dataset.part)];
    const lines = textarea.value.split("\n");
    let at = lines.findIndex(l => part.find.test(l));
    if (at < 0) at = lines.findIndex(l => l.includes(part.key.split("(")[0]));
    if (at < 0) { showToast("코드에서 그 부분을 찾지 못했어요.", "info", 2000); return; }
    // 함수면 다음 빈 줄 두 개(또는 다음 def) 전까지 선택
    let end = at + 1;
    while (end < lines.length && (lines[end].startsWith(" ") || lines[end].startsWith("\t") || (lines[end] === "" && lines[end + 1] && /^\s/.test(lines[end + 1])))) end++;
    const start = lines.slice(0, at).join("\n").length + (at ? 1 : 0);
    const stop = lines.slice(0, end).join("\n").length;
    textarea.focus({ preventScroll: true });
    textarea.setSelectionRange(start, stop);
    const lh = parseFloat(getComputedStyle(textarea).lineHeight) || 22;
    textarea.scrollTop = Math.max(0, (at - 2) * lh);
    textarea.closest(".editor-container").scrollIntoView({ behavior: "smooth", block: "nearest" });
    body.querySelectorAll("[data-part]").forEach(b => b.classList.toggle("active", b === btn));
  }));
}

/* ④ 핵심 코드 작업 화면 (프로젝트 맵 · 깡교수님 · 코드 · 개념 팝업 · 내 말로 설명하기)
   왼쪽: 함수 목록(큰 그림) + 깡교수님 안내/힌트 / 오른쪽: 고른 함수의 코드(핵심 줄 노란색) / 아래: 설명 입력 → 채점 */
const FX_CONCEPTS = {
  deque: { name: "큐 (Queue)", desc: "먼저 넣은 것을 먼저 꺼내는 자료구조예요. 줄 서기처럼 앞에서 꺼내요. 가까운 곳부터 차례로 살펴볼 때(BFS) 써요.", lesson: "ds_queue" },
  popleft: { name: "큐에서 꺼내기 popleft()", desc: "큐의 맨 앞(가장 먼저 넣은 것)을 꺼내요. 리스트의 pop(0)보다 훨씬 빨라요.", lesson: "ds_queue" },
  appendleft: { name: "앞에 넣기 appendleft()", desc: "deque의 맨 앞에 값을 넣어요.", lesson: "ds_queue" },
  append: { name: "뒤에 넣기 append()", desc: "리스트(또는 큐)의 맨 뒤에 값을 하나 넣어요. 스택에 쌓을 때도 append를 써요.", vocab: "append" },
  pop: { name: "꺼내기 pop()", desc: "리스트의 맨 뒤 값을 꺼내요. append와 짝을 이루면 '나중에 넣은 걸 먼저 꺼내는' 스택이 돼요.", vocab: "pop", lesson: "ds_stack" },
  set: { name: "집합 (set)", desc: "중복 없이 담는 그릇이에요. 'x in 집합'으로 있는지 아주 빨리 확인해서, 이미 간 곳(visited)을 기록할 때 좋아요.", vocab: "set", lesson: "ds_set" },
  add: { name: "집합에 넣기 add()", desc: "집합에 값을 하나 넣어요. 이미 있으면 아무 일도 안 일어나요.", vocab: "set", lesson: "ds_set" },
  dict: { name: "딕셔너리", desc: "키로 값을 바로 찾는 그릇이에요. 예: 이름 → 점수.", vocab: "dict", lesson: "ds_dict" },
  items: { name: "items()", desc: "딕셔너리의 (키, 값) 쌍을 하나씩 꺼내요. for 키, 값 in d.items(): 처럼 써요.", vocab: "items", lesson: "ds_dict" },
  get: { name: "get()", desc: "딕셔너리에서 키로 값을 꺼내되, 키가 없으면 오류 대신 기본값을 돌려줘요.", vocab: "get", lesson: "ds_dict" },
  for: { name: "for 반복", desc: "모음(리스트·문자열·딕셔너리…)에서 하나씩 꺼내며 같은 일을 반복해요.", vocab: "for" },
  while: { name: "while 반복", desc: "조건이 참인 동안 계속 반복해요. 큐가 빌 때까지(while q:) 같은 곳에 자주 써요.", vocab: "while" },
  if: { name: "if 조건", desc: "조건이 참일 때만 아래 줄을 실행해요.", vocab: "if" },
  in: { name: "in (포함 확인)", desc: "'x in 모음'은 x가 그 안에 있는지 True/False로 알려줘요. for와 함께 쓰면 하나씩 꺼내기예요.", vocab: "in" },
  return: { name: "return (돌려주기)", desc: "함수의 결과를 부른 곳으로 돌려주고 함수를 끝내요.", vocab: "return" },
  def: { name: "def (함수 만들기)", desc: "이름을 붙인 작업 묶음을 만들어요. 괄호 안은 받는 값(매개변수)이에요.", vocab: "def" },
  len: { name: "len()", desc: "길이(원소 개수)를 세요.", vocab: "len" },
  range: { name: "range()", desc: "연속된 정수를 만들어요. 끝 숫자는 포함되지 않아요.", vocab: "range" },
  enumerate: { name: "enumerate()", desc: "하나씩 꺼낼 때 번호(인덱스)도 함께 줘요.", vocab: "enumerate" },
  sorted: { name: "sorted()", desc: "정렬한 새 리스트를 돌려줘요. 원래 리스트는 그대로예요.", vocab: "sorted" },
  sum: { name: "sum()", desc: "숫자 모음을 모두 더해요.", vocab: "sum_max_min" },
  max: { name: "max()", desc: "가장 큰 값을 찾아요. key=로 기준을 정할 수 있어요.", vocab: "sum_max_min" },
  min: { name: "min()", desc: "가장 작은 값을 찾아요.", vocab: "sum_max_min" },
  round: { name: "round()", desc: "반올림해요. round(x, 1)은 소수 첫째 자리까지.", vocab: "abs_round" },
  split: { name: "split()", desc: "문자열을 기준 글자로 잘라 리스트로 만들어요.", vocab: "split" },
  partition: { name: "partition()", desc: "첫 번째 구분자를 기준으로 (앞, 구분자, 뒤) 세 조각으로 나눠요.", vocab: "split" },
  join: { name: "join()", desc: "리스트의 문자열들을 하나로 이어 붙여요.", vocab: "join" },
  print: { name: "print()", desc: "값을 화면에 출력해요.", vocab: "print" }
};
const FX_KEYWORDS = new Set(["def", "return", "for", "while", "if", "elif", "else", "in", "not", "and", "or", "import", "from", "break", "continue", "try", "except", "None", "True", "False", "lambda", "with", "as"]);

function fxFunctionLines(code, fname) {
  const lines = code.split("\n");
  const start = lines.findIndex(l => new RegExp(`^\\s*def\\s+${fname}\\s*\\(`).test(l));
  if (start < 0) return null;
  let end = start + 1;
  while (end < lines.length && (!lines[end].trim() || /^[ \t]/.test(lines[end]))) end++;
  while (end > start + 1 && !lines[end - 1].trim()) end--;
  return { start, lines: lines.slice(start, end) };
}

// 한 줄을 색칠하고, 개념 단어는 눌러서 설명을 볼 수 있게 감싼다 (문자열 · 주석은 그대로)
function fxHighlight(line) {
  const parts = line.split(/("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|#.*$)/);
  return parts.map((part, i) => {
    if (i % 2 === 1) return `<span class="${part.startsWith("#") ? "fx-cm" : "fx-str"}">${escapeHtml(part)}</span>`;
    return escapeHtml(part).replace(/\b([A-Za-z_]\w*)\b/g, (m) => {
      const c = FX_CONCEPTS[m];
      const kw = FX_KEYWORDS.has(m);
      if (c) return `<button type="button" class="fx-tok ${kw ? "fx-kw" : ""}" data-tok="${m}">${m}</button>`;
      return kw ? `<span class="fx-kw">${m}</span>` : m;
    });
  }).join("");
}

function fxFunctions(P) {
  return P.blueprint.functions.map(f => {
    const name = f.name.split("(")[0];
    const src = fxFunctionLines(P.code, name);
    const text = src ? src.lines.join("\n") : "";
    const tags = P.blueprint.data.filter(d => new RegExp(`\\b${d.name}\\b`).test(text)).map(d => d.type.split(/[ (]/)[0]);
    if (/popleft/.test(text) && /visited/.test(text)) tags.push("BFS");
    // 핵심 줄: 핵심 코드 카드와 같은 줄 → 없으면 자료구조를 다루는 첫 줄
    const core = P.core.find(c => text.includes(c.code.split("\n")[0].trim().slice(0, 24)));
    let key = -1;
    if (src) {
      if (core) key = src.lines.findIndex(l => l.includes(core.code.split("\n")[0].trim().slice(0, 24)));
      if (key < 0) key = src.lines.findIndex((l, i) => i > 0 && /deque\(|popleft|\.append\(|\.pop\(|\.add\(|\.items\(|\.get\(|set\(|\{/.test(l));
      if (key < 0) key = Math.min(1, src.lines.length - 1);
    }
    const tokInKey = src && key >= 0 ? (src.lines[key].match(/\b[A-Za-z_]\w*\b/g) || []).find(t => FX_CONCEPTS[t] && !FX_KEYWORDS.has(t)) : null;
    return { f, name, src, tags: [...new Set(tags)], core, key, concept: tokInKey ? FX_CONCEPTS[tokInKey].name : (core ? core.title : null) };
  }).filter(x => x.src);
}

function renderProjectCore(body, P) {
  const funcs = fxFunctions(P);
  if (!funcs.length) { renderProjectCoreCards(body, P); return; }
  LEARN.fx = LEARN.fx && LEARN.fx.pid === P.id ? LEARN.fx : { pid: P.id, idx: Math.max(0, funcs.findIndex(x => !(P.explained || []).includes(x.name))), hint: 0, drafts: {} };
  const S = LEARN.fx;
  S.idx = Math.min(S.idx, funcs.length - 1);
  const cur = funcs[S.idx];
  const done = P.explained || [];
  const file = (P.id.replace(/^proj_/, "") || "main") + ".py";

  body.innerHTML = `
    <div class="fx-work">
      <div class="fx-left">
        <div class="fx-map card">
          <div class="fx-eyebrow">PROJECT MAP · ${done.length} / ${funcs.length}</div>
          <div class="fx-map-title">큰 그림: ${escapeHtml(P.title)}</div>
          <ol class="fx-map-list">${funcs.map((x, i) => `
            <li><button type="button" class="fx-map-item ${i === S.idx ? "active" : ""} ${done.includes(x.name) ? "done" : ""}" data-fx="${i}">
              <span class="fx-check" aria-hidden="true">${done.includes(x.name) ? "✓" : i === S.idx ? "▶" : ""}</span>
              <span class="fx-map-name">${i + 1}. ${escapeHtml(x.f.role)}</span>
              <small>${escapeHtml(x.tags.join(" · ") || x.name)}</small>
            </button></li>`).join("")}</ol>
        </div>
        <div class="fx-coach card" data-role="coach">
          <svg data-px="bot" width="40" height="40" aria-hidden="true"></svg>
          <div><div class="fx-eyebrow">AI COACH 깡교수님</div><p data-role="coach-msg"></p></div>
        </div>
        <div class="fx-left-btns">
          <button class="btn btn-secondary" type="button" data-act="hint">${S.hint >= 3 ? "힌트 처음부터" : `${S.hint + 1}단계 힌트`}</button>
          <button class="btn btn-secondary" type="button" data-act="structure">전체 구조 다시 보기</button>
        </div>
      </div>
      <div class="fx-right card">
        <div class="fx-code-head"><span class="fx-file">${escapeHtml(file)}</span><span class="text-dim">④ 핵심 코드 · <code>${escapeHtml(cur.f.name)}</code></span>
          <small class="text-dim fx-code-help">밑줄 친 단어를 누르면 개념 설명</small></div>
        <div class="fx-code" data-role="code">${cur.src.lines.map((l, i) => `
          <div class="fx-line ${i === cur.key ? "key" : ""}"><span class="fx-no">${cur.src.start + i + 1}</span><span class="fx-src">${fxHighlight(l) || " "}</span></div>`).join("")}
        </div>
        <div class="fx-pop" data-role="pop" hidden></div>
      </div>
      <div class="fx-answer">
        <textarea class="form-input" data-role="answer" rows="2" maxlength="2000" placeholder="이 함수가 하는 일을 내 말로 설명해 보세요… (무엇을 받아서 → 무엇을 하고 → 무엇을 돌려주는지)"></textarea>
        <button class="btn btn-run" type="button" data-act="mic">말로 설명하기</button>
        <button class="btn btn-submit" type="button" data-act="grade">제출 및 채점</button>
      </div>
    </div>
    <details class="fx-cards"><summary>핵심 줄 카드 모아보기 (개념 레슨으로 바로 가기)</summary><div data-role="cards"></div></details>`;
  if (window.CcleCcleUI) CcleCcleUI.drawAllPixels(body);
  renderProjectCoreCards(body.querySelector('[data-role="cards"]'), P);

  const msg = body.querySelector('[data-role="coach-msg"]');
  const keyNo = cur.src.start + cur.key + 1;
  const intro = () => {
    msg.innerHTML = done.includes(cur.name)
      ? `이 함수는 설명을 통과했어요! 다른 함수도 골라 보세요.`
      : `이 함수는 <strong>${escapeHtml(cur.f.role)}</strong> 일을 맡아요. 노란 줄(${keyNo}번)에서 ${cur.concept ? `<strong>왜 ${escapeHtml(cur.concept)}를 쓰는지</strong>` : "무슨 일이 일어나는지"} 먼저 살펴보고, 다 보면 말로 설명해 봐요.`;
  };
  intro();

  const answer = body.querySelector('[data-role="answer"]');
  answer.value = S.drafts[cur.name] || "";
  answer.addEventListener("input", () => { S.drafts[cur.name] = answer.value; });

  body.querySelectorAll("[data-fx]").forEach(b => b.addEventListener("click", () => {
    stopFxMic();
    S.idx = Number(b.dataset.fx); S.hint = 0;
    renderProjectCore(body, P);
  }));

  // 단계별 힌트 (정답 문장을 바로 주지 않고 조금씩)
  body.querySelector('[data-act="hint"]').addEventListener("click", (e) => {
    if (S.hint >= 3) { S.hint = 0; intro(); e.currentTarget.textContent = "1단계 힌트"; return; }
    S.hint += 1;
    const hints = [
      `<strong>1단계</strong> · 함수 이름 <code>${escapeHtml(cur.f.name)}</code>의 괄호 안이 받는 값이에요. 맨 아래 <code>return</code> 줄이 돌려주는 값이고요. 이 둘부터 찾아보세요.`,
      `<strong>2단계</strong> · 예시로 보면: <code>${escapeHtml(cur.f.io || "")}</code>`,
      `<strong>3단계</strong> · ${cur.core ? fmt(cur.core.explain) : escapeHtml(cur.f.role)}`
    ];
    msg.innerHTML = hints[S.hint - 1];
    e.currentTarget.textContent = S.hint >= 3 ? "힌트 처음부터" : `${S.hint + 1}단계 힌트`;
  });
  body.querySelector('[data-act="structure"]').addEventListener("click", () => { LEARN.projectStep = "blueprint"; renderProject(); });

  // 개념 팝업
  const pop = body.querySelector('[data-role="pop"]');
  const codeBox = body.querySelector('[data-role="code"]');
  codeBox.addEventListener("click", (e) => {
    const tok = e.target.closest("[data-tok]");
    if (!tok) { pop.hidden = true; return; }
    const c = FX_CONCEPTS[tok.dataset.tok];
    pop.innerHTML = `
      <button class="fx-pop-x" type="button" aria-label="닫기">✕</button>
      <div class="fx-pop-title">개념: ${escapeHtml(c.name)}</div>
      <p>${escapeHtml(c.desc)}</p>
      <div class="fx-pop-btns">
        <button class="btn btn-run addword-btn" type="button" data-act="addword">＋ 내 단어 추가</button>
        ${c.lesson ? `<button class="btn btn-secondary" type="button" data-act="lesson">레슨 보기 ▶</button>` : ""}
      </div>`;
    pop.hidden = false;
    pop.querySelector(".fx-pop-x").addEventListener("click", () => { pop.hidden = true; });
    pop.querySelector('[data-act="addword"]').addEventListener("click", () =>
      openAddWord({ term: tok.dataset.tok, source: `${P.title} · ${cur.f.name}` }));
    const lb = pop.querySelector('[data-act="lesson"]');
    if (lb) lb.addEventListener("click", () => openTarget({ kind: "lesson", id: c.lesson, step: "concept" }));
  });

  // 말로 설명하기 (브라우저 음성 인식 → 입력칸에 받아 적기)
  const micBtn = body.querySelector('[data-act="mic"]');
  micBtn.addEventListener("click", () => {
    if (LEARN.fxMic) { stopFxMic(); return; }
    const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Rec) { showToast("이 브라우저는 음성 인식을 지원하지 않아요. 크롬·엣지에서 해보거나 직접 입력해주세요.", "info", 3500); answer.focus(); return; }
    const rec = new Rec();
    rec.lang = "ko-KR"; rec.interimResults = true; rec.continuous = true;
    const base = answer.value ? answer.value.trim() + " " : "";
    rec.onresult = (ev) => {
      let text = "";
      for (let i = 0; i < ev.results.length; i++) text += ev.results[i][0].transcript;
      answer.value = base + text;
      S.drafts[cur.name] = answer.value;
    };
    rec.onerror = (ev) => { if (ev.error === "not-allowed") showToast("마이크 권한을 허용해주세요. (휴대폰은 https 주소에서만 될 수 있어요)", "error", 4000); stopFxMic(); };
    rec.onend = () => stopFxMic();
    try { rec.start(); } catch (err) { return; }
    LEARN.fxMic = { rec, btn: micBtn };
    micBtn.textContent = "그만 말하기";
    micBtn.classList.add("listening");
  });

  // 제출 및 채점
  body.querySelector('[data-act="grade"]').addEventListener("click", async (e) => {
    const text = answer.value.trim();
    if (text.length < 2) { showToast("설명을 입력하거나 로 말해주세요.", "info", 2500); answer.focus(); return; }
    stopFxMic();
    const btn = e.currentTarget;
    btn.disabled = true;
    try {
      const r = await api(`/api/projects/${encodeURIComponent(P.id)}/explain`, { method: "POST", body: { func: cur.name, text } });
      msg.innerHTML = `
        <span class="fx-score ${r.passed ? "pass" : ""}">${r.score}점 ${r.passed ? "통과!" : "· 60점부터 통과"}</span>
        ${r.covered.length ? `<span class="fx-ok">잘 말한 것: ${r.covered.map(escapeHtml).join(", ")}</span>` : ""}
        ${r.tips.length ? `<span class="fx-tip">${r.tips.map(escapeHtml).join("<br>")}</span>` : ""}
        <details><summary>모범 설명 보기</summary>${escapeHtml(r.model_answer)}</details>`;
      if (r.passed && !(P.explained || []).includes(cur.name)) {
        P.explained = [...(P.explained || []), cur.name];
        applyRewardResponse(r, r.first_clear ? `${cur.f.name} 설명 통과!` : null);
        const item = body.querySelector(`[data-fx="${S.idx}"]`);
        if (item) { item.classList.add("done"); item.querySelector(".fx-check").textContent = "✓"; }
        body.querySelector(".fx-eyebrow").textContent = `PROJECT MAP · ${P.explained.length} / ${funcs.length}`;
        if (P.explained.length === funcs.length) showToast("모든 함수를 내 말로 설명했어요! 큰 그림이 완성됐어요.", "badge", 4500);
      } else if (r.user) {
        STATE.user = r.user; renderUserWidget(r.user);
      }
    } catch (err) {
      showToast(escapeHtml(err.message), "error");
    } finally {
      btn.disabled = false;
    }
  });
  markProjectStep(P, "core");
}

function stopFxMic() {
  const m = LEARN.fxMic;
  if (!m) return;
  LEARN.fxMic = null;
  try { m.rec.stop(); } catch (e) { /* 이미 멈춤 */ }
  m.btn.textContent = "말로 설명하기";
  m.btn.classList.remove("listening");
}

// 핵심 줄 카드 (예전 ④ 화면): 막히는 개념만 골라 배우고 돌아오기
function renderProjectCoreCards(body, P) {
  body.innerHTML = `<p class="room-note">프로젝트를 움직이는 핵심 줄들이에요. 이해가 안 되는 카드가 있으면 아래 버튼으로 관련 개념을 바로 배우고 돌아오세요.</p>
    <div class="core-grid">${P.core.map((c, i) => `
      <div class="card core-card">
        <div class="note-title">${i + 1}. ${escapeHtml(c.title)}</div>
        ${codeBlock(c.code)}
        <p class="rec-desc">${fmt(c.explain)}</p>
        <div class="uses-row">${c.links.map((l, j) => `<button class="btn btn-secondary core-link" type="button" data-core="${i}" data-link="${j}">${escapeHtml(l.label)} ▶</button>`).join("")}</div>
      </div>`).join("")}</div>`;
  body.querySelectorAll(".core-link").forEach(btn => btn.addEventListener("click", () => {
    const link = P.core[Number(btn.dataset.core)].links[Number(btn.dataset.link)];
    openTarget({ kind: link.kind, id: link.id, step: "concept" });
  }));
  markProjectStep(P, "core");
}

// ⑤ 과제: 프로젝트를 고치고 늘리는 코드 과제
function renderProjectTasks(body, P, view) {
  const t = P.tasks[LEARN.projectTaskIdx] || P.tasks[0];
  body.innerHTML = `<div class="stage-nav-bar" data-role="task-pills"></div><div data-role="task"></div>`;
  const pills = body.querySelector('[data-role="task-pills"]');
  P.tasks.forEach((task, i) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `stage-pill-btn ${task === t ? "active" : ""} ${task.cleared ? "cleared" : ""}`;
    btn.textContent = `${task.cleared ? "✓ " : ""}과제 ${i + 1}. ${task.title}`;
    btn.addEventListener("click", () => { LEARN.projectTaskIdx = i; renderProject(); });
    pills.appendChild(btn);
  });
  mountTaskEditor(body.querySelector('[data-role="task"]'), t, {
    onPassed: (res) => {
      const btn = pills.children[P.tasks.indexOf(t)];
      btn.classList.add("cleared");
      btn.textContent = `✓ 과제 ${P.tasks.indexOf(t) + 1}. ${t.title}`;
      if (res.project_completed) P.completed = true;
      if (P.tasks.every(x => x.cleared)) {
        if (!P.steps_done.includes("tasks")) P.steps_done = TD_STEPS.map(s => s[0]).filter(s => s === "tasks" || P.steps_done.includes(s));
        P.next_step = TD_STEPS.map(s => s[0]).find(s => !P.steps_done.includes(s)) || null;
        showToast("과제를 모두 통과했어요! ⑥ 완성 실행에서 내 코드가 합쳐진 프로그램을 돌려보세요.", "badge", 5000);
      }
      renderTopdownBar(P);
    }
  });
}

// ⑥ 완성 실행: 원래 코드 + 내가 통과한 과제 코드를 합쳐 한 번에 실행
async function renderProjectFinal(body, P) {
  body.innerHTML = '<div class="room-note">완성본을 조립하는 중...</div>';
  let F;
  try {
    F = await api(`/api/projects/${encodeURIComponent(P.id)}/final`);
  } catch (err) {
    body.innerHTML = `<div class="room-note">${escapeHtml(err.message)}</div>`;
    return;
  }
  body.innerHTML = `
    <div class="final-head ${F.all_done ? "done" : ""}">
      <div class="room-card-title">${F.all_done ? "완성된 프로젝트" : "조립 중인 프로젝트"} · ${escapeHtml(F.title)}</div>
      <p class="room-note">${F.all_done
        ? "과제를 모두 통과했어요! 원래 프로그램에 내가 만든 기능을 전부 합친 완성본이에요. ▶ 실행해서 최종 결과를 확인하세요."
        : `과제 ${F.included} / ${F.total}개가 합쳐졌어요. 아직 통과하지 않은 과제는 빠진 채로 실행돼요.`}</p>
      <div class="final-parts">${F.parts.map(p => `<span class="final-part ${p.included ? "on" : ""}">${p.included ? "✓" : "·"} 과제 ${p.no}. ${escapeHtml(p.title)}</span>`).join("")}</div>
      ${F.all_done ? "" : '<button class="btn btn-run" type="button" data-act="to-tasks">남은 과제 하러 가기 ▶</button>'}
    </div>
    <div data-role="runner"></div>`;
  const toTasks = body.querySelector('[data-act="to-tasks"]');
  if (toTasks) toTasks.addEventListener("click", () => {
    LEARN.projectStep = "tasks";
    LEARN.projectTaskIdx = Math.max(0, P.tasks.findIndex(t => !t.cleared));
    renderProject();
  });
  mountCodeRunner(body.querySelector('[data-role="runner"]'), F.code, {
    title: F.all_done ? "완성본 (final.py)" : "조립 중 (final.py)",
    note: "맨 아래 '내가 추가한 기능' 부분에서 내 과제 코드가 실제로 돌아가는 걸 볼 수 있어요."
  });
  if (F.all_done) {
    const runBtn = body.querySelector('[data-act="run"]');
    runBtn.addEventListener("click", () => {
      if (!(P.steps_done || []).includes("final")) CcleCcleUI.fx.good(runBtn, "최종 실행!", "COMPLETE!");
      markProjectStep(P, "final");
    });
  }
}

/* ========================================================
   실제 백엔드 프로젝트 (레벨 테스트로 배정 · 단계별 풀이)
   백엔드 프로젝트는 단계마다 코드 · 개념 · 힌트 · 문제 하나로 되어 있어서
   체험용 Top-down 6단계 화면 대신 이 화면으로 연다 (js/backend-api.js 참고)
   ======================================================== */
const COURSE_ID_PREFIX = "bk:";
const COURSE_QUIZ_LABEL = { choice: "객관식", blank: "빈칸 채우기", order: "순서 맞추기", function: "함수 만들기" };

function courseShelfHtml(courses, placementDone) {
  const title = `<div class="room-card-title project-shelf-title">내 학습 프로젝트</div>`;
  if (!courses.length) {
    return `${title}<div class="room-note">${placementDone === false
      ? '레벨 테스트를 보면 수준에 맞는 프로젝트가 배정돼요. <button class="btn btn-secondary btn-sm" type="button" data-act="placement">레벨 테스트 보기</button>'
      : "아직 배정된 프로젝트가 없어요."}</div>`;
  }
  return `${title}<div class="project-grid">${courses.map(c => {
    const pr = c.progress;
    const state = !pr ? "" : c.completed ? "모든 단계 완료" : `단계 ${pr.completed} / ${pr.total} 완료`;
    return `
    <div class="card project-card ${c.completed ? "completed" : ""} ${c.current ? "recommended" : ""}">
      ${c.current ? '<span class="project-fit">지금 배정된 프로젝트</span>' : ""}
      <div class="project-card-top"><span class="concept-pill">${c.is_sample ? "샘플" : c.current ? "배정" : "지난 프로젝트"}</span></div>
      <div class="note-title">${escapeHtml(c.title)}</div>
      ${c.overview ? `<p class="rec-desc">${escapeHtml(c.overview)}</p>` : ""}
      ${pr ? `<div class="td-progress"><i style="width:${Math.round(pr.completed / pr.total * 100)}%"></i><span>${state}</span></div>` : ""}
      <div class="project-card-foot"><small>${pr ? "" : escapeHtml(state)}</small>
        <button class="btn btn-run" type="button" data-course="${escapeHtml(c.id)}">${pr && pr.completed ? "이어서 하기" : "시작하기"} ▶</button></div>
    </div>`;
  }).join("")}</div>`;
}

async function openCourse(id, stepId = null) {
  try {
    const q = stepId ? `?step=${encodeURIComponent(stepId)}` : "";
    LEARN.project = await api(`/api/projects/${encodeURIComponent(id)}${q}`);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    return;
  }
  LEARN.courseOrder = null;
  renderCourse();
}

function courseSourceHtml(a) {
  const link = (url, text) => `<a href="${escapeHtml(url)}" target="_blank" rel="noopener">${escapeHtml(text)}</a>`;
  return `<details class="room-note course-source"><summary>출처</summary>
    ${link(a.url, `${a.provider} · ${a.title}`)} (${escapeHtml(a.revision)}) ·
    ${link(a.licenseUrl, a.license)} · ${link(a.noticeUrl, "고지문")}<br>${escapeHtml(a.changes)}</details>`;
}

function renderCourse() {
  stopFxMic();
  const C = LEARN.project;
  const view = document.getElementById("project-view");
  const pr = C.progress;
  const allDone = pr.completed >= pr.total;
  const word = C.step.vocabulary;
  view.innerHTML = `
    <button class="btn-clear project-back" type="button" data-act="back">◀ 프로젝트 목록</button>
    <div class="game-hud lesson-hud">
      <div>
        <span class="hud-stage-title">${escapeHtml(C.title)}</span>
        <span class="concept-pill">${C.isSample ? "샘플 프로젝트" : "배정 프로젝트"}</span>
        ${allDone ? '<span class="cleared-tag">모든 단계 완료</span>' : ""}
        ${C.overview ? `<div class="hud-stage-desc">${escapeHtml(C.overview)}</div>` : ""}
      </div>
    </div>
    <div class="td-progress"><i style="width:${Math.round(pr.completed / pr.total * 100)}%"></i><span>단계 ${pr.completed} / ${pr.total} 완료 · 지금 ${C.stepNumber}단계</span></div>
    <div class="lesson-step-body">
      <!-- AI 맞춤 · 종합 실습 과제와 같은 모양: 배지 + 제목 / 진한 설명 / 코드(빈칸 노란 칸) / 문제 / 힌트(아래) -->
      <div class="code-mission task-box studio-task course-task">
        <div class="code-mission-head"><span class="code-mission-badge">${C.stepNumber}단계 과제</span><strong>${escapeHtml(C.step.title)}</strong></div>
        <div class="code-mission-inst studio-inst">${fmt(C.step.concept)}</div>
        ${codeBlock(C.step.code)}
        <div data-role="quiz"></div>
        <div class="course-hint">${hintLadderHtml(C.step.hints || C.step.hint)}</div>
      </div>
      ${word ? `<div class="card room-card course-word">
        <div class="room-card-title">이 단계의 단어</div>
        <div class="uses-row"><span class="game-item-chip">${escapeHtml(word.term)}</span>
          ${word.saved
            ? '<span class="room-note">✓ 단어장에 있어요</span>'
            : '<button class="btn btn-secondary btn-sm" type="button" data-act="save-word">단어장에 담기</button>'}</div>
        <p class="room-note">${escapeHtml(word.definition)}</p>
      </div>` : ""}
      ${C.explanation && window.BackendFeatures ? '<div class="card room-card" data-role="explain"></div>' : ""}
      ${C.attribution ? courseSourceHtml(C.attribution) : ""}
    </div>`;
  view.querySelector('[data-act="back"]').addEventListener("click", async () => {
    LEARN.project = null;
    await loadProjects();
  });
  const save = view.querySelector('[data-act="save-word"]');
  if (save) save.addEventListener("click", async () => {
    save.disabled = true;
    try {
      await api(`/api/vocab/${encodeURIComponent(word.id)}`, { method: "PUT" });
      LEARN.vocab = null;
      word.saved = true;
      save.textContent = "✓ 단어장에 담았어요";
    } catch (err) {
      save.disabled = false;
      showToast(escapeHtml(err.message), "error");
    }
  });
  renderCourseQuiz(view.querySelector('[data-role="quiz"]'), C);
  markBlanks(view);
  if (window.BackendFeatures) BackendFeatures.mountCourse(view, C);
  const scroller = view.closest(".app-window-body");
  if (scroller) scroller.scrollTop = 0;
}

// 빈칸 문제의 '___'를 눈에 띄는 칸으로 (문제 문장 · 단계 코드 둘 다)
function markBlanks(root) {
  root.querySelectorAll("pre, .tracer-question-banner").forEach(el => {
    if (!/_{3,}/.test(el.textContent)) return;
    el.innerHTML = el.innerHTML.replace(/_{3,}/g, '<span class="blank-slot" title="빈칸">？</span>');
  });
}

function renderCourseQuiz(box, C) {
  const q = C.quiz;
  box.classList.add("card", "quiz-card");
  let input = "";
  if (q.kind === "choice") {
    input = `<div class="tracer-options-grid">${q.choices.map((c, i) =>
      `<button class="tracer-option-card" type="button" data-pick="${i}"><span class="opt-no">${i + 1}.</span><span>${escapeHtml(c)}</span></button>`).join("")}</div>`;
  } else if (q.kind === "blank") {
    input = `<form class="gen-row" data-role="blank"><input class="form-input" type="text" maxlength="255" placeholder="___ 에 들어갈 답" aria-label="빈칸 답" required>
      <button class="btn btn-run" type="submit">제출</button></form>`;
  } else if (q.kind === "order") {
    LEARN.courseOrder = LEARN.courseOrder || q.choices.map((_, i) => i);
    input = `<ol class="course-order">${LEARN.courseOrder.map((ci, pos) => `
      <li><code>${escapeHtml(q.choices[ci])}</code>
        <button class="btn-clear" type="button" data-move="${pos}:-1" ${pos === 0 ? "disabled" : ""} aria-label="위로">▲</button>
        <button class="btn-clear" type="button" data-move="${pos}:1" ${pos === LEARN.courseOrder.length - 1 ? "disabled" : ""} aria-label="아래로">▼</button></li>`).join("")}</ol>
      <button class="btn btn-run" type="button" data-act="submit-order">이 순서로 제출</button>`;
  } else if (q.kind === "function") {
    input = `<div class="editor-container code-mission-editor"><textarea class="code-textarea" data-role="code" spellcheck="false" aria-label="함수 코드">${escapeHtml(q.starterCode || "")}</textarea></div>
      <div class="code-mission-actions"><span class="spacer"></span><button class="btn btn-run" type="button" data-act="submit-code">채점하기 ▶</button></div>`;
  }
  box.innerHTML = `
    <div class="quiz-card-head"><span class="code-mission-badge">${escapeHtml(COURSE_QUIZ_LABEL[q.kind] || "문제")}</span></div>
    <div class="tracer-question-banner">${escapeHtml(q.prompt)}</div>
    ${input}
    <div class="tracer-explanation" data-role="result" style="display:none;"></div>`;

  const result = box.querySelector('[data-role="result"]');
  const submit = async (answer, controls) => {
    controls.forEach(c => { c.disabled = true; });
    try {
      const res = await api(`/api/projects/${encodeURIComponent(C.id)}/quiz`, { method: "POST", body: { questionId: q.id, answer } });
      applyRewardResponse(res);
      loadHome();
      C.progress = res.progress;
      const finished = res.progress.completed >= res.progress.total;
      // 정답이면 다음으로 가는 버튼만, 오답이면 닫기 전까지 남는 메모지 (아래 해설 칸 없음)
      result.style.display = res.correct ? "block" : "none";
      result.className = "course-next";
      result.innerHTML = res.correct ? (finished
        ? '<button class="btn btn-secondary" type="button" data-act="home">모든 단계 완료 · 프로젝트 목록으로</button>'
        : '<button class="btn btn-run" type="button" data-act="next">다음 단계 ▶</button>') : "";
      if (res.correct) {
        const old = box.querySelector(".miss-note");
        if (old) old.remove();
        const next = result.querySelector('[data-act="next"]');
        if (next) next.addEventListener("click", () => openCourse(C.id));
        const home = result.querySelector('[data-act="home"]');
        if (home) home.addEventListener("click", async () => { LEARN.project = null; await loadProjects(); });
      } else {
        if (window.CcleCcleUI && CcleCcleUI.fx) {
          const memo = CcleCcleUI.fx.miss(box, {
            title: "아쉬워요! 다시 도전해보세요",
            html: `<p>위의 힌트를 1단계부터 열어보세요.</p><p class="miss-sub">틀린 답은 오답 노트와 틀린 개념에 모아뒀어요.</p>
              <div class="miss-actions">${addWordButton(C.title || "가상 프로젝트")}</div>`
          });
          if (memo) bindAddWord(memo);
        }
        controls.forEach(c => { c.disabled = false; });
        loadWrongNotes();
        LEARN.vocab = null;
      }
    } catch (err) {
      controls.forEach(c => { c.disabled = false; });
      showToast(escapeHtml(err.message), "error");
    }
  };

  if (q.kind === "choice") {
    const picks = [...box.querySelectorAll("[data-pick]")];
    picks.forEach(b => b.addEventListener("click", () => {
      picks.forEach(x => x.classList.toggle("picked", x === b));
      submit(Number(b.dataset.pick), picks);
    }));
  } else if (q.kind === "blank") {
    const form = box.querySelector('[data-role="blank"]');
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const field = form.querySelector("input");
      if (field.value.trim()) submit(field.value, [field, form.querySelector("button")]);
    });
  } else if (q.kind === "order") {
    box.querySelectorAll("[data-move]").forEach(b => b.addEventListener("click", () => {
      const [pos, dir] = b.dataset.move.split(":").map(Number);
      const order = LEARN.courseOrder;
      [order[pos], order[pos + dir]] = [order[pos + dir], order[pos]];
      renderCourseQuiz(box, C);
    }));
    const btn = box.querySelector('[data-act="submit-order"]');
    btn.addEventListener("click", () => submit([...LEARN.courseOrder], [btn]));
  } else if (q.kind === "function") {
    const area = box.querySelector('[data-role="code"]');
    attachPythonEditor(area);
    fitEditorHeight(area, 6, 24);
    const btn = box.querySelector('[data-act="submit-code"]');
    btn.addEventListener("click", () => { if (area.value.trim()) submit(area.value, [btn, area]); });
  }
}

