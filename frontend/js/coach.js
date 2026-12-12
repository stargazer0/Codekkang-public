// static/js/coach.js - AI 코치 깡교수님
// 가입 레벨 테스트 · 내 수준 & 맞춤 학습법 · 말로 설명하기(스피치 채점)
// 채점·추천은 백엔드가 한다 (API 명세: docs/API_명세서.md). 지금은 규칙 기반이고, 나중에 LLM 엔진으로 바꿔도 응답 모양은 같다.

const COACH = {
  tab: "plan",
  rec: null,
  topics: null,
  topicId: null,
  topicFilter: "mine",     // mine(내 수준) / all / concept / project
  result: null,
  rec_engine: null,
  speech: { recognizer: null, listening: false, startedAt: 0, elapsed: 0, timer: null, finalText: "" }
};

function setupCoachUI() {
  document.querySelectorAll("#coach-tabs [data-ctab]").forEach(btn => {
    btn.addEventListener("click", () => { COACH.tab = btn.dataset.ctab; renderCoach(); });
  });
  document.getElementById("btn-close-placement").addEventListener("click", () => closePlacement(true));
}

async function loadCoach() {
  const pending = LEARN.pending && LEARN.pending.coach_tab;
  if (pending) { COACH.tab = pending; LEARN.pending = null; }
  await renderCoach();
}

async function renderCoach() {
  document.querySelectorAll("#coach-tabs [data-ctab]").forEach(b => b.classList.toggle("active", b.dataset.ctab === COACH.tab));
  if (COACH.tab === "speech") return renderSpeech();
  return renderPlan();
}

/* ========================================================
   1. 내 수준 & 맞춤 학습법
   ======================================================== */
const AXIS_ICON = { concept: "", code: "", design: "", explain: "" };

