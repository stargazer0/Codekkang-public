// src/js/backend-features.js - 명세서에는 없고 백엔드에만 있는 기능의 화면
//
// 가상 프로젝트 창(learn.js)의 두 곳에 붙는다.
//   1) 프로젝트 목록 (mountHome)
//      🧭 깡교수님 추천        GET /api/recommendations/next · POST /api/recommendations/start
//      🧪 실력 확인 문제       GET/POST /api/recommendations/level-check
//      🤖 AI 맞춤 프로젝트     GET /api/studio · POST /api/studio/generate · /{id}/save · /{id}/start · /{id}/steps/{n}/submit
//      ✍️ 개념 연습 과제       GET /api/coursework/current · /concepts · POST /generate · /{id}/submit
//   2) 배정 프로젝트의 단계 화면 (mountCourse)
//      🤖 AI 힌트             POST /api/projects/bk:…/hint      → POST /api/hints
//      ✍️ 내 말로 설명하기      GET/POST /api/projects/bk:…/explain → /api/explanation-attempts
// 실제 백엔드에 연결됐을 때(백엔드 프로젝트 목록이 있을 때)만 보인다. 요청 변환은 backend-api.js 가 맡는다.

(function () {
  const COURSE = (slug, version) => `bk:${slug}:${version}`;
  const POLL_MS = 2500;
  const POLL_MAX = 12;           // 약 30초까지만 기다린다

  const newKey = () => (window.crypto && crypto.randomUUID ? crypto.randomUUID()
    : `${Date.now().toString(16)}-${Math.random().toString(16).slice(2)}`);
  const sleep = (ms) => new Promise(r => setTimeout(r, ms));
  const errorHtml = (err) => `<div class="room-note bk-error">⚠️ ${escapeHtml(err.message)}</div>`;

  function codeEditor(code, label) {
    return `<div class="editor-container code-mission-editor"><textarea class="code-textarea" data-role="code" spellcheck="false" aria-label="${escapeHtml(label)}">${escapeHtml(code || "")}</textarea></div>`;
  }
  function wireEditor(root, min = 6, max = 24) {
    const area = root.querySelector('[data-role="code"]');
    if (area) { attachPythonEditor(area); fitEditorHeight(area, min, max); }
    return area;
  }

  /* ---------------- 프로젝트 목록 ---------------- */

  function mountHome(root) {
    root.innerHTML = `
      <div class="card room-card bk-feature" data-role="rec"><div class="room-note">깡교수님 추천을 불러오는 중...</div></div>
      <div class="card room-card bk-feature" data-role="studio"><div class="room-note">AI 맞춤 프로젝트를 불러오는 중...</div></div>
      <div class="card room-card bk-feature" data-role="coursework"><div class="room-note">개념 연습 과제를 불러오는 중...</div></div>`;
    renderRecommendation(root.querySelector('[data-role="rec"]'));
    renderStudio(root.querySelector('[data-role="studio"]'));
    renderCoursework(root.querySelector('[data-role="coursework"]'));
  }

  // 🧭 깡교수님 추천 + 🧪 실력 확인 문제
  const ACTION_LABEL = { start: "이 프로젝트 시작하기 ▶", continue: "이어서 하기 ▶", review: "복습하러 가기 ▶", assess: "실력 확인 문제 풀기 ▼" };
  const LEVEL_NAME = { beginner: "하", basic: "중", intermediate: "상" };

  async function renderRecommendation(box) {
    let rec;
    try {
      rec = await api("/api/recommendations/next");
    } catch (err) {
      // 레벨 테스트 전(409)인 새 가입자에게는 카드를 띄우지 않는다
      if (err.status === 409) { box.hidden = true; box.innerHTML = ""; return; }
      box.innerHTML = `<div class="room-card-title">🧭 깡교수님 추천</div>${errorHtml(err)}`;
      return;
    }
    const ev = rec.evidence;
    // 막 가입한 사람(푼 문제 · 완료 프로젝트 없음)에게 '배정된 프로젝트 이어서 하기'는 바로 위 카드와 같은 내용이라 숨긴다
    if (rec.action === "continue" && !ev.recentQuestions && !ev.completedProjects) {
      box.hidden = true;
      box.innerHTML = "";
      return;
    }
    box.hidden = false;
    const facts = [
      `지금 수준 ${LEVEL_NAME[rec.currentLevel] || rec.currentLevel}`,
      `최근 문제 ${ev.recentQuestions}개 중 첫 시도 정답 ${ev.firstCorrect}개`,
      `완료한 프로젝트 ${ev.completedProjects}개`
    ];
    if (ev.weakConceptTerm) facts.push(`약한 개념: ${ev.weakConceptTerm}`);
    if (rec.assessment) facts.push(`실력 확인 ${rec.assessment.passed}/${rec.assessment.total} ${rec.assessment.qualified ? "통과 ✅" : "미통과"}`);
    box.innerHTML = `
      <div class="room-card-title">🧭 깡교수님 추천 <small class="text-dim">학습 기록으로 서버가 골라요</small></div>
      <div class="note-title">${escapeHtml(rec.projectTitle)}${rec.stepTitle ? ` · ${escapeHtml(rec.stepTitle)}` : ""}</div>
      <p>${escapeHtml(rec.reason)}</p>
      <div class="room-note">${facts.map(escapeHtml).join(" · ")}</div>
      <div class="modal-action-row"><button class="btn btn-submit" type="button" data-act="go">${ACTION_LABEL[rec.action] || "열기 ▶"}</button></div>
      <details class="bk-level-check" ${rec.action === "assess" ? "open" : ""}>
        <summary>🧪 실력 확인 문제 <small class="text-dim">함수를 직접 만들어 통과하면 다음 수준 프로젝트를 추천받아요</small></summary>
        <div data-role="check"><div class="room-note">불러오는 중...</div></div>
      </details>`;
    const go = box.querySelector('[data-act="go"]');
    const details = box.querySelector("details");
    go.addEventListener("click", async () => {
      if (rec.action === "assess") { details.open = true; details.scrollIntoView({ block: "start", behavior: "smooth" }); return; }
      if (rec.action === "start") {
        go.disabled = true;
        try {
          const started = await api("/api/recommendations/start", { method: "POST", body: { decisionKey: rec.decisionKey } });
          await openCourse(COURSE(started.projectSlug, started.projectVersion));
        } catch (err) {
          go.disabled = false;
          showToast(escapeHtml(err.message), "error");
        }
        return;
      }
      openCourse(COURSE(rec.projectSlug, rec.projectVersion), rec.stepId);
    });
    let loaded = false;
    const load = () => { if (!loaded) { loaded = true; renderLevelCheck(box.querySelector('[data-role="check"]')); } };
    details.addEventListener("toggle", () => { if (details.open) load(); });
    if (details.open) load();
  }

  async function renderLevelCheck(box) {
    let form;
    try {
      form = await api("/api/recommendations/level-check");
    } catch (err) {
      box.innerHTML = errorHtml(err);
      return;
    }
    const resultHtml = (r) => r ? `<div class="tracer-explanation ${r.qualified ? "" : "is-wrong"}">
      <div class="exp-title">${r.qualified ? "✅ 통과! 다음 수준 프로젝트를 추천받을 수 있어요" : "❌ 아직이에요. 다시 도전해보세요"}</div>
      <div class="exp-body">테스트 ${r.total}개 중 ${r.passed}개 통과</div></div>` : "";
    box.innerHTML = `
      <div class="note-title">${escapeHtml(form.title)}</div>
      <p>${escapeHtml(form.prompt)}</p>
      <div class="room-note">채점기 규칙: 함수 하나 안에서 대입 · for · if · return 과 기본 내장 함수만 쓸 수 있어요.</div>
      ${codeEditor(form.starterCode, "실력 확인 함수 코드")}
      <div class="code-mission-actions"><span class="spacer"></span><button class="btn btn-run" type="button" data-act="submit">채점하기 ▶</button></div>
      <div data-role="result">${resultHtml(form.result)}</div>
      ${form.attribution ? courseSourceHtml(form.attribution) : ""}`;
    const area = wireEditor(box);
    const btn = box.querySelector('[data-act="submit"]');
    btn.addEventListener("click", async () => {
      if (!area.value.trim()) return;
      btn.disabled = true;
      try {
        const r = await api("/api/recommendations/level-check", { method: "POST", body: { version: form.version, code: area.value, submissionKey: newKey() } });
        box.querySelector('[data-role="result"]').innerHTML = resultHtml(r);
        if (r.qualified) renderRecommendation(box.closest('[data-role="rec"]'));
      } catch (err) {
        showToast(escapeHtml(err.message), "error");
      } finally {
        btn.disabled = false;
      }
    });
  }

  // 🤖 AI 맞춤 프로젝트 (studio)
  const STUDIO_STATUS = { candidate: "후보", saved: "보관함", active: "진행 중", completed: "완성" };

  // 후보는 3칸으로 보여주고, 오른쪽 아래 🔄 으로 한 번만 새로 뽑을 수 있다 (새로 뽑은 후보 묶음을 이 기기에 기억)
  const STUDIO_SLOTS = 3;
  const REROLL_KEY = "kkang_studio_reroll_v1";
  const idsKey = (list) => list.map(p => p.id).sort().join(",");
  const rerollUsed = (cands) => { try { return !!cands.length && localStorage.getItem(REROLL_KEY) === idsKey(cands); } catch (e) { return false; } };
  const markReroll = (cands) => { try { localStorage.setItem(REROLL_KEY, idsKey(cands)); } catch (e) { /* 무시 */ } };

  function studioCardHtml(p) {
    return `
        <div class="card project-card ${p.status === "completed" ? "completed" : ""}">
          <div class="project-card-top"><span class="project-emoji">🤖</span><span class="concept-pill">${STUDIO_STATUS[p.status] || p.status}</span></div>
          <div class="note-title">${escapeHtml(p.title)}</div>
          <p class="rec-desc">${escapeHtml(p.summary)}</p>
          <div class="room-note">${escapeHtml(p.reason)}</div>
          <div class="project-card-foot"><small>단계 ${p.completedSteps} / ${p.steps.length}</small>
            <span>${p.status === "candidate" ? `<button class="btn btn-secondary btn-sm" type="button" data-save="${escapeHtml(p.id)}">보관</button>` : ""}
            <button class="btn btn-run" type="button" data-start="${escapeHtml(p.id)}" data-status="${p.status}">${p.status === "active" || p.status === "completed" ? "열기" : "시작하기"} ▶</button></span></div>
        </div>`;
  }

  async function renderStudio(box) {
    let lib;
    try {
      lib = await api("/api/studio");
    } catch (err) {
      box.innerHTML = `<div class="room-card-title">🤖 AI 맞춤 프로젝트</div>${errorHtml(err)}`;
      return;
    }
    const cands = lib.projects.filter(p => p.status === "candidate").slice(0, STUDIO_SLOTS);
    const kept = lib.projects.filter(p => p.status !== "candidate");
    const used = rerollUsed(cands);
    box.innerHTML = `
      <div class="room-card-title">🤖 AI 맞춤 프로젝트 <small class="text-dim">관심사(${escapeHtml(lib.interest || "없음")})로 AI가 단계별 코딩 프로젝트를 만들어요 · 마음에 드는 후보는 [보관]하면 프로젝트 보관함에 들어가요</small></div>
      <button class="btn btn-submit" type="button" data-act="gen">🎲 관심사로 새 프로젝트 만들기</button>
      ${cands.length ? `<div class="bk-cand-wrap">
        <div class="project-grid bk-cand-grid">${cands.map(studioCardHtml).join("")}${
          Array.from({ length: STUDIO_SLOTS - cands.length }, () => '<div class="card project-card bk-cand-empty"><span>🤖</span><small>AI가 다른 후보를 고민 중이에요</small></div>').join("")}</div>
        <button class="bk-reroll" type="button" data-act="reroll" ${used ? "disabled" : ""}
          title="${used ? "후보는 한 번만 새로 뽑을 수 있어요" : "후보 새로 뽑기 (한 번)"}" aria-label="후보 새로 뽑기">🔄<small>${used ? "새로고침 완료" : "새로 뽑기 1회"}</small></button>
      </div>` : `<div class="room-note">${kept.length ? "새 후보가 없어요. 위 버튼으로 만들어 보세요." : "아직 만든 프로젝트가 없어요."}</div>`}`;

    // 보관 · 진행 중 · 완성한 AI 프로젝트는 아래 '📁 프로젝트 보관함'에 함께 보여준다
    const shelf = document.querySelector('#project-view [data-role="studio-shelf"]');
    if (shelf) shelf.innerHTML = kept.map(studioCardHtml).join("");
    const wire = (root) => {
      root.querySelectorAll("[data-save]").forEach(b => b.addEventListener("click", async () => {
        b.disabled = true;
        try {
          await api(`/api/studio/${encodeURIComponent(b.dataset.save)}/save`, { method: "POST" });
          showToast("📁 프로젝트 보관함에 넣었어요!", "success", 2200);
          renderStudio(box);
        } catch (err) {
          b.disabled = false;
          showToast(escapeHtml(err.message), "error");
        }
      }));
      root.querySelectorAll("[data-start]").forEach(b => b.addEventListener("click", async () => {
        const id = b.dataset.start;
        if (b.dataset.status === "active" || b.dataset.status === "completed") {
          openStudio(lib.projects.find(p => p.id === id));
          return;
        }
        b.disabled = true;
        try {
          openStudio(await api(`/api/studio/${encodeURIComponent(id)}/start`, { method: "POST" }));
        } catch (err) {
          b.disabled = false;
          showToast(escapeHtml(err.message), "error");
        }
      }));
    };
    wire(box);
    if (shelf) wire(shelf);

    const generate = async (btn, isReroll) => {
      btn.disabled = true;
      try {
        const next = await api("/api/studio/generate", { method: "POST", body: { requestId: newKey() } });
        if (isReroll) markReroll(next.projects.filter(p => p.status === "candidate").slice(0, STUDIO_SLOTS));
        renderStudio(box);
      } catch (err) {
        btn.disabled = false;
        showToast(escapeHtml(err.message), "error");
      }
    };
    box.querySelector('[data-act="gen"]').addEventListener("click", (e) => generate(e.currentTarget, false));
    const reroll = box.querySelector('[data-act="reroll"]');
    if (reroll) reroll.addEventListener("click", () => { if (!rerollUsed(cands)) generate(reroll, true); });
  }

  function openStudio(project) {
    LEARN.project = { kind: "studio", id: project.id };
    const view = document.getElementById("project-view");
    const steps = project.steps;
    const current = steps.find(s => !s.passed) || null;
    const total = steps.length;
    view.innerHTML = `
      <button class="btn-clear project-back" type="button" data-act="back">◀ 프로젝트 목록</button>
      <div class="game-hud lesson-hud"><div>
        <span class="hud-stage-title">🤖 ${escapeHtml(project.title)}</span>
        <span class="concept-pill">AI 맞춤 프로젝트</span>
        ${project.status === "completed" ? '<span class="cleared-tag">🏁 완성</span>' : ""}
        <div class="hud-stage-desc">${escapeHtml(project.summary)}</div>
      </div></div>
      <div class="td-progress"><i style="width:${Math.round(project.completedSteps / total * 100)}%"></i><span>단계 ${project.completedSteps} / ${total} 완료</span></div>
      <div class="room-note">입력 예: <code>${escapeHtml(project.previewInput)}</code> → 출력 예: <code>${escapeHtml(project.previewOutput)}</code></div>
      ${current ? `
      <div class="lesson-step-body">
        <div class="room-card-title">${current.number}단계 · ${escapeHtml(current.title)}</div>
        <p>${fmt(current.instruction)}</p>
        ${current.examples.length ? `<div class="card room-card"><div class="room-card-title">📋 예시</div>${current.examples.map(e =>
          `<div class="room-note">입력 <code>${escapeHtml(e.input)}</code> → 출력 <code>${escapeHtml(e.output)}</code></div>`).join("")}</div>` : ""}
        ${codeEditor(current.code || current.starterCode, `${current.number}단계 코드`)}
        <div class="code-mission-actions"><span class="spacer"></span><button class="btn btn-run" type="button" data-act="submit">채점하기 ▶</button></div>
        ${current.feedback ? `<div class="tracer-explanation is-wrong"><div class="exp-title">❌ 아직 통과하지 못했어요</div><div class="exp-body">${fmt(current.feedback)}</div></div>` : ""}
      </div>` : `
      <div class="tracer-explanation"><div class="exp-title">🏁 모든 단계를 통과했어요!</div>
        ${project.finalOutput ? `<div class="exp-body">최종 실행 결과</div>${codeBlock(project.finalOutput)}` : ""}</div>`}`;
    view.querySelector('[data-act="back"]').addEventListener("click", async () => { LEARN.project = null; await loadProjects(); });
    if (!current) return;
    const area = wireEditor(view, 8, 28);
    const btn = view.querySelector('[data-act="submit"]');
    btn.addEventListener("click", async () => {
      if (!area.value.trim()) return;
      btn.disabled = true;
      try {
        const next = await api(`/api/studio/${encodeURIComponent(project.id)}/steps/${current.number}/submit`, { method: "POST", body: { code: area.value } });
        const passed = next.steps.find(s => s.number === current.number).passed;
        if (passed && window.CcleCcleUI && CcleCcleUI.fx) CcleCcleUI.fx.nice(view, "통과!");
        openStudio(next);
      } catch (err) {
        btn.disabled = false;
        showToast(escapeHtml(err.message), "error");
      }
    });
  }

  // ✍️ 개념 연습 과제 (coursework)
  const VERDICT_OK = "정답";

  async function renderCoursework(box, polls = 0) {
    let current, concepts;
    try {
      [current, concepts] = await Promise.all([api("/api/coursework/current"), api("/api/coursework/concepts")]);
    } catch (err) {
      box.innerHTML = `<div class="room-card-title">✍️ 개념 연습 과제</div>${errorHtml(err)}`;
      return;
    }
    const a = current.assignment;
    const title = `<div class="room-card-title">✍️ 개념 연습 과제 <small class="text-dim">공부한 개념으로 AI가 짧은 코딩 과제를 내고 채점해요</small></div>`;
    if (!a) {
      box.innerHTML = `${title}
        ${concepts.concepts.length ? `<div class="gen-row"><span class="selector-label">개념</span>
          <select class="form-input" data-role="concept">${concepts.concepts.map(c => `<option>${escapeHtml(c)}</option>`).join("")}</select>
          <button class="btn btn-submit" type="button" data-act="gen">과제 만들기</button></div>`
        : '<div class="room-note">배정 프로젝트를 풀면서 만난 개념이 생기면 과제를 받을 수 있어요.</div>'}`;
      const gen = box.querySelector('[data-act="gen"]');
      if (gen) gen.addEventListener("click", async () => {
        gen.disabled = true;
        try {
          await api("/api/coursework/generate", { method: "POST", body: { concept: box.querySelector('[data-role="concept"]').value } });
          renderCoursework(box);
        } catch (err) {
          gen.disabled = false;
          showToast(escapeHtml(err.message), "error");
        }
      });
      return;
    }
    const g = a.grade;
    const grading = a.status === "grading";
    box.innerHTML = `${title}
      <div class="note-title">${escapeHtml(a.title)} <span class="concept-pill">${escapeHtml(a.concept)}</span></div>
      <p>${fmt(a.story)}</p>
      <div class="room-note">만들 함수: <code>${escapeHtml(a.signature)}</code> · ${escapeHtml(a.intent)}</div>
      ${codeEditor(a.submission_code || a.starter_code, "과제 코드")}
      <div class="code-mission-actions"><span class="spacer"></span>
        <button class="btn btn-run" type="button" data-act="submit" ${grading ? "disabled" : ""}>${grading ? "채점 중..." : "제출하기 ▶"}</button></div>
      ${a.status === "retryable" ? '<div class="room-note bk-error">⚠️ 채점하지 못했어요. 다시 제출해주세요.</div>' : ""}
      ${g ? `<div class="tracer-explanation ${g.verdict === VERDICT_OK ? "" : "is-wrong"}">
        <div class="exp-title">${g.verdict === VERDICT_OK ? "✅" : "❌"} ${escapeHtml(g.verdict)} · ${g.score}점</div>
        <div class="exp-body">${fmt(g.feedback)}</div></div>` : ""}`;
    const area = wireEditor(box);
    const btn = box.querySelector('[data-act="submit"]');
    btn.addEventListener("click", async () => {
      if (!area.value.trim()) return;
      btn.disabled = true;
      try {
        await api(`/api/coursework/${encodeURIComponent(a.id)}/submit`, { method: "POST", body: { code: area.value } });
        renderCoursework(box);
      } catch (err) {
        btn.disabled = false;
        showToast(escapeHtml(err.message), "error");
      }
    });
    if (grading && polls < POLL_MAX && box.isConnected) {
      await sleep(POLL_MS);
      if (box.isConnected) renderCoursework(box, polls + 1);
    }
  }

  /* ---------------- 배정 프로젝트 단계 화면 ---------------- */

  function mountCourse(view, C) {
    const hintBtn = view.querySelector('[data-act="ai-hint"]');
    if (hintBtn) hintBtn.addEventListener("click", async () => {
      hintBtn.disabled = true;
      try {
        const res = await api(`/api/projects/${encodeURIComponent(C.id)}/hint`, { method: "POST", body: { questionId: C.quiz.id } });
        view.querySelector('[data-role="ai-hint"]').innerHTML =
          `<p>${fmt(res.hint)}</p><small class="text-dim">${res.source === "ai" ? "🤖 AI가 만든 힌트" : "📘 기본 힌트 (AI 서버가 꺼져 있어요)"}</small>`;
      } catch (err) {
        showToast(escapeHtml(err.message), "error");
      } finally {
        hintBtn.disabled = false;
      }
    });
    const box = view.querySelector('[data-role="explain"]');
    if (box && C.explanation) renderExplain(box, C);
  }

  const EXPLAIN_STATUS = {
    received: "채점 대기 중이에요...",
    grading: "AI가 채점하고 있어요...",
    retryable: "채점하지 못했어요."
  };

  async function renderExplain(box, C, attempt, polls = 0) {
    const E = C.explanation;
    if (attempt === undefined) {
      try {
        attempt = (await api(`/api/projects/${encodeURIComponent(C.id)}/explain?questionId=${encodeURIComponent(E.id)}`)).attempt;
      } catch (err) {
        box.innerHTML = errorHtml(err);
        return;
      }
    }
    const waiting = attempt && (attempt.status === "received" || attempt.status === "grading");
    const r = attempt && attempt.result;
    box.innerHTML = `
      <div class="room-card-title">✍️ 내 말로 설명하기 <small class="text-dim">AI가 ${E.maxScore}점 만점으로 채점해요</small></div>
      <div class="tracer-question-banner">${escapeHtml(E.prompt)}</div>
      <textarea class="form-input bk-explain-input" data-role="answer" maxlength="4000" rows="4" placeholder="내 말로 설명을 써보세요.">${escapeHtml(attempt ? attempt.answer : "")}</textarea>
      <div class="modal-action-row">
        ${attempt && attempt.status === "retryable" ? '<button class="btn btn-secondary" type="button" data-act="retry">같은 답으로 다시 채점</button>' : ""}
        <button class="btn btn-run" type="button" data-act="submit" ${waiting ? "disabled" : ""}>${attempt ? "새로 제출하기" : "제출하기"} ▶</button>
      </div>
      ${attempt && attempt.status !== "completed" ? `<div class="room-note ${attempt.status === "retryable" ? "bk-error" : ""}">${EXPLAIN_STATUS[attempt.status]}
        ${attempt.errorCode === "unconfigured" ? " AI 채점 서버가 아직 연결되지 않았어요. 답안은 저장돼 있어서 서버가 연결되면 다시 채점할 수 있어요." : ""}</div>` : ""}
      ${r ? `<div class="tracer-explanation ${attempt.score >= attempt.maxScore ? "" : "is-wrong"}">
        <div class="exp-title">📝 ${attempt.score} / ${attempt.maxScore}점</div>
        <ul class="bk-criteria">${r.criteria.map(c => `<li>${escapeHtml(c.title)} <strong>${c.points} / ${c.maxPoints}</strong></li>`).join("")}</ul>
        <div class="exp-body">${fmt(r.feedback)}</div></div>` : ""}`;
    const area = box.querySelector('[data-role="answer"]');
    const submit = box.querySelector('[data-act="submit"]');
    submit.addEventListener("click", async () => {
      if (!area.value.trim()) return;
      submit.disabled = true;
      try {
        const res = await api(`/api/projects/${encodeURIComponent(C.id)}/explain`, { method: "POST", body: { questionId: E.id, answer: area.value } });
        renderExplain(box, C, res.attempt);
      } catch (err) {
        submit.disabled = false;
        showToast(escapeHtml(err.message), "error");
      }
    });
    const retry = box.querySelector('[data-act="retry"]');
    if (retry) retry.addEventListener("click", async () => {
      retry.disabled = true;
      try {
        const res = await api(`/api/explanation-attempts/${encodeURIComponent(attempt.id)}/retry`, { method: "POST" });
        renderExplain(box, C, res.attempt);
      } catch (err) {
        retry.disabled = false;
        showToast(escapeHtml(err.message), "error");
      }
    });
    if (waiting && polls < POLL_MAX && box.isConnected) {
      await sleep(POLL_MS);
      if (!box.isConnected) return;
      try {
        const res = await api(`/api/explanation-attempts/${encodeURIComponent(attempt.id)}`);
        renderExplain(box, C, res.attempt, polls + 1);
      } catch (err) { /* 다음에 화면을 열면 다시 불러온다 */ }
    }
  }

  window.BackendFeatures = { mountHome, mountCourse };
})();
