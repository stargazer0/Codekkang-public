// static/js/admin.js - CcleCcle 관리자 페이지

const TOKEN_KEY = "pystep_token";
let USERS = [];
let ME = null;

function getToken() {
  try { return localStorage.getItem(TOKEN_KEY); } catch (e) { return null; }
}

async function api(path, { method = "GET", body } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  let data = null;
  try { data = await res.json(); } catch (e) { /* no body */ }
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

document.addEventListener("DOMContentLoaded", async () => {
  if (location.protocol === "file:") {
    blocked("서버를 켠 뒤 http://127.0.0.1:8000/admin.html 로 접속해주세요.");
    return;
  }
  if (!getToken()) {
    blocked("먼저 학습 화면에서 관리자 계정으로 로그인해주세요.");
    return;
  }
  try {
    ME = await api("/api/user/me");
  } catch (err) {
    blocked("로그인이 만료되었어요. 학습 화면에서 다시 로그인해주세요.");
    return;
  }
  if (!ME.is_admin) {
    blocked(`${ME.nickname}님은 관리자가 아니에요. 관리자 지정은 서버 PC에서 'python manage.py make-admin 아이디' 명령으로 할 수 있어요.`);
    return;
  }

  document.getElementById("admin-me").textContent = `관리자: ${ME.nickname} (${ME.username})`;
  document.getElementById("admin-panel").style.display = "block";
  document.getElementById("admin-refresh").addEventListener("click", loadUsers);
  document.getElementById("admin-search").addEventListener("input", renderUsers);
  loadUsers();
});

async function loadUsers() {
  try {
    USERS = await api("/api/admin/users");
    renderUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

function renderUsers() {
  const q = document.getElementById("admin-search").value.trim().toLowerCase();
  const rows = document.getElementById("admin-user-rows");
  const list = USERS.filter(u => !q || u.username.toLowerCase().includes(q) || u.nickname.toLowerCase().includes(q));

  const today = new Date().toISOString().slice(0, 10);
  document.getElementById("admin-summary").innerHTML = `
    <div class="admin-stat"><span>전체 회원</span><strong>${USERS.length}</strong></div>
    <div class="admin-stat"><span>오늘 활동</span><strong>${USERS.filter(u => u.last_active_date === today).length}</strong></div>
    <div class="admin-stat"><span>관리자</span><strong>${USERS.filter(u => u.is_admin).length}</strong></div>
  `;

  rows.innerHTML = "";
  if (list.length === 0) {
    rows.innerHTML = `<tr><td colspan="10" class="admin-empty">검색 결과가 없어요.</td></tr>`;
    return;
  }
  list.forEach(u => {
    const isMe = u.id === ME.id;
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${u.id}</td>
      <td>${escapeHtml(u.username)}${u.is_admin ? ' <span class="admin-tag">관리자</span>' : ""}${u.no_password ? ' <span class="admin-tag warn" title="아직 비밀번호를 설정하지 않은 예전 계정">비번 없음</span>' : ""}</td>
      <td>${escapeHtml(u.nickname)}${isMe ? " (나)" : ""}</td>
      <td>Lv.${u.level} / ${u.exp}</td>
      <td>${u.coins}</td>
      <td>${u.solved}</td>
      <td>${u.game_clears}</td>
      <td>${escapeHtml((u.created_at || "").slice(0, 10))}</td>
      <td>${escapeHtml(u.last_active_date || "-")}</td>
      <td class="admin-actions">
        <button class="btn btn-secondary" data-act="reset" type="button">비번 초기화</button>
        <button class="btn btn-secondary" data-act="admin" type="button" ${isMe ? "disabled" : ""}>${u.is_admin ? "관리자 해제" : "관리자 지정"}</button>
        <button class="btn btn-danger" data-act="delete" type="button" ${isMe ? "disabled title='자기 자신은 삭제할 수 없어요'" : ""}>삭제</button>
      </td>
    `;
    tr.querySelector('[data-act="reset"]').addEventListener("click", () => resetPassword(u));
    tr.querySelector('[data-act="admin"]').addEventListener("click", () => toggleAdmin(u));
    tr.querySelector('[data-act="delete"]').addEventListener("click", () => deleteUser(u));
    rows.appendChild(tr);
  });
}

async function deleteUser(u) {
  const typed = prompt(`정말 '${u.nickname}' (아이디: ${u.username}) 계정을 삭제할까요?\n학습 기록·오답노트·아이템이 모두 지워지고 되돌릴 수 없어요.\n\n확인하려면 아이디를 그대로 입력하세요.`);
  if (typed === null) return;
  if (typed.trim() !== u.username) {
    showToast("아이디가 일치하지 않아 삭제를 취소했어요.", "error");
    return;
  }
  try {
    await api(`/api/admin/users/${u.id}`, { method: "DELETE" });
    showToast(`'${escapeHtml(u.nickname)}' 계정을 삭제했어요.`, "success");
    loadUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function toggleAdmin(u) {
  if (!confirm(`'${u.nickname}'을(를) ${u.is_admin ? "관리자에서 해제" : "관리자로 지정"}할까요?`)) return;
  try {
    await api(`/api/admin/users/${u.id}/admin`, { method: "POST", body: { is_admin: !u.is_admin } });
    loadUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}

async function resetPassword(u) {
  if (!confirm(`'${u.nickname}'의 비밀번호를 임시 비밀번호로 초기화할까요?\n해당 사용자는 모든 기기에서 로그아웃돼요.`)) return;
  try {
    const res = await api(`/api/admin/users/${u.id}/reset-password`, { method: "POST" });
    showToast(`임시 비밀번호: <strong class="mono">${escapeHtml(res.temp_password)}</strong><br>사용자에게 전달한 뒤 프로필에서 바꾸도록 안내해주세요.`, "info", 15000);
    loadUsers();
  } catch (err) {
    showToast(escapeHtml(err.message), "error");
  }
}