async function renderPlan() {
  const view = document.getElementById("coach-view");
  view.innerHTML = '<div class="room-note">깡교수님이 학습 기록을 살펴보는 중...</div>';
  try {
    COACH.rec = await api("/api/coach/recommend");
  } catch (err) {
    view.innerHTML = `<div class="room-note">${escapeHtml(err.message)}</div>`;
    return;
  }
  const R = COACH.rec;
  // 내 수준은 사용자 정보(레벨 테스트 · 직접 고르기 · 난이도 조정)를 따른다
  const myLevel = STATE.user && Number(STATE.user.skill_level);
  if (myLevel) {
    R.level_num = myLevel; R.level = LEVEL_NAME[myLevel]; R.needs_placement = false;
    if (STATE.user.level_chosen) R.level_source = "직접 고른 수준 + 학습 기록";
  }
  document.getElementById("coach-engine-tag").textContent = R.engine === "rule" ? "규칙 기반 코치" : "AI 코치";
  const lv = R.level_num;
  view.innerHTML = `
    <div class="coach-plan">
      <section class="coach-level card">
        <div class="coach-level-badge lv-${lv}"><small>내 수준</small><strong>${escapeHtml(R.level)}</strong></div>
        <div class="coach-level-info">
          <div class="coach-level-title">${R.overall === null ? "아직 판단할 기록이 없어요" : `종합 점수 ${R.overall}점`}</div>
          <div class="room-note">판단 근거: ${escapeHtml(R.level_source)}${R.weakest ? ` · 가장 보완할 부분: <strong>${escapeHtml(R.weakest)}</strong>` : ""}</div>
          <div class="coach-level-actions">
            <button class="btn ${R.needs_placement ? "btn-submit" : "btn-secondary"}" type="button" data-act="placement">${R.needs_placement ? "레벨 테스트 보기 (3분)" : "레벨 테스트 다시 보기"}</button>
          </div>
          <div class="level-box" data-role="level-box"></div>
        </div>
      </section>

      <section class="coach-axes card">
        <div class="room-card-title">영역별 점수 <small class="text-dim">기록이 쌓일수록 정확해져요</small></div>
        ${Object.entries(R.axes).map(([k, a]) => `
          <div class="axis-row">
            <span class="axis-name">${AXIS_ICON[k] || ""} ${escapeHtml(a.label)}</span>
            <div class="axis-bar"><i style="width:${a.score === null ? 0 : a.score}%"></i></div>
            <span class="axis-val">${a.score === null ? "기록 없음" : `${a.score}점`}</span>
          </div>`).join("")}
      </section>

      <section class="coach-method card">
        <div class="room-card-title">깡교수님 추천 학습법 · ${escapeHtml(R.method.title)}</div>
        <p>${escapeHtml(R.method.desc)}</p>
        <ol class="method-steps">${R.method.steps.map(s => `<li>${escapeHtml(s)}</li>`).join("")}</ol>
      </section>

      <section class="coach-actions card">
        <div class="room-card-title">지금 할 일</div>
        <div class="action-list">${R.actions.map((a, i) => `
          <button class="action-item" type="button" data-action="${i}">
            <span class="action-no">${i + 1}</span>
            <span class="action-body"><strong>${escapeHtml(a.title)}</strong><small>${escapeHtml(a.desc)}</small></span>
            <span class="action-go">▶</span>
          </button>`).join("")}</div>
      </section>

      <section class="coach-code card">
        <div class="room-card-title">가상 프로젝트 코드 채점 <small class="text-dim">어려운 프로젝트·큰 과제일수록 가중치가 커요</small></div>
        ${R.project_code.projects.length ? `
          <p class="room-note">과제 점수 = 통과 100점 − 힌트 단계당 15점 − 통과 전 실패 1회당 8점(최대 32점) · 미통과는 맞힌 테스트 비율 × 50점<br>가중치 = 과제 EXP × 프로젝트 난이도(하 1 · 중 2 · 상 3)</p>
          <div class="code-score-list">${R.project_code.projects.map(p => `
            <details class="code-score">
              <summary><span>${escapeHtml(p.title)} ${levelBadge({ 하: 1, 중: 2, 상: 3 }[p.level], "")}</span><strong>${p.score}점</strong></summary>
              <table><thead><tr><th>과제</th><th>점수</th><th>가중치</th><th>힌트</th><th>실패</th></tr></thead>
              <tbody>${p.tasks.map(t => `<tr><td>${t.passed ? "✓" : "·"} ${escapeHtml(t.title)}</td><td>${t.score}</td><td>×${t.weight}</td><td>${t.hints}</td><td>${t.fails}</td></tr>`).join("")}</tbody></table>
            </details>`).join("")}</div>
          <div class="code-score-total">프로젝트 가중 코드 점수 <strong>${R.project_code.score}점</strong>${R.lesson_score !== null && R.lesson_score !== undefined ? ` · 레슨 과제 ${R.lesson_score}점 (코드 점수 = 프로젝트 70% + 레슨 30%)` : ""}</div>`
        : '<p class="room-note">아직 가상 프로젝트 과제를 제출한 기록이 없어요. 과제를 제출하면 코드 채점 결과가 수준 판정에 반영돼요.</p>'}
      </section>
    </div>`;
  view.querySelector('[data-act="placement"]').addEventListener("click", () => openPlacement(true));
  renderLevelBox(view.querySelector('[data-role="level-box"]'));
  view.querySelectorAll("[data-action]").forEach(btn => btn.addEventListener("click", () => runCoachAction(R.actions[Number(btn.dataset.action)])));
}

function runCoachAction(a) {
  if (!a || !a.open) return;
  if (a.open.tab === "tab-nav-coach") {
    COACH.tab = a.open.coach_tab || "plan";
    renderCoach();
  } else if (a.open.tab) {
    openPane(a.open.tab);
  } else {
    openTarget(a.open);
  }
}

/* ========================================================
   2. 레벨 테스트 (가입 직후 자동 · 언제든 다시)
   ======================================================== */
const PLACE = { data: null, idx: -1, answers: [], experience: 1, onDone: null, onboarding: false };

