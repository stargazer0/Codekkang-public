// js/admin.js - 코드깡 관리자 페이지
// 탭: 학습 통계(대시보드) · 회원 관리(상세 · 이용 정지 · 권한 · 비밀번호 초기화 · 삭제) · AI 프로젝트 · 콘텐츠 관리 · 작업 기록

const TOKEN_KEY = "pystep_token";
let USERS = [];
let ME = null;
let TAB = "dash";

function getToken() {
  try { return localStorage.getItem(TOKEN_KEY); } catch (e) { return null; }
}

async function api(path, { method = "GET", body } = {}) {
  const res = await requestApi(path, { method, body, token: getToken() });
  const data = res.data;
  if (!res.ok) {
    if (res.status === 401 || res.status === 403) {
      document.getElementById("admin-panel").replaceChildren();
      document.getElementById("admin-dialog-layer").replaceChildren();
      location.replace("/");
    }
    const err = new Error((data && typeof data.detail === "string" && data.detail) || `요청 실패 (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return data;
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function showToast(html, type = "success", durationMs = 4000) {
  const stack = document.getElementById("toast-stack");
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.innerHTML = html;
  stack.appendChild(toast);
  setTimeout(() => { toast.classList.add("hide"); setTimeout(() => toast.remove(), 400); }, durationMs);
}

function blocked(msg) {
  document.getElementById("admin-blocked").style.display = "block";
  document.getElementById("admin-blocked-msg").textContent = msg;
}

const fmtDate = (s) => escapeHtml((s || "").slice(0, 10)) || "-";
const fmtTime = (s) => escapeHtml((s || "").replace("T", " ").slice(0, 16)) || "-";
const ACTION_LABEL = {
  suspend: "이용 정지", unsuspend: "정지 해제", grant_admin: "관리자 지정", revoke_admin: "관리자 해제",
  reset_password: "비밀번호 초기화", delete: "계정 삭제",
  hide_project: "AI 프로젝트 숨김", unhide_project: "AI 프로젝트 다시 보이기",
  content_create: "콘텐츠 추가", content_update: "콘텐츠 수정", content_delete: "콘텐츠 삭제"
};

/* ---------------- XP 대화상자 (브라우저 기본 confirm · prompt 대신) ---------------- */
// xpDialog({ title, html, ok, cancel, danger, wide }) → 확인을 누르면 대화상자 안의 입력값 { name: value }, 취소면 null
// extra: 왼쪽에 버튼 하나 더 ({ label, danger }) → 누르면 { extra: true }
function xpDialog({ title, html, ok = "확인", cancel = "취소", danger = false, wide = false, extra = null, onOpen } = {}) {
  return new Promise(resolve => {
    const layer = document.getElementById("admin-dialog-layer");
    layer.innerHTML = `
      <form class="admin-window admin-dialog ${wide ? "wide" : ""}" role="dialog" aria-modal="true" aria-labelledby="admin-dialog-title" novalidate>
        <div class="xp-titlebar">
          <span class="xp-title-text" id="admin-dialog-title">${escapeHtml(title)}</span>
          <span class="xp-title-btns"><button type="button" class="xp-close admin-close" data-x aria-label="닫기">×</button></span>
        </div>
        <div class="admin-dialog-body">${html}</div>
        <div class="admin-dialog-foot">
          ${extra ? `<button type="button" class="btn ${extra.danger ? "btn-danger" : "btn-secondary"} admin-dialog-extra" data-extra>${escapeHtml(extra.label)}</button>` : ""}
          <span class="admin-dialog-error" role="alert"></span>
          ${cancel ? `<button type="button" class="btn btn-secondary" data-x>${escapeHtml(cancel)}</button>` : ""}
          <button type="submit" class="btn ${danger ? "btn-danger" : "btn-submit"}">${escapeHtml(ok)}</button>
        </div>
      </form>`;
    layer.hidden = false;
    const form = layer.querySelector("form");
    const close = (val) => {
      layer.hidden = true;
      layer.innerHTML = "";
      document.removeEventListener("keydown", onKey);
      resolve(val);
    };
    const onKey = (e) => { if (e.key === "Escape") close(null); };
    document.addEventListener("keydown", onKey);
    form.querySelectorAll("[data-x]").forEach(b => b.addEventListener("click", () => close(null)));
    const ex = form.querySelector("[data-extra]");
    if (ex) ex.addEventListener("click", () => close({ extra: true }));
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const values = {};
      form.querySelectorAll("[name]").forEach(el => {
        if ((el.type === "radio" || el.type === "checkbox") && !el.checked) return;
        values[el.name] = el.value;
      });
      const check = form._validate ? form._validate(values) : "";
      if (check) { form.querySelector(".admin-dialog-error").textContent = check; return; }
      close(values);
    });
    if (onOpen) onOpen(form);
    (form.querySelector("[name]") || form.querySelector('[type="submit"]')).focus();
  });
}

/* ---------------- 시작 ---------------- */
document.addEventListener("DOMContentLoaded", async () => {
  if (location.protocol === "file:") {
    blocked("서버를 켠 뒤 http://127.0.0.1:8000/admin.html 로 접속해주세요.");
    return;
  }
  if (APP_CONFIG.USE_MOCK && !getToken()) {
    blocked("관리자 계정으로 로그인해야 들어올 수 있어요. 잠시 후 학습 화면으로 돌아갑니다.");
    setTimeout(() => location.replace("./"), 2500);
    return;
  }
  try {
    ME = await api("/api/user/me");
  } catch (err) {
    blocked("로그인이 만료되었어요. 학습 화면에서 다시 로그인해주세요.");
    return;
  }
  if (!ME.is_admin) {
    // 관리자(admin) 계정으로 로그인한 경우에만 들어올 수 있다. 일반 회원은 학습 화면으로 돌려보낸다.
    blocked(`${ME.nickname}님은 관리자가 아니에요. 관리자 계정으로 로그인해야 들어올 수 있어요. 잠시 후 학습 화면으로 돌아갑니다.`);
    setTimeout(() => location.replace("./"), 2500);
    return;
  }

  document.getElementById("admin-me").textContent = `관리자: ${ME.nickname} (${ME.username})`;
  document.getElementById("admin-panel").style.display = "flex";
  document.getElementById("admin-refresh").addEventListener("click", () => loadTab(TAB));
  // 검색: AI 프로젝트 · 작업 기록 탭에서는 그 탭 안에서, 나머지는 회원 관리에서 찾는다
  document.getElementById("admin-search").addEventListener("input", () => {
    if (TAB === "studio") return renderStudio();
    if (TAB === "content") return renderContent();
    if (TAB === "log") return loadLog();
    if (TAB !== "users") switchTab("users");
    renderUsers();
  });
  document.querySelectorAll(".admin-tab").forEach(b => b.addEventListener("click", () => switchTab(b.dataset.tab)));
  document.querySelector("#admin-filter-bar button").addEventListener("click", () => { FILTER = null; renderUsers(); });
  document.getElementById("admin-content-add").addEventListener("click", () => editContent(null));
  switchTab("dash");
});

function switchTab(tab) {
  TAB = tab;
  document.querySelectorAll(".admin-tab").forEach(b => {
    const on = b.dataset.tab === tab;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", String(on));
  });
  document.querySelectorAll(".admin-page").forEach(p => { p.hidden = p.dataset.page !== tab; });
  loadTab(tab);
}

function loadTab(tab) {
  if (tab === "dash") loadStats();
  else if (tab === "users") loadUsers();
  else if (tab === "studio") loadStudio();
  else if (tab === "content") loadContent();
  else loadLog();
}

function setStatus(text) { document.getElementById("admin-status").textContent = text; }

/* ---------------- 학습 통계 ---------------- */
async function loadStats() {
  try {
    const s = await api("/api/admin/stats");
    const m = s.summary;
    // 요약 칸을 누르면 회원 관리 탭에서 그 분류의 회원만 보여준다
    const box = document.getElementById("admin-summary");
    box.innerHTML = [
      ["all", "전체 회원", m.total_users], ["today", "오늘 활동", m.active_today], ["new", "이번 주 가입", m.new_this_week],
      ["stopped", "이용 정지", m.suspended], ["low", "평균 정답률", `${m.avg_accuracy}%`]
    ].map(([key, label, val]) => `<button type="button" class="admin-stat" data-filter="${key}" title="${escapeHtml(FILTERS[key].label)} 보기">
      <span>${label}</span><strong>${val}</strong></button>`).join("");
    box.querySelectorAll("[data-filter]").forEach(b => b.addEventListener("click", () => {
      FILTER = b.dataset.filter === "all" ? null : b.dataset.filter;
      document.getElementById("admin-search").value = "";
      switchTab("users");
    }));

    const maxC = Math.max(1, ...s.top_wrong_concepts.map(c => c.wrong_count));
    document.getElementById("admin-wrong-concepts").innerHTML = s.top_wrong_concepts.map((c, i) => `
      <li><span class="admin-bar-label"><b>${i + 1}</b> ${escapeHtml(c.concept)} <small>${escapeHtml(c.menu)} · ${c.users}명</small></span>
        <span class="admin-bar"><i style="width:${Math.round(c.wrong_count / maxC * 100)}%"></i></span><span class="admin-bar-num">${c.wrong_count}회</span></li>`).join("");

    const maxD = Math.max(1, ...s.daily_active.map(d => d.active));
    document.getElementById("admin-daily").innerHTML = s.daily_active.map(d => `
      <div class="admin-col" title="${escapeHtml(d.date)} · ${d.active}명"><span class="admin-col-num">${d.active}</span>
        <span class="admin-col-bar"><i style="height:${Math.round(d.active / maxD * 100)}%"></i></span>
        <span class="admin-col-label">${escapeHtml(d.date.slice(5).replace("-", "/"))}</span></div>`).join("");

    WRONG_PROBLEMS = s.top_wrong_problems;
    renderWrongProblems(0);

    const maxM = Math.max(1, ...s.menu_usage.map(u => u.attempts));
    document.getElementById("admin-menu-usage").innerHTML = s.menu_usage.map(u => `
      <li><span class="admin-bar-label">${escapeHtml(u.label)}</span>
        <span class="admin-bar"><i style="width:${Math.round(u.attempts / maxM * 100)}%"></i></span><span class="admin-bar-num">${u.attempts}회</span></li>`).join("");
    setStatus(`회원 ${m.total_users}명 · 오늘 활동 ${m.active_today}명`);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

// 많이 틀리는 문제: 한 번에 4개씩, ◀ ▶ 로 넘겨 보기
const WRONG_PER_PAGE = 4;
let WRONG_PROBLEMS = [];
let wrongPage = 0;
function renderWrongProblems(page) {
  const pages = Math.max(1, Math.ceil(WRONG_PROBLEMS.length / WRONG_PER_PAGE));
  wrongPage = Math.max(0, Math.min(pages - 1, page));
  const start = wrongPage * WRONG_PER_PAGE;
  const rows = WRONG_PROBLEMS.slice(start, start + WRONG_PER_PAGE).map((p, i) => `
    <tr><td>${start + i + 1}</td><td class="admin-cell-title" title="${escapeHtml(p.title)}">${escapeHtml(p.title)}</td><td>${escapeHtml(p.menu)}</td><td>${p.attempts}</td>
      <td><span class="admin-rate ${p.wrong_rate >= 60 ? "hot" : ""}">${p.wrong_rate}%</span></td></tr>`);
  // 마지막 쪽도 높이가 같게 빈 줄로 채운다
  while (rows.length < WRONG_PER_PAGE) rows.push('<tr class="admin-row-empty"><td colspan="5">&nbsp;</td></tr>');
  document.getElementById("admin-wrong-problems").innerHTML = WRONG_PROBLEMS.length ? rows.join("") : '<tr><td colspan="5" class="admin-empty">아직 기록이 없어요.</td></tr>';
  const pager = document.getElementById("admin-wrong-pager");
  pager.querySelector(".admin-pager-info").textContent = `${wrongPage + 1} / ${pages} 쪽 · 전체 ${WRONG_PROBLEMS.length}문제`;
  pager.querySelector('[data-page="-1"]').disabled = wrongPage === 0;
  pager.querySelector('[data-page="1"]').disabled = wrongPage >= pages - 1;
}
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("#admin-content-pager [data-cpage]").forEach(b =>
    b.addEventListener("click", () => { contentPage += Number(b.dataset.cpage); renderContent(); }));
  document.querySelectorAll("#admin-wrong-pager [data-page]").forEach(b =>
    b.addEventListener("click", () => renderWrongProblems(wrongPage + Number(b.dataset.page))));
});

/* ---------------- 회원 관리 ---------------- */
// 학습 통계의 요약 칸에서 고른 분류
const dayStr = offset => new Date(Date.now() + (offset * 24 + 9) * 3600000).toISOString().slice(0, 10);
const FILTERS = {
  all: { label: "전체 회원", fn: () => true },
  today: { label: "오늘 활동한 회원", fn: (u) => u.last_active_date === dayStr(0) },
  new: { label: "이번 주(최근 7일) 가입한 회원", fn: (u) => (u.created_at || "").slice(0, 10) >= dayStr(-6) },
  stopped: { label: "이용 정지된 회원", fn: (u) => u.status === "suspended" },
  low: { label: "정답률 60% 미만 회원 (도움이 필요한 회원)", fn: (u) => (u.accuracy || 0) < 60 }
};
let FILTER = null;
async function loadUsers() {
  try {
    USERS = await api("/api/admin/users");
    renderUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

function statusHtml(u) {
  if (u.status !== "suspended") return '<span class="admin-state ok">정상</span>';
  return `<span class="admin-state stop" title="${escapeHtml((u.suspension && u.suspension.reason) || "")}">정지${u.suspended_until ? ` ~${escapeHtml(u.suspended_until.slice(5))}` : " (무기한)"}</span>`;
}

function renderUsers() {
  const q = document.getElementById("admin-search").value.trim().toLowerCase();
  const rows = document.getElementById("admin-user-rows");
  const f = FILTER ? FILTERS[FILTER] : null;
  const list = USERS.filter(u => (!f || f.fn(u)) && (!q || u.username.toLowerCase().includes(q) || u.nickname.toLowerCase().includes(q)));
  const bar = document.getElementById("admin-filter-bar");
  bar.hidden = !f;
  if (f) bar.querySelector("span").textContent = `보기: ${f.label} · ${list.length}명`;
  setStatus(q || f ? `회원 ${USERS.length}명 중 ${list.length}명 표시` : `회원 ${USERS.length}명 · 정지 ${USERS.filter(u => u.status === "suspended").length}명`);

  rows.innerHTML = "";
  if (list.length === 0) {
    rows.innerHTML = `<tr><td colspan="10" class="admin-empty">${f ? "이 분류에 해당하는 회원이 없어요." : "검색 결과가 없어요."}</td></tr>`;
    return;
  }
  list.forEach(u => {
    const isMe = u.id === ME.id;
    const stopped = u.status === "suspended";
    const tr = document.createElement("tr");
    if (isMe) tr.className = "is-me";
    if (stopped) tr.classList.add("is-stopped");
    tr.innerHTML = `
      <td>${u.id}</td>
      <td>${escapeHtml(u.username)}${u.is_admin ? ' <span class="admin-tag">관리자</span>' : ""}${u.no_password ? ' <span class="admin-tag warn" title="아직 비밀번호를 설정하지 않은 예전 계정">비번 없음</span>' : ""}</td>
      <td>${escapeHtml(u.nickname)}${isMe ? " (나)" : ""}</td>
      <td>${statusHtml(u)}</td>
      <td>Lv.${u.level} / ${u.exp}</td>
      <td><span class="admin-rate ${(u.accuracy || 0) < 60 ? "hot" : ""}">${u.accuracy ?? "-"}%</span></td>
      <td>${u.solved}</td>
      <td>${fmtDate(u.created_at)}</td>
      <td>${escapeHtml(u.last_active_date || "-")}</td>
      <td class="admin-actions">
        <button class="btn btn-submit" data-act="detail" type="button">상세</button>
        <button class="btn btn-secondary" data-act="suspend" type="button" ${isMe ? "disabled" : ""}>${stopped ? "정지 해제" : "이용 정지"}</button>
        <button class="btn btn-secondary" data-act="reset" type="button">비번 초기화</button>
        <button class="btn btn-secondary" data-act="admin" type="button" ${isMe ? "disabled" : ""}>${u.is_admin ? "관리자 해제" : "관리자 지정"}</button>
        <button class="btn btn-danger" data-act="delete" type="button" ${isMe ? "disabled title='자기 자신은 삭제할 수 없어요'" : ""}>삭제</button>
      </td>
    `;
    tr.querySelector('[data-act="detail"]').addEventListener("click", () => openDetail(u));
    tr.querySelector('[data-act="suspend"]').addEventListener("click", () => (stopped ? unsuspend(u) : suspend(u)));
    tr.querySelector('[data-act="reset"]').addEventListener("click", () => resetPassword(u));
    tr.querySelector('[data-act="admin"]').addEventListener("click", () => toggleAdmin(u));
    tr.querySelector('[data-act="delete"]').addEventListener("click", () => deleteUser(u));
    rows.appendChild(tr);
  });
}

async function openDetail(u) {
  let d;
  try {
    d = await api(`/api/admin/users/${u.id}`);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    return;
  }
  const st = d.stats;
  const stop = d.suspension;
  const res = await xpDialog({
    title: `회원 상세 - ${d.nickname} (${d.username})`, wide: true, ok: "닫기", cancel: "",
    extra: d.id === ME.id ? null : { label: stop ? "정지 해제" : "이용 정지", danger: !stop },
    html: `
      <div class="admin-detail">
        <dl class="admin-kv">
          <dt>아이디</dt><dd>${escapeHtml(d.username)}${d.is_admin ? ' <span class="admin-tag">관리자</span>' : ""}</dd>
          <dt>닉네임</dt><dd>${escapeHtml(d.nickname)}</dd>
          <dt>상태</dt><dd>${statusHtml(d)}</dd>
          <dt>가입일</dt><dd>${fmtDate(d.created_at)}</dd>
          <dt>최근 활동</dt><dd>${escapeHtml(d.last_active_date || "-")}</dd>
          <dt>레벨</dt><dd>Lv.${d.level} · EXP ${d.exp}</dd>
          <dt>내 수준</dt><dd>${escapeHtml(d.skill)}</dd>
          <dt>출석</dt><dd>총 ${d.total_attendance}일 · 연속 ${d.streak}일</dd>
        </dl>
        ${stop ? `<div class="admin-stop-box"><b>${stop.until ? `${escapeHtml(stop.until)}까지 정지` : "무기한 정지"}</b> · 사유: ${escapeHtml(stop.reason)}<br><small>${escapeHtml(stop.by)} · ${fmtTime(stop.at)}</small></div>` : ""}
        <fieldset class="admin-group"><legend>학습 기록</legend>
          <div class="admin-mini-stats">
            <span><b>${st.quiz_attempts}</b>문제 풀이</span><span><b>${st.accuracy}%</b>정답률</span><span><b>${st.tasks_passed}</b>통과 과제</span>
            <span><b>${st.designs_passed}</b>합격 설계</span><span><b>${st.vocab_mastered}</b>외운 단어</span><span><b>${st.projects_completed}</b>완성 프로젝트</span>
          </div>
        </fieldset>
        <div class="admin-detail-2">
          <fieldset class="admin-group"><legend>많이 틀린 개념</legend>
            <ul class="admin-list">${d.weak_concepts.map(c => `<li>${escapeHtml(c)}</li>`).join("") || "<li>없음</li>"}</ul></fieldset>
          <fieldset class="admin-group"><legend>최근 틀린 문제</legend>
            <ul class="admin-list">${d.recent_wrong.map(w => `<li>${escapeHtml(w.title)} <small>${escapeHtml(w.menu)} · ${fmtDate(w.at)}</small></li>`).join("") || "<li>없음</li>"}</ul></fieldset>
        </div>
        <fieldset class="admin-group"><legend>이 회원에 대한 관리 기록</legend>
          <ul class="admin-list">${d.admin_log.map(l => `<li>${fmtTime(l.at)} · ${escapeHtml(ACTION_LABEL[l.action] || l.action)} <small>${escapeHtml(l.detail)} · ${escapeHtml(l.admin)}</small></li>`).join("") || "<li>없음</li>"}</ul></fieldset>
      </div>`
  });
  if (res && res.extra) { if (stop) unsuspend(u); else suspend(u); }
}

async function suspend(u) {
  const values = await xpDialog({
    title: `이용 정지 - ${u.nickname}`, ok: "정지하기", danger: true,
    html: `
      <p class="admin-dialog-text"><b>${escapeHtml(u.nickname)}</b> (${escapeHtml(u.username)}) 님의 로그인과 학습을 막아요.</p>
      <div class="admin-radio-row" role="radiogroup" aria-label="정지 기간">
        ${[["1", "1일"], ["3", "3일"], ["7", "7일"], ["30", "30일"], ["", "무기한"]].map(([v, l], i) =>
          `<label><input type="radio" name="days" value="${v}" ${i === 2 ? "checked" : ""}> ${l}</label>`).join("")}
      </div>
      <label class="form-label" for="admin-stop-reason">정지 사유 <small>(회원에게 보여줘요)</small></label>
      <textarea class="form-input" id="admin-stop-reason" name="reason" rows="3" maxlength="200" placeholder="예: 다른 회원에게 욕설"></textarea>`,
    onOpen: (form) => { form._validate = (v) => (v.reason && v.reason.trim() ? "" : "정지 사유를 적어주세요."); }
  });
  if (!values) return;
  try {
    await api(`/api/admin/users/${u.id}/suspend`, { method: "POST", body: { days: values.days ? Number(values.days) : null, reason: values.reason.trim() } });
    showToast(`'${escapeHtml(u.nickname)}' 님을 ${values.days ? `${values.days}일` : "무기한"} 정지했어요.`, "success");
    loadUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function unsuspend(u) {
  const ok = await xpDialog({ title: "정지 해제", ok: "해제하기", html: `<p class="admin-dialog-text"><b>${escapeHtml(u.nickname)}</b> 님의 이용 정지를 풀까요?</p>` });
  if (!ok) return;
  try {
    await api(`/api/admin/users/${u.id}/unsuspend`, { method: "POST" });
    showToast(`'${escapeHtml(u.nickname)}' 님의 정지를 풀었어요.`, "success");
    loadUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function deleteUser(u) {
  const values = await xpDialog({
    title: "계정 삭제", ok: "삭제하기", danger: true,
    html: `<p class="admin-dialog-text">정말 <b>${escapeHtml(u.nickname)}</b> (아이디: ${escapeHtml(u.username)}) 계정을 삭제할까요?<br>
      학습 기록·오답노트·아이템이 모두 지워지고 되돌릴 수 없어요.</p>
      <label class="form-label" for="admin-del-confirm">확인하려면 아이디를 그대로 입력하세요</label>
      <input class="form-input" id="admin-del-confirm" name="typed" autocomplete="off" placeholder="${escapeHtml(u.username)}">`,
    onOpen: (form) => { form._validate = (v) => ((v.typed || "").trim() === u.username ? "" : "아이디가 일치하지 않아요."); }
  });
  if (!values) return;
  try {
    await api(`/api/admin/users/${u.id}`, { method: "DELETE" });
    showToast(`'${escapeHtml(u.nickname)}' 계정을 삭제했어요.`, "success");
    loadUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function toggleAdmin(u) {
  const ok = await xpDialog({ title: u.is_admin ? "관리자 해제" : "관리자 지정", ok: u.is_admin ? "해제하기" : "지정하기",
    html: `<p class="admin-dialog-text"><b>${escapeHtml(u.nickname)}</b> 님을 ${u.is_admin ? "관리자에서 해제" : "관리자로 지정"}할까요?</p>` });
  if (!ok) return;
  try {
    await api(`/api/admin/users/${u.id}/admin`, { method: "POST", body: { is_admin: !u.is_admin } });
    loadUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function resetPassword(u) {
  const ok = await xpDialog({ title: "비밀번호 초기화", ok: "초기화하기",
    html: `<p class="admin-dialog-text"><b>${escapeHtml(u.nickname)}</b> 님의 비밀번호를 임시 비밀번호로 초기화할까요?<br>해당 사용자는 모든 기기에서 로그아웃돼요.</p>` });
  if (!ok) return;
  try {
    const res = await api(`/api/admin/users/${u.id}/reset-password`, { method: "POST" });
    showToast(`임시 비밀번호: <strong class="mono">${escapeHtml(res.temp_password)}</strong><br>사용자에게 전달한 뒤 프로필에서 바꾸도록 안내해주세요.`, "info", 15000);
    loadUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

/* ---------------- AI가 만든 프로젝트 ---------------- */
const STUDIO_LABEL = { candidate: "후보", saved: "보관", active: "진행 중", completed: "완성" };
const STUDIO_FILTERS = [["all", "전체"], ["candidate", "후보"], ["saved", "보관"], ["active", "진행 중"], ["completed", "완성"], ["hidden", "숨김"]];
let STUDIO = [];
let STUDIO_FILTER = "all";

async function loadStudio() {
  try {
    STUDIO = await api("/api/admin/studio-projects");
    renderStudio();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

function renderStudio() {
  const q = document.getElementById("admin-search").value.trim().toLowerCase();
  const count = (key) => STUDIO.filter(p => key === "all" ? true : key === "hidden" ? !!p.hidden : p.status === key && !p.hidden).length;
  const bar = document.getElementById("admin-studio-filter");
  bar.innerHTML = STUDIO_FILTERS.map(([k, label]) =>
    `<button type="button" role="radio" class="admin-chip ${STUDIO_FILTER === k ? "on" : ""}" aria-checked="${STUDIO_FILTER === k}" data-sf="${k}">${label} <b>${count(k)}</b></button>`).join("");
  bar.querySelectorAll("[data-sf]").forEach(b => b.addEventListener("click", () => { STUDIO_FILTER = b.dataset.sf; renderStudio(); }));

  const list = STUDIO.filter(p => (STUDIO_FILTER === "all" || (STUDIO_FILTER === "hidden" ? p.hidden : p.status === STUDIO_FILTER && !p.hidden))
    && (!q || [p.title, p.owner, p.owner_nickname, p.interest, p.concept].some(v => String(v || "").toLowerCase().includes(q))));
  const rows = document.getElementById("admin-studio-rows");
  rows.innerHTML = list.length ? "" : `<tr><td colspan="9" class="admin-empty">${q || STUDIO_FILTER !== "all" ? "조건에 맞는 프로젝트가 없어요." : "아직 AI가 만든 프로젝트가 없어요."}</td></tr>`;
  list.forEach(p => {
    const tr = document.createElement("tr");
    if (p.hidden) tr.classList.add("is-stopped");
    tr.innerHTML = `
      <td class="admin-cell-title" title="${escapeHtml(p.title)}">${escapeHtml(p.title)}</td>
      <td>${escapeHtml(p.owner_nickname)} <small class="text-dim">${escapeHtml(p.owner)}</small></td>
      <td>${escapeHtml(p.interest)}</td>
      <td>${escapeHtml(p.concept)}</td>
      <td>${p.hidden ? '<span class="admin-state stop">숨김</span>' : `<span class="admin-state ok">${STUDIO_LABEL[p.status] || escapeHtml(p.status)}</span>`}</td>
      <td>${p.completed_steps} / ${p.total_steps}</td>
      <td>${p.source === "fallback" ? "기본 문제" : "AI 생성"}</td>
      <td>${fmtDate(p.created_at)}</td>
      <td class="admin-actions">
        <button class="btn btn-submit" type="button" data-act="view">상세</button>
        <button class="btn ${p.hidden ? "btn-secondary" : "btn-danger"}" type="button" data-act="hide">${p.hidden ? "다시 보이기" : "숨기기"}</button>
      </td>`;
    tr.querySelector('[data-act="view"]').addEventListener("click", () => openStudioDetail(p));
    tr.querySelector('[data-act="hide"]').addEventListener("click", () => toggleStudioHidden(p));
    rows.appendChild(tr);
  });
  setStatus(`AI 프로젝트 ${STUDIO.length}개 · 숨김 ${STUDIO.filter(p => p.hidden).length}개${q || STUDIO_FILTER !== "all" ? ` · ${list.length}개 표시` : ""}`);
}

async function openStudioDetail(p) {
  let d;
  try {
    d = await api(`/api/admin/studio-projects/${encodeURIComponent(p.id)}`);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
    return;
  }
  const res = await xpDialog({
    title: `AI 프로젝트 - ${d.title}`, wide: true, ok: "닫기", cancel: "",
    extra: { label: d.hidden ? "다시 보이기" : "숨기기", danger: !d.hidden },
    html: `
      <div class="admin-detail">
        <dl class="admin-kv">
          <dt>제목</dt><dd>${escapeHtml(d.title)}</dd>
          <dt>회원</dt><dd>${escapeHtml(d.owner_nickname)} (${escapeHtml(d.owner)})</dd>
          <dt>관심사</dt><dd>${escapeHtml(d.interest)}</dd>
          <dt>연습 개념</dt><dd>${escapeHtml(d.concept)}</dd>
          <dt>상태</dt><dd>${d.hidden ? '<span class="admin-state stop">숨김</span>' : escapeHtml(STUDIO_LABEL[d.status] || d.status)}</dd>
          <dt>만든 방식</dt><dd>${d.source === "fallback" ? "기본 문제 (AI 서버 없을 때)" : "AI 생성"}</dd>
          <dt>만든 날</dt><dd>${fmtTime(d.created_at)}</dd>
          <dt>진행</dt><dd>${d.completed_steps} / ${d.total_steps} 단계</dd>
        </dl>
        ${d.hidden ? `<div class="admin-stop-box"><b>숨긴 프로젝트</b> · 사유: ${escapeHtml(d.hidden.reason)}<br><small>${escapeHtml(d.hidden.by)} · ${fmtTime(d.hidden.at)}</small></div>` : ""}
        <fieldset class="admin-group"><legend>소개</legend><p class="admin-dialog-text">${escapeHtml(d.summary)}</p></fieldset>
        <fieldset class="admin-group"><legend>단계</legend>
          <ul class="admin-list">${d.steps.map(st => `<li>${st.number}단계 · ${escapeHtml(st.title)} <small class="text-dim">${st.passed ? "통과" : "미통과"}</small></li>`).join("")}</ul></fieldset>
      </div>`
  });
  if (res && res.extra) toggleStudioHidden(d);
}

async function toggleStudioHidden(p) {
  let body = { hidden: false };
  if (!p.hidden) {
    const values = await xpDialog({
      title: "AI 프로젝트 숨기기", ok: "숨기기", danger: true,
      html: `<p class="admin-dialog-text"><b>${escapeHtml(p.title)}</b> (${escapeHtml(p.owner_nickname)})을(를) 회원 화면에서 숨겨요.<br>부적절하거나 잘못 만들어진 프로젝트일 때 써요.</p>
        <label class="form-label" for="admin-hide-reason">숨기는 이유</label>
        <textarea class="form-input" id="admin-hide-reason" name="reason" rows="3" maxlength="200" placeholder="예: 문제 설명과 예시가 맞지 않음"></textarea>`,
      onOpen: (form) => { form._validate = (v) => (v.reason && v.reason.trim() ? "" : "숨기는 이유를 적어주세요."); }
    });
    if (!values) return;
    body = { hidden: true, reason: values.reason.trim() };
  } else {
    const ok = await xpDialog({ title: "다시 보이기", ok: "다시 보이기", html: `<p class="admin-dialog-text"><b>${escapeHtml(p.title)}</b>을(를) 회원 화면에 다시 보여줄까요?</p>` });
    if (!ok) return;
  }
  try {
    await api(`/api/admin/studio-projects/${encodeURIComponent(p.id)}/hide`, { method: "POST", body });
    showToast(body.hidden ? `'${escapeHtml(p.title)}'을(를) 숨겼어요.` : `'${escapeHtml(p.title)}'을(를) 다시 보이게 했어요.`, "success");
    loadStudio();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

/* ---------------- 콘텐츠 관리 (보고서 2.2: 기본 개념 · 퀴즈 질문 · 수준 테스트 문항 · 채점 기준표) ---------------- */
// 백엔드 API 가 아직 없어서 임시 데이터로 동작한다 (GET/POST /api/admin/content/{kind}, PUT/DELETE /api/admin/content/{kind}/{id})
const LETTERS = ["①", "②", "③", "④", "⑤", "⑥"];
const optsText = (it) => (it.options || []).join("\n");
const parseOpts = (v) => String(v || "").split("\n").map(x => x.trim()).filter(Boolean);
const CONTENT = {
  concepts: {
    name: "기본 개념",
    cols: [["개념", it => `<b>${escapeHtml(it.term)}</b>`], ["분류", it => escapeHtml(it.category || "-")], ["뜻", it => escapeHtml(it.meaning)]],
    fields: [
      { name: "term", label: "개념 이름", required: true, max: 60 },
      { name: "category", label: "분류", max: 30, placeholder: "예: 리스트 (분류 탭 이름이 돼요)" },
      { name: "meaning", label: "뜻 (한 줄)", required: true, max: 200 },
      { name: "example", label: "예시 코드", type: "code", max: 1000 }
    ],
    toBody: v => ({ term: v.term.trim(), category: v.category.trim(), meaning: v.meaning.trim(), example: v.example })
  },
  quiz: {
    name: "퀴즈 질문",
    cols: [["질문", it => escapeHtml(it.question)], ["개념", it => escapeHtml(it.concept || "-")],
      ["정답", it => `${LETTERS[it.answer] || ""} ${escapeHtml((it.options || [])[it.answer] || "")}`]],
    fields: [
      { name: "question", label: "질문", type: "textarea", required: true, max: 300 },
      { name: "concept", label: "연습 개념", max: 60 },
      { name: "options", label: "보기 (한 줄에 하나, 2~6개)", type: "textarea", required: true, get: optsText },
      { name: "answer", label: "정답 번호", type: "number", required: true, get: it => (it.answer ?? 0) + 1 }
    ],
    toBody: v => ({ question: v.question.trim(), concept: v.concept.trim(), options: parseOpts(v.options), answer: Number(v.answer) - 1 })
  },
  placement: {
    name: "수준 테스트 문항",
    cols: [["난이도", it => escapeHtml(it.level || "-")], ["질문", it => escapeHtml(it.question) + (it.code ? ' <small class="text-dim">(코드 있음)</small>' : "")],
      ["정답", it => `${LETTERS[it.answer] || ""} ${escapeHtml((it.options || [])[it.answer] || "")}`]],
    fields: [
      { name: "level", label: "난이도", type: "select", options: ["하", "중", "상"] },
      { name: "question", label: "질문", type: "textarea", required: true, max: 300 },
      { name: "code", label: "코드 (없으면 비워두기)", type: "code", max: 1000 },
      { name: "options", label: "보기 (한 줄에 하나, 2~6개)", type: "textarea", required: true, get: optsText },
      { name: "answer", label: "정답 번호", type: "number", required: true, get: it => (it.answer ?? 0) + 1 }
    ],
    toBody: v => ({ level: v.level, question: v.question.trim(), code: v.code, options: parseOpts(v.options), answer: Number(v.answer) - 1 })
  },
  rubrics: {
    name: "채점 기준표",
    cols: [["문제", it => `<b>${escapeHtml(it.target)}</b>`], ["수준", it => escapeHtml(it.level || "-")],
      ["채점 항목 (배점)", it => (it.criteria || []).map(c => `${escapeHtml(c.item)} <b>${c.points}</b>`).join(" · ")]],
    fields: [
      { name: "target", label: "어떤 문제의 기준인가요", required: true, max: 80, placeholder: "예: 중급 · 주요 함수 작성" },
      { name: "level", label: "수준", type: "select", options: ["초급", "중급", "고급"] },
      { name: "criteria", label: "채점 항목 (한 줄에 '항목 | 배점', 배점 합 100)", type: "textarea", required: true,
        get: it => (it.criteria || []).map(c => `${c.item} | ${c.points}`).join("\n") }
    ],
    toBody: v => ({ target: v.target.trim(), level: v.level, criteria: parseOpts(v.criteria).map(line => {
      const [item, pts] = line.split("|");
      return { item: (item || "").trim(), points: Number(String(pts || "").trim()) || 0 };
    }) })
  }
};
let CONTENT_KIND = "concepts";
// 기본 개념은 개념 단어장처럼 분류별 탭으로 나눠 관리한다 ("" = 전체)
let CONTENT_CAT = "";
// 한 쪽에 10개씩, 화살표로 넘긴다 (스크롤이 길어지지 않게)
const CONTENT_PER_PAGE = 10;
let contentPage = 0;
let contentPageKey = "";
const CONCEPT_CAT_ORDER = ["기본 함수", "흐름 제어", "리스트", "문자열", "딕셔너리·집합", "설계 개념"];
let CONTENT_LIST = [];

async function loadContent() {
  try {
    CONTENT_LIST = await api(`/api/admin/content/${CONTENT_KIND}`);
    renderContent();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

function renderContent() {
  const C = CONTENT[CONTENT_KIND];
  const bar = document.getElementById("admin-content-kinds");
  bar.innerHTML = Object.entries(CONTENT).map(([k, c]) =>
    `<button type="button" role="radio" class="admin-chip ${CONTENT_KIND === k ? "on" : ""}" aria-checked="${CONTENT_KIND === k}" data-ck="${k}">${c.name}</button>`).join("");
  bar.querySelectorAll("[data-ck]").forEach(b => b.addEventListener("click", () => { CONTENT_KIND = b.dataset.ck; CONTENT_CAT = ""; loadContent(); }));
  const catBar = document.getElementById("admin-content-cats");
  const isConcept = CONTENT_KIND === "concepts";
  catBar.hidden = !isConcept;
  let pool = CONTENT_LIST;
  if (isConcept) {
    const cats = [...new Set([...CONCEPT_CAT_ORDER.filter(c => CONTENT_LIST.some(it => it.category === c)),
      ...CONTENT_LIST.map(it => it.category || "분류 없음")])];
    if (CONTENT_CAT && !cats.includes(CONTENT_CAT)) CONTENT_CAT = "";
    const count = (c) => CONTENT_LIST.filter(it => (it.category || "분류 없음") === c).length;
    catBar.innerHTML = [["", `전체 (${CONTENT_LIST.length})`], ...cats.map(c => [c, `${c} (${count(c)})`])].map(([c, label]) =>
      `<button type="button" role="tab" class="admin-cat-tab ${CONTENT_CAT === c ? "on" : ""}" aria-selected="${CONTENT_CAT === c}" data-cc="${escapeHtml(c)}">${escapeHtml(label)}</button>`).join("");
    catBar.querySelectorAll("[data-cc]").forEach(b => b.addEventListener("click", () => { CONTENT_CAT = b.dataset.cc; renderContent(); }));
    if (CONTENT_CAT) pool = CONTENT_LIST.filter(it => (it.category || "분류 없음") === CONTENT_CAT);
  }
  document.getElementById("admin-content-title").textContent = `${C.name}${isConcept && CONTENT_CAT ? ` · ${CONTENT_CAT}` : ""} (${pool.length}개)`;
  document.getElementById("admin-content-head").innerHTML = `<tr><th>#</th>${C.cols.map(([h]) => `<th>${h}</th>`).join("")}<th>관리</th></tr>`;
  const q = document.getElementById("admin-search").value.trim().toLowerCase();
  const all = pool.filter(it => !q || JSON.stringify(it).toLowerCase().includes(q));
  // 종류 · 분류 · 검색어가 바뀌면 첫 쪽부터
  const key = `${CONTENT_KIND}|${CONTENT_CAT}|${q}`;
  if (key !== contentPageKey) { contentPageKey = key; contentPage = 0; }
  const pages = Math.max(1, Math.ceil(all.length / CONTENT_PER_PAGE));
  contentPage = Math.min(Math.max(0, contentPage), pages - 1);
  const start = contentPage * CONTENT_PER_PAGE;
  const list = all.slice(start, start + CONTENT_PER_PAGE);
  const pager = document.getElementById("admin-content-pager");
  pager.hidden = all.length <= CONTENT_PER_PAGE;
  pager.querySelector(".admin-pager-info").textContent = `${contentPage + 1} / ${pages} 쪽 · 전체 ${all.length}개`;
  pager.querySelector('[data-cpage="-1"]').disabled = contentPage === 0;
  pager.querySelector('[data-cpage="1"]').disabled = contentPage >= pages - 1;
  const rows = document.getElementById("admin-content-rows");
  rows.innerHTML = list.length ? "" : `<tr><td colspan="${C.cols.length + 2}" class="admin-empty">${q ? "조건에 맞는 항목이 없어요." : "아직 항목이 없어요. [새로 추가]로 넣어주세요."}</td></tr>`;
  list.forEach((it, i) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${start + i + 1}</td>${C.cols.map(([, f]) => `<td class="admin-cell-title">${f(it)}</td>`).join("")}
      <td class="admin-actions">
        <button class="btn btn-submit" type="button" data-act="edit">수정</button>
        <button class="btn btn-danger" type="button" data-act="del">삭제</button>
      </td>`;
    tr.querySelector('[data-act="edit"]').addEventListener("click", () => editContent(it));
    tr.querySelector('[data-act="del"]').addEventListener("click", () => deleteContent(it));
    rows.appendChild(tr);
  });
  setStatus(`${C.name} ${CONTENT_LIST.length}개${q ? ` · ${all.length}개 찾음` : ""}`);
}

function contentFieldHtml(f, it) {
  const raw = it ? (f.get ? f.get(it) : it[f.name]) : "";
  const val = escapeHtml(raw === undefined || raw === null ? "" : String(raw));
  const id = `admin-cf-${f.name}`;
  const label = `<label class="form-label" for="${id}">${escapeHtml(f.label)}${f.required ? " *" : ""}</label>`;
  if (f.type === "select") return `${label}<select class="form-input" id="${id}" name="${f.name}">${f.options.map(o =>
    `<option ${String(raw) === o ? "selected" : ""}>${escapeHtml(o)}</option>`).join("")}</select>`;
  if (f.type === "textarea" || f.type === "code") return `${label}<textarea class="form-input ${f.type === "code" ? "admin-code" : ""}" id="${id}" name="${f.name}" rows="${f.type === "code" ? 4 : 3}" ${f.max ? `maxlength="${f.max}"` : ""} spellcheck="false">${val}</textarea>`;
  return `${label}<input class="form-input" id="${id}" name="${f.name}" type="${f.type === "number" ? "number" : "text"}" ${f.type === "number" ? 'min="1" max="6"' : ""} ${f.max ? `maxlength="${f.max}"` : ""} value="${val}" placeholder="${escapeHtml(f.placeholder || "")}">`;
}

async function editContent(it = null) {
  const C = CONTENT[CONTENT_KIND];
  const values = await xpDialog({
    title: `${C.name} ${it ? "수정" : "추가"}`, ok: it ? "저장" : "추가", wide: true,
    // 분류 탭을 보고 있을 때 새로 추가하면 그 분류를 미리 채운다
    html: `<div class="admin-content-form">${C.fields.map(f => contentFieldHtml(f, it || (CONTENT_KIND === "concepts" && CONTENT_CAT ? { category: CONTENT_CAT } : null))).join("")}</div>`,
    onOpen: (form) => {
      form._validate = (v) => {
        const miss = C.fields.find(f => f.required && !String(v[f.name] || "").trim());
        if (miss) return `'${miss.label}'을(를) 적어주세요.`;
        const body = C.toBody(v);
        if (body.options && (body.options.length < 2 || body.options.length > 6)) return "보기는 2~6개여야 해요.";
        if (body.options && !(body.answer >= 0 && body.answer < body.options.length)) return `정답 번호는 1~${body.options.length} 사이여야 해요.`;
        if (body.criteria) {
          const sum = body.criteria.reduce((n, c) => n + c.points, 0);
          if (sum !== 100) return `배점 합이 100이어야 해요 (지금 ${sum}).`;
        }
        return "";
      };
    }
  });
  if (!values) return;
  try {
    const body = C.toBody(values);
    if (it) await api(`/api/admin/content/${CONTENT_KIND}/${encodeURIComponent(it.id)}`, { method: "PUT", body });
    else await api(`/api/admin/content/${CONTENT_KIND}`, { method: "POST", body });
    showToast(`${C.name}을(를) ${it ? "저장" : "추가"}했어요.`, "success");
    loadContent();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function deleteContent(it) {
  const C = CONTENT[CONTENT_KIND];
  const name = it.term || it.target || it.question || it.id;
  const ok = await xpDialog({ title: `${C.name} 삭제`, ok: "삭제", danger: true,
    html: `<p class="admin-dialog-text"><b>${escapeHtml(name)}</b>을(를) 삭제할까요? 되돌릴 수 없어요.</p>` });
  if (!ok) return;
  try {
    await api(`/api/admin/content/${CONTENT_KIND}/${encodeURIComponent(it.id)}`, { method: "DELETE" });
    showToast(`'${escapeHtml(name)}'을(를) 삭제했어요.`, "success");
    loadContent();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

/* ---------------- 작업 기록 ---------------- */
async function loadLog() {
  try {
    const logs = await api("/api/admin/audit-logs");
    const q = document.getElementById("admin-search").value.trim().toLowerCase();
    const list = logs.filter(l => !q || l.target.toLowerCase().includes(q) || l.admin.toLowerCase().includes(q));
    document.getElementById("admin-log-rows").innerHTML = list.length ? list.map(l => `
      <tr><td>${fmtTime(l.at)}</td><td>${escapeHtml(l.admin)}</td>
        <td><span class="admin-act act-${escapeHtml(l.action)}">${escapeHtml(ACTION_LABEL[l.action] || l.action)}</span></td>
        <td>${escapeHtml(l.target)}</td><td>${escapeHtml(l.detail)}</td></tr>`).join("")
      : `<tr><td colspan="5" class="admin-empty">기록이 없어요.</td></tr>`;
    setStatus(`작업 기록 ${logs.length}건`);
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

// 작업 표시줄 시계
function tickClock() {
  const el = document.getElementById("admin-clock");
  if (el) el.textContent = new Date().toLocaleTimeString("ko-KR", { hour: "numeric", minute: "2-digit" });
}
tickClock();
setInterval(tickClock, 20000);
