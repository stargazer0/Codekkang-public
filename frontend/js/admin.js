// js/admin.js - 코드깡 관리자 페이지
// 탭 3개: 학습 통계(대시보드) · 회원 관리(상세 · 이용 정지 · 권한 · 비밀번호 초기화 · 삭제) · 작업 기록
// 백엔드에 관리자 API 가 아직 없어서 지금은 임시 데이터(js/mock/mock-api.js)로 동작한다. 형식은 D:\API_명세서.md 3-7.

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
  reset_password: "비밀번호 초기화", delete: "계정 삭제"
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
          <span class="admin-title-icon" aria-hidden="true">🛠️</span>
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
  if (!getToken()) {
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
  document.getElementById("admin-search").addEventListener("input", () => { if (TAB !== "users") switchTab("users"); renderUsers(); });
  document.querySelectorAll(".admin-tab").forEach(b => b.addEventListener("click", () => switchTab(b.dataset.tab)));
  document.querySelector("#admin-filter-bar button").addEventListener("click", () => { FILTER = null; renderUsers(); });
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
      ["all", "👥", "전체 회원", m.total_users], ["today", "📅", "오늘 활동", m.active_today], ["new", "🌱", "이번 주 가입", m.new_this_week],
      ["stopped", "⛔", "이용 정지", m.suspended], ["low", "🎯", "평균 정답률", `${m.avg_accuracy}%`]
    ].map(([key, icon, label, val]) => `<button type="button" class="admin-stat" data-filter="${key}" title="${escapeHtml(FILTERS[key].label)} 보기">
      <span class="admin-stat-icon" aria-hidden="true">${icon}</span><span>${label}</span><strong>${val}</strong></button>`).join("");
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
  document.querySelectorAll("#admin-wrong-pager [data-page]").forEach(b =>
    b.addEventListener("click", () => renderWrongProblems(wrongPage + Number(b.dataset.page))));
});

/* ---------------- 회원 관리 ---------------- */
// 학습 통계의 요약 칸에서 고른 분류
const dayStr = (offset) => { const d = new Date(); d.setDate(d.getDate() + offset); return d.toISOString().slice(0, 10); };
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
    extra: d.id === ME.id ? null : { label: stop ? "정지 해제" : "⛔ 이용 정지", danger: !stop },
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
        ${stop ? `<div class="admin-stop-box">⛔ <b>${stop.until ? `${escapeHtml(stop.until)}까지 정지` : "무기한 정지"}</b> · 사유: ${escapeHtml(stop.reason)}<br><small>${escapeHtml(stop.by)} · ${fmtTime(stop.at)}</small></div>` : ""}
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