// opts.onboarding: 회원가입 직후 흐름(튜토리얼 → 레벨 테스트 → 관심사) — 결과 화면에서 '다음: 관심사 고르기'로 이어진다
// opts.onDone: 레벨 테스트 창이 닫힐 때(완료 · 나중에) 한 번 불린다
async function openPlacement(force = false, opts = {}) {
  PLACE.onDone = opts.onDone || null;
  PLACE.onboarding = !!opts.onboarding;
  const modal = document.getElementById("placement-modal");
  const body = document.getElementById("placement-body");
  if (!force) {
    try { if (sessionStorage.getItem("kkang_placement_later")) return finishPlacement(); } catch (e) { /* 무시 */ }
  }
  try {
    PLACE.data = await api("/api/placement");
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    return finishPlacement();
  }
  if (PLACE.data.done && !force) return finishPlacement();
  PLACE.idx = -1;
  PLACE.answers = [];
  modal.classList.add("open");
  renderPlacementStep(body);
}

function finishPlacement() {
  const cb = PLACE.onDone;
  PLACE.onDone = null;
  PLACE.onboarding = false;
  if (cb) cb();
}

function closePlacement(later) {
  document.getElementById("placement-modal").classList.remove("open");
  const onboarding = PLACE.onboarding;
  finishPlacement();
  if (onboarding) return;   // 가입 직후 흐름은 다음 단계(관심사)로 바로 이어진다
  if (later) {
    try { sessionStorage.setItem("kkang_placement_later", "1"); } catch (e) { /* 무시 */ }
    showToast("레벨 테스트는 바탕화면의 '깡교수님 코치'에서 언제든 볼 수 있어요.", "info", 3500);
  }
}

function renderPlacementStep(body) {
  const qs = PLACE.data.questions;
  if (PLACE.idx === -1) {
    body.innerHTML = `
      <div class="placement-intro">
        <p>안녕하세요, 저는 <strong>깡교수님</strong>이에요! 먼저 지금 실력을 살짝 볼게요. 틀려도 괜찮아요 — <strong>모르면 '모르겠어요'</strong>를 고르는 게 더 정확해요.</p>
        <div class="room-card-title">코딩 경험이 어느 정도예요?</div>
        <div class="tracer-options-grid placement-exp">${PLACE.data.experience.map((e, i) =>
          `<button class="tracer-option-card ${PLACE.experience === i ? "picked" : ""}" type="button" data-exp="${i}"><span class="opt-no">${i + 1}.</span><span>${escapeHtml(e)}</span></button>`).join("")}</div>
        <button class="btn btn-submit btn-modal-full" type="button" data-act="start">테스트 시작 ▶</button>
        <button class="btn-clear placement-skip" type="button" data-act="self-pick">테스트 건너뛰고 수준 직접 고르기</button>
      </div>`;
    body.querySelectorAll("[data-exp]").forEach(b => b.addEventListener("click", () => {
      PLACE.experience = Number(b.dataset.exp);
      body.querySelectorAll("[data-exp]").forEach(x => x.classList.toggle("picked", x === b));
    }));
    body.querySelector('[data-act="start"]').addEventListener("click", () => { PLACE.idx = 0; renderPlacementStep(body); });
    body.querySelector('[data-act="self-pick"]').addEventListener("click", () => renderSelfPick(body));
    return;
  }
  const q = qs[PLACE.idx];
  body.innerHTML = `
    <div class="placement-progress"><i style="width:${Math.round(PLACE.idx / qs.length * 100)}%"></i></div>
    <div class="placement-q">
      <div class="quiz-card-head"><span class="code-mission-badge">${PLACE.idx + 1} / ${qs.length}</span>${q.level ? levelBadge({ 하: 1, 중: 2, 상: 3 }[q.level]) : ""}</div>
      <div class="tracer-question-banner">${escapeHtml(q.question)}</div>
      ${q.code ? codeBlock(q.code) : ""}
      <div class="tracer-options-grid">${q.options.map((o, i) =>
        `<button class="tracer-option-card" type="button" data-pick="${i}"><span class="opt-no">${i + 1}.</span><span>${escapeHtml(o)}</span></button>`).join("")}
        <button class="tracer-option-card" type="button" data-pick="-1"><span class="opt-no">${q.options.length + 1}.</span><span>모르겠어요</span></button></div>
      <div class="placement-nav">
        ${PLACE.idx > 0 ? '<button class="btn btn-secondary" type="button" data-act="back">◀ 이전</button>' : "<span></span>"}
      </div>
      ${q.attribution ? placementSourceHtml(q.attribution) : ""}
    </div>`;
  body.querySelectorAll("[data-pick]").forEach(b => b.addEventListener("click", () => {
    PLACE.answers[PLACE.idx] = Number(b.dataset.pick);
    if (PLACE.idx < qs.length - 1) { PLACE.idx += 1; renderPlacementStep(body); }
    else submitPlacement(body);
  }));
  const back = body.querySelector('[data-act="back"]');
  if (back) back.addEventListener("click", () => { PLACE.idx -= 1; renderPlacementStep(body); });
}

