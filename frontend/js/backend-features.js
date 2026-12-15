// src/js/backend-features.js - 명세서에는 없고 백엔드에만 있는 기능의 화면
//
// 가상 프로젝트 창(learn.js)의 두 곳에 붙는다.
//   1) 프로젝트 목록 (mountHome)
//      깡교수님 추천        GET /api/recommendations/next · POST /api/recommendations/start
//      실력 확인 문제       GET/POST /api/recommendations/level-check
//      AI 맞춤 프로젝트     GET/POST /api/studio/round · /{id}/reroll · /{id}/save · /{id}/start · /{id}/steps/{n}/submit
//      개념 연습 과제       GET /api/coursework/current · /concepts · POST /generate · /{id}/submit
//   2) 배정 프로젝트의 단계 화면 (mountCourse)
//      내 말로 설명하기      GET/POST /api/projects/bk:…/explain → /api/explanation-attempts
// 실제 백엔드에 연결됐을 때(백엔드 프로젝트 목록이 있을 때)만 보인다. 요청 변환은 backend-api.js 가 맡는다.

(function () {
  const COURSE = (slug, version) => `bk:${slug}:${version}`;
  const POLL_MS = 2500;
  const POLL_MAX = 12;           // 약 30초까지만 기다린다

  const newKey = () => {
    if (crypto.randomUUID) return crypto.randomUUID();
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
    return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
  };
  const sleep = (ms) => new Promise(r => setTimeout(r, ms));
  const errorHtml = (err) => `<div class="room-note bk-error">${escapeHtml(err.message)}</div>`;

  // 출제할 때 저장한 힌트를 1 · 2 · 3단계 버튼으로 연다 (learn.js hintLadderHtml). 폼이나 편집기를 다시 그리지 않는다.
  function renderHints(hints) {
    if (!Array.isArray(hints)) return "";
    return hintLadderHtml(hints);
  }

  function codeEditor(code, label) {
    return `<div class="editor-container code-mission-editor"><textarea class="code-textarea" data-role="code" spellcheck="false" aria-label="${escapeHtml(label)}">${escapeHtml(code || "")}</textarea></div>`;
  }
  function wireEditor(root, min = 6, max = 24) {
    const area = root.querySelector('[data-role="code"]');
    if (area) { attachPythonEditor(area); fitEditorHeight(area, min, max); }
    return area;
  }

  /* ---------------- 프로젝트 목록 ---------------- */

  // 가상 프로젝트 창의 탭마다 따로 붙인다: { rec, studio, coursework, shelf } (없는 칸은 건너뜀)
  function mountHome(slots) {
    const put = (el, role, text) => {
      if (!el) return null;
      el.innerHTML = `<div class="card room-card bk-feature" data-role="${role}"><div class="room-note">${text}</div></div>`;
      return el.firstElementChild;
    };
    const rec = put(slots.rec, "rec", "깡교수님 추천을 불러오는 중...");
    const studio = put(slots.studio, "studio", "AI 맞춤 프로젝트를 불러오는 중...");
    const cw = put(slots.coursework, "coursework", "개념 연습 과제를 불러오는 중...");
    if (rec) renderRecommendation(rec);
    if (studio) renderStudio(studio);
    if (cw) renderCoursework(cw);
    if (slots.shelf) renderStudioShelf(slots.shelf);
  }

  // 깡교수님 추천 + 실력 확인 문제
  const ACTION_LABEL = { start: "이 프로젝트 시작하기 ▶", continue: "이어서 하기 ▶", review: "복습하러 가기 ▶", assess: "실력 확인 문제 풀기 ▼" };
  const LEVEL_NAME = { beginner: "하", basic: "중", intermediate: "상" };

  async function renderRecommendation(box) {
    let rec;
    try {
      rec = await api("/api/recommendations/next");
    } catch (err) {
      // 레벨 테스트 전(409)인 새 가입자에게는 카드를 띄우지 않는다
      if (err.status === 409) { box.hidden = true; box.innerHTML = ""; return; }
      box.innerHTML = `<div class="room-card-title">깡교수님 추천</div>${errorHtml(err)}`;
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
    if (rec.assessment) facts.push(`실력 확인 ${rec.assessment.passed}/${rec.assessment.total} ${rec.assessment.qualified ? "통과" : "미통과"}`);
    box.innerHTML = `
      <div class="room-card-title">깡교수님 추천</div>
      <div class="note-title">${escapeHtml(rec.projectTitle)}${rec.stepTitle ? ` · ${escapeHtml(rec.stepTitle)}` : ""}</div>
      <p>${escapeHtml(rec.reason)}</p>
      <div class="room-note">${facts.map(escapeHtml).join(" · ")}</div>
      <div class="modal-action-row"><button class="btn btn-submit" type="button" data-act="go">${ACTION_LABEL[rec.action] || "열기 ▶"}</button></div>
      <details class="bk-level-check" ${rec.action === "assess" ? "open" : ""}>
        <summary>실력 확인 문제</summary>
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
      <div class="exp-title">${r.qualified ? "통과! 다음 수준 프로젝트를 추천받을 수 있어요" : "아직이에요. 다시 도전해보세요"}</div>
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
  const STUDIO_STATUS = { candidate: "후보", saved: "보관됨", active: "진행 중", completed: "완성" };
  const STUDIO_ROUND = "/api/studio/round";
  const STUDIO_LOADING_MS = 5000;

  function studioCard(project, slot = null, remaining = 0) {
    const id = escapeHtml(project.id);
    const title = escapeHtml(project.title);
    const candidate = project.status === "candidate";
    const open = project.status === "active" || project.status === "completed";
    return `
      <div class="card project-card ${project.status === "completed" ? "completed" : ""}">
        <div class="project-card-top">
          <span class="project-emoji"><svg data-px="blueprint" width="30" height="30" aria-hidden="true"></svg></span>
          <span class="concept-pill">${escapeHtml(STUDIO_STATUS[project.status] || project.status)}</span>
          ${candidate && slot !== null ? `<button class="btn btn-secondary btn-sm" type="button"
            data-studio-action="reroll" data-project-id="${id}" data-slot="${slot}"
            aria-label="${title} 리롤" title="${remaining ? `다른 후보로 바꾸기 (남은 리롤 ${remaining}회)` : "이번 후보의 리롤을 모두 썼어요"}" ${remaining ? "" : "disabled"}>리롤</button>` : ""}
        </div>
        <div class="note-title">${title}</div>
        <p class="rec-desc">${escapeHtml(project.summary)}</p>
        <div class="room-note">${escapeHtml(project.reason)}</div>
        ${typeof stepDots === "function" ? stepDots(project.completedSteps, project.steps.length) : ""}
        <div class="project-card-foot">
          <small>${project.status === "completed" ? "모든 단계 완료!" : `다음: ${project.completedSteps + 1}단계`}</small>
          <span>
            ${candidate ? `<button class="btn btn-secondary btn-sm" type="button" data-studio-action="save" data-project-id="${id}">보관</button>` : ""}
            <button class="btn btn-run" type="button" data-studio-action="start" data-project-id="${id}">${open ? "열기" : "시작하기"} ▶</button>
          </span>
        </div>
      </div>`;
  }

  // '이어서 하기' 띠 (종합 실습과 같은 모양)
  function continueHtml(p) {
    const total = p.steps.length;
    const next = p.steps.find(s => !s.passed);
    return `
      <div class="td-continue">
        <div class="td-continue-body">
          <small>이어서 하기</small>
          <strong>${escapeHtml(p.title)}</strong>
          ${typeof stepDots === "function" ? stepDots(p.completedSteps, total) : ""}
          ${next ? `<span class="text-dim">다음 단계: <strong>${next.number}단계 ${escapeHtml(next.title || "")}</strong></span>` : ""}
        </div>
        <button class="btn btn-submit" type="button" data-studio-action="start" data-project-id="${escapeHtml(p.id)}">${next ? `${next.number}단계 하러 가기` : "열기"} ▶</button>
      </div>`;
  }

  async function renderStudio(box) {
    let library;
    try {
      library = await api(STUDIO_ROUND);
    } catch (err) {
      if (box.isConnected) box.innerHTML = `<div class="room-card-title">AI 맞춤 프로젝트</div>${errorHtml(err)}`;
      return;
    }
    if (!box.isConnected) return;

    box.innerHTML = `
      <!-- 제목 옆에 내 관심사 칩 + [관심사 변경] (새 의뢰 탭의 '주제' 줄과 같은 모양) -->
      <div class="room-card-title studio-title">AI 맞춤 프로젝트
        <span class="studio-interest-row"><span class="selector-label">관심사</span>
          <span class="interest-summary" data-role="studio-interest"></span>
          <button class="btn btn-secondary btn-sm" type="button" data-role="studio-interest-btn">관심사 변경</button></span></div>
      <!-- 종합 실습처럼: 가장 최근 진행 중 프로젝트 하나만 '이어서 하기'. 나머지 진행 중 · 보관한 것은 보관함에서 -->
      <div data-role="studio-continue"></div>
      <button class="btn btn-submit" type="button" data-studio-action="generate">관심사로 새 프로젝트 만들기</button>
      <div class="game-feedback-banner gen-loading" data-role="studio-loading" role="status" hidden></div>
      <section data-role="studio-round" aria-label="추천 프로젝트" hidden>
        <p class="room-note" data-role="studio-rerolls" role="status" tabindex="-1"></p>
        <div class="project-grid" data-role="studio-candidates"></div>
      </section>
      <div data-role="studio-empty"></div>`;
    const interest = box.querySelector('[data-role="studio-interest"]');
    const loading = box.querySelector('[data-role="studio-loading"]');
    const suggestions = box.querySelector('[data-role="studio-round"]');
    const count = box.querySelector('[data-role="studio-rerolls"]');
    const candidates = box.querySelector('[data-role="studio-candidates"]');
    const cont = box.querySelector('[data-role="studio-continue"]');
    const empty = box.querySelector('[data-role="studio-empty"]');
    let busy = false;
    let requestId = null;

    function paint() {
      const round = library.round;
      // 가장 최근(목록 맨 앞) 진행 중 프로젝트 하나
      const latest = library.projects.find(p => p.status === "active");
      // 후보 칸에는 아직 고르지 않은 '후보'만 (보관 · 시작한 것은 빼되, 리롤 칸 번호는 그대로)
      const fresh = round ? round.candidates.map((p, slot) => [p, slot]).filter(([p]) => p.status === "candidate") : [];
      interest.innerHTML = library.interest
        ? String(library.interest).split(/\s*,\s*/).filter(Boolean).map(t =>
            `<span class="interest-chip is-static">${typeof interestEmoji === "function" ? `<span aria-hidden="true">${interestEmoji(t)}</span>` : ""}${escapeHtml(t)}</span>`).join("")
        : '<span class="interest-none">아직 없어요 · 관심사를 고르면 딱 맞는 프로젝트를 만들어요</span>';
      suggestions.hidden = !round;
      // 리롤이 남았을 때만 알려준다 (다 쓰면 아이콘이 흐려지는 것으로 충분)
      count.textContent = round?.remainingRerolls ? `남은 리롤 ${round.remainingRerolls}회` : "";
      count.hidden = !round?.remainingRerolls;
      // 목록: 지금 진행 중인 프로젝트(이어서 하기와 같은 것) + 아직 고르지 않은 후보
      suggestions.hidden = !fresh.length && !latest;
      candidates.innerHTML = (latest ? studioCard(latest) : "") +
        fresh.map(([project, slot]) => studioCard(project, slot, round.remainingRerolls)).join("");
      cont.innerHTML = latest ? continueHtml(latest) : "";
      empty.innerHTML = fresh.length ? ""
        : `<div class="room-note">${round ? "후보를 모두 보관하거나 시작했어요. 보관한 프로젝트는 보관함에 있어요. " : ""}[관심사로 새 프로젝트 만들기]로 새 후보를 받아 보세요.</div>`;
      if (window.CcleCcleUI && CcleCcleUI.drawAllPixels) CcleCcleUI.drawAllPixels(box);
    }
    box.querySelector('[data-role="studio-interest-btn"]').addEventListener("click", () => {
      if (typeof openInterestPicker === "function") openInterestPicker({ onDone: () => renderStudio(box) });
    });

    paint();
    box.addEventListener("click", async event => {
      const button = event.target.closest("button[data-studio-action]");
      if (!button || button.disabled || busy) return;

      const { studioAction: action, projectId, slot } = button.dataset;
      const projectApi = `/api/studio/${encodeURIComponent(projectId)}`;
      const generate = action === "generate";
      const controls = box.querySelectorAll("button[data-studio-action]:enabled");
      busy = true;
      controls.forEach(control => { control.disabled = true; });
      let focus = button;

      try {
        if (generate) {
          requestId ??= newKey();
          suggestions.hidden = true;
          loading.hidden = false;
          loading.textContent = "관심사에 맞는 프로젝트를 준비하고 있어요…";
          const [next] = await Promise.all([
            api(STUDIO_ROUND, { method: "POST", body: { requestId } }),
            sleep(STUDIO_LOADING_MS)
          ]);
          library = next;
          requestId = null;
          focus = count;
        } else if (action === "reroll") {
          library = await api(`${projectApi}/reroll`, { method: "POST", body: {} });
        } else if (action === "save") {
          const saved = library.projects.filter(p => p.status === "saved");
          const needed = saved.length - library.shelfLimit + 1;
          const body = {};
          if (needed > 1) {
            showToast(`새 프로젝트를 보관하려면 보관 상태인 프로젝트를 ${needed}개 삭제해 주세요.`, "error");
            return;
          }
          if (needed === 1) {
            const oldest = saved[saved.length - 1];
            const ok = await coachAsk(`보관함이 가득 찼어요 (${library.shelfLimit}개).<br>가장 오래된 <strong>'${escapeHtml(oldest.title)}'</strong>을(를) 삭제할까요?`,
              { yes: "삭제하고 보관", no: "그만두기" });
            if (!ok) return;
            body.replaceProjectIds = [oldest.id];
          }
          await api(`${projectApi}/save`, { method: "POST", body });
          library = await api(STUDIO_ROUND);
          showToast("<strong>보관함에 담았어요</strong><br>가상 프로젝트 &gt; 보관함 탭에서 다시 열 수 있어요.", "success");
        } else {
          const project = [...(library.round?.candidates || []), ...library.projects].find(p => p.id === projectId);
          const opened = project.status === "active" || project.status === "completed"
            ? project : await api(`${projectApi}/start`, { method: "POST" });
          if (box.isConnected) openStudio(opened);
          return;
        }
        if (!box.isConnected) return;
        paint();
        if (action === "reroll") {
          focus = candidates.querySelector(`[data-slot="${slot}"]:enabled`) || count;
        } else if (action === "save") {
          focus = box.querySelector(`[data-studio-action="start"][data-project-id="${CSS.escape(projectId)}"]`) || button;
        }
      } catch (err) {
        if (!box.isConnected) return;
        suggestions.hidden = !library.round;
        const message = action === "save" && err.status === 409
          ? "보관함 상태가 바뀌었어요. 다시 확인하고 보관해 주세요."
          : err.message;
        showToast(escapeHtml(message), "error");
        if ((action === "reroll" || action === "save") && (err.status === 404 || err.status === 409)) {
          const latest = await api(STUDIO_ROUND).catch(() => null);
          if (latest && box.isConnected) {
            library = latest;
            paint();
            focus = count;
          }
        }
      } finally {
        busy = false;
        loading.hidden = true;
        loading.textContent = "";
        controls.forEach(control => { control.disabled = false; });
        if (focus.isConnected && (document.activeElement === document.body || document.activeElement === button)) {
          focus.focus({ preventScroll: true });
        }
      }
    });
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
        <span class="hud-stage-title">${escapeHtml(project.title)}</span>
        <span class="concept-pill">AI 맞춤 프로젝트</span>
        ${project.status === "completed" ? '<span class="cleared-tag">🏁 완성</span>' : ""}
        <div class="hud-stage-desc">${escapeHtml(project.summary)}</div>
      </div></div>
      <div class="td-progress"><i style="width:${Math.round(project.completedSteps / total * 100)}%"></i><span>단계 ${project.completedSteps} / ${total} 완료</span></div>
      ${project.previewInput || project.previewOutput ? `
      <div class="card room-card project-gen studio-preview">
        <div class="room-card-title">완성하면 이렇게 동작해요</div>
        <div class="gen-row"><span class="selector-label">입력 예</span><code class="studio-io">${escapeHtml(project.previewInput || "-")}</code></div>
        <div class="gen-row"><span class="selector-label">출력 예</span><code class="studio-io">${escapeHtml(project.previewOutput || "-")}</code></div>
      </div>` : ""}
      ${current ? `
      <!-- 문제는 새 의뢰 탭의 '과제'와 같은 모양: 배지 + 제목 / 진한 설명 / 예시 테스트 / 편집기 / 채점 / 힌트(아래) -->
      <div class="code-mission task-box studio-task">
        <div class="code-mission-head">
          <span class="code-mission-badge">${current.number}단계 과제</span>
          <strong>${escapeHtml(current.title)}</strong>
        </div>
        <div class="code-mission-inst studio-inst">${fmt(current.instruction)}</div>
        ${current.examples.length ? `<div class="task-examples"><strong>예시 테스트</strong>${current.examples.map(e =>
          `<code>입력 ${escapeHtml(e.input)} → 출력 ${escapeHtml(e.output)}</code>`).join("")}</div>` : ""}
        ${codeEditor(current.code || current.starterCode, `${current.number}단계 코드`)}
        <div class="code-mission-actions"><span class="spacer"></span><button class="btn btn-submit" type="button" data-act="submit">채점하기</button></div>
        ${renderHints(current.hints)}
        ${current.feedback ? `<div class="tracer-explanation is-wrong"><div class="exp-title">아직 통과하지 못했어요</div><div class="exp-body">${fmt(current.feedback)}</div></div>` : ""}
      </div>` : `
      <div class="tracer-explanation"><div class="exp-title">모든 단계를 통과했어요!</div>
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
        loadUserProfile();
        loadHome();
        const passed = next.steps.find(s => s.number === current.number).passed;
        if (passed && window.CcleCcleUI && CcleCcleUI.fx) CcleCcleUI.fx.nice(view, "통과!");
        openStudio(next);
      } catch (err) {
        btn.disabled = false;
        showToast(escapeHtml(err.message), "error");
      }
    });
  }

  // 📁 프로젝트 보관함 탭: 보관 · 진행 중 · 완성한 AI 프로젝트 (이번 라운드 칸에 있는 보관한 카드도 포함)
  async function renderStudioShelf(el) {
    let library;
    try {
      library = await api(STUDIO_ROUND);
    } catch (err) {
      if (el.isConnected) el.innerHTML = errorHtml(err);
      return;
    }
    if (!el.isConnected) return;
    const kept = library.projects.filter(p => p.status !== "candidate");
    const savedN = kept.filter(p => p.status === "saved").length;
    el.innerHTML = kept.length
      ? `<div class="shelf-head">AI 맞춤 프로젝트 <small>보관 ${savedN} / ${library.shelfLimit}개${kept.length > savedN ? ` · 진행·완성 ${kept.length - savedN}개` : ""}</small></div><div class="project-grid">${kept.map(p => studioCard(p)).join("")}</div>`
      : `<div class="shelf-head">AI 맞춤 프로젝트</div><div class="room-note">아직 보관하거나 시작한 AI 맞춤 프로젝트가 없어요. 내 학습 &gt; 고급에서 [보관]을 누르면 여기에 모여요.</div>`;
    // 카드마다 [삭제] (보관함에서만)
    el.querySelectorAll(".project-card").forEach(card => {
      const id = card.querySelector('[data-studio-action="start"]')?.dataset.projectId;
      if (!id) return;
      card.querySelector(".project-card-top").insertAdjacentHTML("beforeend",
        `<button class="shelf-del" type="button" data-shelf-del="${escapeHtml(id)}" aria-label="보관함에서 삭제" title="보관함에서 삭제"></button>`);
    });
    el.querySelectorAll("[data-shelf-del]").forEach(b => b.addEventListener("click", async () => {
      const p = kept.find(x => x.id === b.dataset.shelfDel);
      if (!p) return;
      b.disabled = true;
      try {
        if (!(await confirmShelfDelete(p.title))) return;
        await api(`/api/studio/${encodeURIComponent(p.id)}`, { method: "DELETE" });
        showToast("보관함에서 삭제했어요.", "success");
        await renderStudioShelf(el);
      } catch (err) {
        showToast(escapeHtml(err.message), "error");
      } finally {
        b.disabled = false;
      }
    }));
    if (window.CcleCcleUI && CcleCcleUI.drawAllPixels) CcleCcleUI.drawAllPixels(el);
    el.querySelectorAll('[data-studio-action="start"]').forEach(b => b.addEventListener("click", async () => {
      const project = kept.find(p => p.id === b.dataset.projectId);
      if (!project) return;
      b.disabled = true;
      try {
        openStudio(project.status === "active" || project.status === "completed"
          ? project : await api(`/api/studio/${encodeURIComponent(project.id)}/start`, { method: "POST" }));
      } catch (err) {
        b.disabled = false;
        showToast(escapeHtml(err.message), "error");
      }
    }));
  }

  // 개념 연습 과제 (coursework)
  const VERDICT_OK = "정답";

  // 관심 개념(내 학습에서 고른 것)을 과제 개념 목록 맨 앞으로
  const isFocus = (c) => typeof focusConcepts === "function" && focusConcepts().includes(c);
  const orderByFocus = (list) => [...list.filter(isFocus), ...list.filter(c => !isFocus(c))];

  async function renderCoursework(box, polls = 0) {
    let current, concepts;
    try {
      [current, concepts] = await Promise.all([api("/api/coursework/current"), api("/api/coursework/concepts")]);
    } catch (err) {
      box.innerHTML = `<div class="room-card-title">개념 연습 과제</div>${errorHtml(err)}`;
      return;
    }
    if (!box.isConnected) return;
    const a = current.assignment;
    const title = `<div class="room-card-title">개념 연습 과제</div>`;
    const picker = !a || a.status === "graded"
      ? (concepts.concepts.length ? `<div class="gen-row"><span class="selector-label">개념</span>
          <select class="form-input" data-role="concept">${orderByFocus(concepts.concepts).map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}${isFocus(c) ? " · 관심 개념" : ""}</option>`).join("")}</select>
          <button class="btn btn-submit" type="button" data-act="gen">${a ? "새 과제 만들기" : "과제 만들기"}</button></div>`
        : '<div class="room-note">관심 개념을 고르거나 배정 프로젝트에서 개념을 익힌 뒤 과제를 받을 수 있어요.</div>')
      : "";
    const g = a?.grade;
    const grading = a?.status === "grading";
    // AI 맞춤 과제와 같은 모양: 배지 + 제목 / 진한 설명 / 만들 함수 상자 / 편집기 / 제출 / 힌트(아래)
    box.innerHTML = `${title}${a ? `
      <div class="code-mission task-box studio-task">
        <div class="code-mission-head"><span class="code-mission-badge">함수 만들기</span><strong>${escapeHtml(a.title)}</strong><span class="concept-pill">${escapeHtml(a.concept)}</span></div>
        <div class="code-mission-inst studio-inst">${fmt(a.story)}</div>
        <div class="task-examples"><strong>만들 함수</strong>
          <code>${escapeHtml(a.signature)}</code>${a.intent ? `<div class="cw-intent">${escapeHtml(a.intent)}</div>` : ""}</div>
        ${codeEditor(a.submission_code || a.starter_code, "과제 코드")}
        <div class="code-mission-actions"><span class="spacer"></span>
          <button class="btn btn-submit" type="button" data-act="submit" ${grading ? "disabled" : ""}>${grading ? "채점 중..." : "제출하기"}</button></div>
        ${renderHints(a.hints)}
      </div>
      ${a.status === "retryable" ? '<div class="room-note bk-error">채점하지 못했어요. 다시 제출해주세요.</div>' : ""}
      ${g ? `<div class="tracer-explanation ${g.verdict === VERDICT_OK ? "" : "is-wrong"}">
        <div class="exp-title">${g.verdict === VERDICT_OK ? "" : ""} ${escapeHtml(g.verdict)} · ${g.score}점</div>
        <div class="exp-body">${fmt(g.feedback)}</div>${typeof gradeDetailHtml === "function" ? gradeDetailHtml(g) : ""}</div>` : ""}` : ""}${picker}`;
    const gen = box.querySelector('[data-act="gen"]');
    const btn = box.querySelector('[data-act="submit"]');
    if (gen) gen.addEventListener("click", async () => {
      const select = box.querySelector('[data-role="concept"]');
      gen.disabled = select.disabled = true;
      if (btn) btn.disabled = true;
      try {
        await api("/api/coursework/generate", { method: "POST", body: { concept: select.value } });
        if (box.isConnected) await renderCoursework(box);
      } catch (err) {
        gen.disabled = select.disabled = false;
        if (btn) btn.disabled = false;
        showToast(escapeHtml(err.message), "error");
      }
    });
    if (!a) return;
    if (typeof bindGradeDetail === "function") bindGradeDetail(box);
    const area = wireEditor(box);
    btn.addEventListener("click", async () => {
      if (!area.value.trim()) return;
      btn.disabled = true;
      if (gen) gen.disabled = true;
      try {
        await api(`/api/coursework/${encodeURIComponent(a.id)}/submit`, { method: "POST", body: { code: area.value } });
        loadUserProfile();
        loadHome();
        renderCoursework(box);
      } catch (err) {
        btn.disabled = false;
        if (gen) gen.disabled = false;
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
      <div class="room-card-title">내 말로 설명하기 <small class="text-dim">AI가 ${E.maxScore}점 만점으로 채점해요</small></div>
      <div class="tracer-question-banner">${escapeHtml(E.prompt)}</div>
      <textarea class="form-input bk-explain-input" data-role="answer" maxlength="4000" rows="4" placeholder="내 말로 설명을 써보세요.">${escapeHtml(attempt ? attempt.answer : "")}</textarea>
      <div class="modal-action-row">
        ${attempt && attempt.status === "retryable" ? '<button class="btn btn-secondary" type="button" data-act="retry">같은 답으로 다시 채점</button>' : ""}
        <button class="btn btn-run" type="button" data-act="submit" ${waiting ? "disabled" : ""}>${attempt ? "새로 제출하기" : "제출하기"} ▶</button>
      </div>
      ${attempt && attempt.status !== "completed" ? `<div class="room-note ${attempt.status === "retryable" ? "bk-error" : ""}">${EXPLAIN_STATUS[attempt.status]}
        ${attempt.errorCode === "unconfigured" ? " AI 채점 서버가 아직 연결되지 않았어요. 답안은 저장돼 있어서 서버가 연결되면 다시 채점할 수 있어요." : ""}</div>` : ""}
      ${r ? `<div class="tracer-explanation ${attempt.score >= attempt.maxScore ? "" : "is-wrong"}">
        <div class="exp-title">${attempt.score} / ${attempt.maxScore}점</div>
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

  window.BackendFeatures = { mountHome, mountCourse, renderStudioShelf, renderHints };
})();
