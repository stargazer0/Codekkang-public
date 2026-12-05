// src/js/api-client.js - API 요청 공통 함수 (app.js · admin.js 가 사용)
// APP_CONFIG.USE_MOCK 이면 MockApi(가짜 응답), 아니면 실제 백엔드로 fetch 한다.
// 반환: { ok, status, data }  - 인증 헤더(Bearer 토큰)는 호출하는 쪽에서 넘긴다.
async function requestApi(path, { method = "GET", body, token } = {}) {
  const cfg = window.APP_CONFIG || {};
  if (cfg.USE_MOCK && window.MockApi) {
    const res = await window.MockApi.request(path, { method, body });
    return { ok: res.status < 400, status: res.status, data: res.data };
  }
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch((cfg.API_BASE_URL || "") + path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined
  });
  let data = null;
  try { data = await res.json(); } catch (e) { /* 응답 본문 없음 */ }
  return { ok: res.ok, status: res.status, data };
}