// 공개 문제를 각색한 문항의 출처 · 라이선스 고지 (백엔드 문항의 attribution)
function placementSourceHtml(a) {
  const link = (url, text) => `<a href="${escapeHtml(url)}" target="_blank" rel="noopener">${escapeHtml(text)}</a>`;
  return `<details class="room-note placement-source"><summary>출처</summary>
    ${link(a.url, `${a.provider} · ${a.title}`)} (${escapeHtml(a.revision)}) ·
    ${link(a.licenseUrl, a.license)} · ${link(a.noticeUrl, "고지문")}<br>${escapeHtml(a.changes)}</details>`;
}

// 레벨 테스트를 건너뛰고 초급 · 중급 · 고급을 직접 고른다 (보고서 2.2 회원·난이도)
function renderSelfPick(body) {
  body.innerHTML = `
    <div class="placement-intro">
      <p>지금 실력에 맞는 수준을 골라주세요. 풀다 보면 깡교수님이 난이도를 올리거나 내리자고 제안해드려요.</p>
      ${levelPickerHtml(0)}
      <div class="modal-action-row"><button class="btn btn-secondary" type="button" data-act="back">◀ 테스트 보기</button></div>
    </div>`;
  body.querySelector('[data-act="back"]').addEventListener("click", () => { PLACE.idx = -1; renderPlacementStep(body); });
  body.querySelectorAll("[data-pick-level]").forEach(b => b.addEventListener("click", async () => {
    body.querySelectorAll("[data-pick-level]").forEach(x => { x.disabled = true; });
    try {
      await setMyLevel(Number(b.dataset.pickLevel), "placement_skip");
      if (window.CcleCcleUI) CcleCcleUI.refreshDesktop();
      try { sessionStorage.removeItem("kkang_placement_later"); } catch (e) { /* 무시 */ }
      closePlacement(false);
      if (document.getElementById("pane-coach").classList.contains("active")) renderCoach();
    } catch (err) {
      body.querySelectorAll("[data-pick-level]").forEach(x => { x.disabled = false; });
      showToast(escapeHtml(err.message), "error");
    }
  }));
}

async function submitPlacement(body) {
  body.innerHTML = '<div class="room-note">깡교수님이 채점하는 중...</div>';
  try {
    const res = await api("/api/placement", { method: "POST", body: { answers: PLACE.answers, experience: PLACE.experience } });
    STATE.user = res.user;
    renderUserWidget(res.user);
    if (window.CcleCcleUI) CcleCcleUI.refreshDesktop();
    const M = res.recommend.method;
    const unknownCount = PLACE.answers.filter(answer => answer === -1).length;
    body.innerHTML = `
      <div class="placement-result">
        <div class="coach-level-badge lv-${res.level}"><small>내 수준</small><strong>${escapeHtml(res.level_label)}</strong></div>
        <div>
          <div class="coach-level-title">${res.score} / ${res.max}점 · 난이도 '${escapeHtml(res.level_label)}'부터 시작해요</div>
          <div class="room-note">${Object.entries(res.per_level).map(([k, v]) => `${k} ${v.correct}/${v.total}`).join(" · ")}${unknownCount ? ` · 모르겠어요 ${unknownCount}문항` : ""}</div>
        </div>
      </div>
      <div class="coach-method">
        <div class="room-card-title">추천 학습법 · ${escapeHtml(M.title)}</div>
        <p>${escapeHtml(M.desc)}</p>
        <ol class="method-steps">${M.steps.map(s => `<li>${escapeHtml(s)}</li>`).join("")}</ol>
      </div>
      ${PLACE.onboarding ? `
      <div class="modal-action-row">
        <button class="btn btn-submit" type="button" data-act="next">다음: 관심사 고르기 ▶</button>
      </div>` : `
      <div class="modal-action-row">
        <button class="btn btn-secondary" type="button" data-act="plan">자세한 분석 보기</button>
        <button class="btn btn-submit" type="button" data-act="go">추천대로 시작하기</button>
      </div>`}`;
    if (PLACE.onboarding) {
      body.querySelector('[data-act="next"]').addEventListener("click", () => closePlacement(false));
      return;
    }
    body.querySelector('[data-act="plan"]').addEventListener("click", () => {
      closePlacement(false);
      COACH.tab = "plan";
      openPane("tab-nav-coach");
    });
    body.querySelector('[data-act="go"]').addEventListener("click", () => {
      closePlacement(false);
      const first = res.recommend.actions.find(a => a.open) || { open: { tab: "tab-nav-daily" } };
      runCoachAction(first);
    });
    if (document.getElementById("pane-coach").classList.contains("active")) renderCoach();
  } catch (err) {
    body.innerHTML = `<div class="room-note">${escapeHtml(err.message)}</div>`;
  }
}

/* ========================================================
   3. 말로 설명하기: 마이크로 말하면 깡교수님이 듣고 보완점과 점수를 알려준다
   ======================================================== */
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

async function renderSpeech() {
  const view = document.getElementById("coach-view");
  if (!COACH.topics) {
    view.innerHTML = '<div class="room-note">주제를 불러오는 중...</div>';
    try {
      const data = await api("/api/speech/topics");
      COACH.topics = data.topics;
    } catch (err) {
      view.innerHTML = `<div class="room-note">${escapeHtml(err.message)}</div>`;
      return;
    }
  }
  const myLv = (STATE.user && STATE.user.skill_level) || 1;
  const filters = [["mine", `내 수준(${LEVEL_NAME[myLv]})`], ["all", "전체"], ["concept", "개념 설명"], ["project", "프로젝트 발표"]];
  const list = COACH.topics.filter(t => COACH.topicFilter === "all" ? true
    : COACH.topicFilter === "mine" ? t.level_num === myLv
    : t.kind === COACH.topicFilter);
  if (!COACH.topicId || !COACH.topics.some(t => t.id === COACH.topicId)) COACH.topicId = (list[0] || COACH.topics[0]).id;
  const T = COACH.topics.find(t => t.id === COACH.topicId);

  view.innerHTML = `
    <div class="speech-layout">
      <aside class="speech-topics">
        <div class="stage-nav-bar">${filters.map(([id, label]) =>
          `<button class="stage-pill-btn ${COACH.topicFilter === id ? "active" : ""}" type="button" data-filter="${id}">${escapeHtml(label)}</button>`).join("")}</div>
        <div class="topic-list">${(list.length ? list : COACH.topics).map(t => `
          <button class="topic-item ${t.id === COACH.topicId ? "active" : ""}" type="button" data-topic="${escapeHtml(t.id)}">
            <span>${escapeHtml(t.title)}</span>
            <small>${levelBadge(t.level_num, "")} ${t.best !== null && t.best !== undefined ? `최고 ${t.best}점` : "도전 전"}</small>
          </button>`).join("")}</div>
      </aside>
      <section class="speech-main card">
        <div class="quiz-card-head">${levelBadge(T.level_num)}<span class="concept-pill">${T.kind === "project" ? "프로젝트 발표" : "개념 설명"}</span></div>
        <h3 class="speech-title">${escapeHtml(T.title)}</h3>
        <p class="speech-prompt">${escapeHtml(T.prompt)}</p>
        <details class="speech-checklist"><summary>깡교수님이 듣는 포인트 ${T.checklist.length}개 (먼저 혼자 해보고 펼쳐보세요)</summary>
          <ul>${T.checklist.map(c => `<li>${escapeHtml(c)}</li>`).join("")}</ul></details>
        <div class="speech-recorder">
          <button class="mic-btn" type="button" data-act="mic" ${SpeechRec ? "" : "disabled"} aria-pressed="false">
            <svg data-px="mic" width="28" height="28" aria-hidden="true"></svg><span data-role="mic-label">${SpeechRec ? "눌러서 말하기" : "이 브라우저는 음성 인식 미지원"}</span>
          </button>
          <span class="speech-timer" data-role="timer">0:00</span>
          <span class="speech-status" data-role="status">${SpeechRec ? "말한 내용이 아래에 글자로 적혀요. 크롬 브라우저를 권장해요." : "Chrome·Edge에서 마이크를 쓸 수 있어요. 지금은 아래에 직접 적어도 채점돼요."}</span>
        </div>
        <textarea class="form-input speech-text" data-role="text" rows="6" maxlength="4000" placeholder="마이크로 말하거나, 여기에 직접 설명을 적어도 돼요."></textarea>
        <div class="speech-submit-row">
          <button class="btn btn-secondary" type="button" data-act="clear">지우기</button>
          <span class="spacer"></span>
          <button class="btn btn-submit" type="button" data-act="grade">깡교수님에게 채점받기</button>
        </div>
        <div data-role="result"></div>
        <section class="speech-history" data-role="history" aria-label="지난 답변 기록"></section>
      </section>
    </div>`;
  if (window.CcleCcleUI) CcleCcleUI.drawAllPixels(view);
  renderSpeechHistory(view.querySelector('[data-role="history"]'), T);

  view.querySelectorAll("[data-filter]").forEach(b => b.addEventListener("click", () => { COACH.topicFilter = b.dataset.filter; COACH.topicId = null; stopListening(); renderSpeech(); }));
  view.querySelectorAll("[data-topic]").forEach(b => b.addEventListener("click", () => { COACH.topicId = b.dataset.topic; stopListening(); renderSpeech(); }));
  const textEl = view.querySelector('[data-role="text"]');
  view.querySelector('[data-act="clear"]').addEventListener("click", () => {
    stopListening();
    textEl.value = "";
    COACH.speech.finalText = "";
    COACH.speech.elapsed = 0;
    view.querySelector('[data-role="timer"]').textContent = "0:00";
    view.querySelector('[data-role="result"]').innerHTML = "";
  });
  view.querySelector('[data-act="mic"]').addEventListener("click", () => (COACH.speech.listening ? stopListening() : startListening(view)));
  view.querySelector('[data-act="grade"]').addEventListener("click", (e) => gradeSpeech(view, T, e.currentTarget));
  COACH.speech.finalText = "";
  COACH.speech.elapsed = 0;
}

function startListening(view) {
  if (!SpeechRec) return;
  const S = COACH.speech;
  const textEl = view.querySelector('[data-role="text"]');
  const status = view.querySelector('[data-role="status"]');
  const micBtn = view.querySelector('[data-act="mic"]');
  const rec = new SpeechRec();
  rec.lang = "ko-KR";
  rec.continuous = true;
  rec.interimResults = true;
  S.finalText = textEl.value ? textEl.value.trim() + " " : "";
  rec.onresult = (e) => {
    let interim = "";
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const r = e.results[i];
      if (r.isFinal) S.finalText += r[0].transcript.trim() + " ";
      else interim += r[0].transcript;
    }
    textEl.value = (S.finalText + interim).trim();
  };
  rec.onerror = (e) => {
    status.textContent = e.error === "not-allowed" ? "마이크 권한이 막혀 있어요. 주소창 옆 🔒에서 마이크를 허용해주세요."
      : e.error === "no-speech" ? "소리가 들리지 않았어요. 마이크에 조금 더 가까이 말해보세요." : `음성 인식 오류: ${e.error}`;
  };
  rec.onend = () => {
    // 말을 잠깐 멈춰도 계속 듣도록, 사용자가 끄지 않았으면 다시 켠다
    if (S.listening && S.recognizer === rec) { try { rec.start(); } catch (err) { stopListening(); } }
  };
  try {
    rec.start();
  } catch (err) {
    status.textContent = "음성 인식을 시작하지 못했어요. 잠시 후 다시 눌러주세요.";
    return;
  }
  S.recognizer = rec;
  S.listening = true;
  S.startedAt = Date.now() - S.elapsed * 1000;
  micBtn.classList.add("on");
  micBtn.setAttribute("aria-pressed", "true");
  view.querySelector('[data-role="mic-label"]').textContent = "듣는 중… 다시 누르면 멈춰요";
  status.textContent = "깡교수님이 듣고 있어요. 친구에게 설명하듯 편하게 말해보세요.";
  clearInterval(S.timer);
  S.timer = setInterval(() => {
    S.elapsed = (Date.now() - S.startedAt) / 1000;
    const t = view.querySelector('[data-role="timer"]');
    if (!t || !t.isConnected) return stopListening();
    t.textContent = `${Math.floor(S.elapsed / 60)}:${String(Math.floor(S.elapsed % 60)).padStart(2, "0")}`;
    if (S.elapsed > 300) stopListening();
  }, 250);
}

function stopListening() {
  const S = COACH.speech;
  S.listening = false;
  clearInterval(S.timer);
  if (S.recognizer) { try { S.recognizer.stop(); } catch (e) { /* 이미 멈춤 */ } }
  S.recognizer = null;
  const btn = document.querySelector('#coach-view [data-act="mic"]');
  if (btn) {
    btn.classList.remove("on");
    btn.setAttribute("aria-pressed", "false");
    const label = btn.querySelector('[data-role="mic-label"]');
    if (label) label.textContent = "이어서 말하기";
    const status = document.querySelector('#coach-view [data-role="status"]');
    if (status) status.textContent = "멈췄어요. 글자를 고쳐도 되고, 바로 채점받아도 돼요.";
  }
}

// 이 주제의 지난 답변 기록 (보고서 2.2 개념 퀴즈 '기록 저장'): 날짜 · 점수 · 내 답변 · 보완할 점
async function renderSpeechHistory(box, T) {
  if (!box) return;
  let list = [];
  try { list = await api(`/api/speech/history?topic_id=${encodeURIComponent(T.id)}`); } catch (e) { box.innerHTML = ""; return; }
  if (!list.length) {
    box.innerHTML = '<div class="room-card-title">지난 답변 기록</div><p class="room-note">아직 이 주제로 채점받은 기록이 없어요. 채점받으면 여기에 쌓여요.</p>';
    return;
  }
  const best = Math.max(...list.map(x => x.score));
  box.innerHTML = `
    <div class="room-card-title">지난 답변 기록 <small class="text-dim">${list.length}번 도전 · 최고 ${best}점</small></div>
    <ol class="speech-history-list">${list.map(h => `
      <li><details>
        <summary><span class="sh-date">${escapeHtml(String(h.created_at || "").replace("T", " ").slice(5, 16))}</span>
          <strong class="sh-score grade-${escapeHtml(h.grade || "")}">${h.score}점</strong>
          <span class="sh-preview">${escapeHtml(String(h.transcript).slice(0, 48))}${String(h.transcript).length > 48 ? "…" : ""}</span></summary>
        <div class="sh-body">
          <p class="sh-answer">${escapeHtml(h.transcript)}</p>
          ${h.breakdown ? `<ul class="bk-criteria">${Object.values(h.breakdown).map(b => `<li>${escapeHtml(b.label)} <strong>${b.score} / ${b.max}</strong></li>`).join("")}</ul>` : ""}
          ${(h.improvements || []).length ? `<div class="sh-fix"><strong>보완할 점</strong><ul>${h.improvements.map(t => `<li>${escapeHtml(t)}</li>`).join("")}</ul></div>` : ""}
        </div>
      </details></li>`).join("")}</ol>`;
}

async function gradeSpeech(view, T, btn) {
  stopListening();
  const text = view.querySelector('[data-role="text"]').value.trim();
  const box = view.querySelector('[data-role="result"]');
  if (text.length < 2) { showToast("먼저 마이크로 말하거나 설명을 적어주세요.", "info", 2500); return; }
  btn.disabled = true;
  box.innerHTML = '<div class="room-note">깡교수님이 듣고 채점하는 중...</div>';
  try {
    const R = await api("/api/speech/evaluate", { method: "POST", body: { topic_id: T.id, transcript: text, duration_sec: Math.round(COACH.speech.elapsed) } });
    const t = COACH.topics.find(x => x.id === T.id);
    if (t) { t.best = Math.max(t.best || 0, R.score); t.tries = (t.tries || 0) + 1; }
    applyRewardResponse(R, R.rewards && R.rewards.exp ? "설명 75점 돌파!" : null);
    box.innerHTML = `
      <div class="speech-result">
        <div class="speech-score grade-${R.grade}">
          <strong>${R.score}</strong><small>/ 100 · ${R.grade}</small>
          ${R.best_before !== null && R.best_before !== undefined ? `<span>${R.score > R.best_before ? `▲ 지난 최고 ${R.best_before}점보다 올랐어요!` : `지난 최고 ${R.best_before}점`}</span>` : "<span>첫 도전!</span>"}
        </div>
        <div class="speech-breakdown">${Object.values(R.breakdown).map(b => `
          <div class="axis-row"><span class="axis-name">${escapeHtml(b.label)}</span>
            <div class="axis-bar"><i style="width:${Math.round(b.score / b.max * 100)}%"></i></div>
            <span class="axis-val">${b.score} / ${b.max}</span></div>`).join("")}
          <small class="text-dim">${R.words}어절${R.wpm ? ` · 1분에 약 ${R.wpm}어절` : ""}</small>
        </div>
      </div>
      <div class="speech-feedback">
        <div class="feedback-col good"><div class="room-card-title">잘한 점</div><ul>${R.strengths.map(s => `<li>${escapeHtml(s)}</li>`).join("")}</ul></div>
        <div class="feedback-col fix"><div class="room-card-title">보완할 점</div><ul>${(R.improvements.length ? R.improvements : ["거의 완벽해요! 다른 주제에도 도전해보세요."]).map(s => `<li>${escapeHtml(s)}</li>`).join("")}</ul></div>
      </div>
      <details class="speech-model"><summary>깡교수님의 모범 설명 보기</summary><p>${escapeHtml(R.model_answer)}</p></details>`;
    if (R.score >= 75) CcleCcleUI.fx.good(box, `${R.score}점`, "GREAT!");
    else CcleCcleUI.fx.nice(box, `${R.score}점`);
    if (CcleCcleUI.pushTip && R.missing.length) CcleCcleUI.pushTip(`'${T.title}' 설명엔 '${R.missing[0]}' 이야기를 꼭 넣어봐요.`, { show: false });
    box.scrollIntoView({ behavior: "smooth", block: "nearest" });
    renderSpeechHistory(view.querySelector('[data-role="history"]'), T);
  } catch (err) {
    box.innerHTML = `<div class="room-note">${escapeHtml(err.message)}</div>`;
  } finally {
    btn.disabled = false;
  }
}
