// src/js/api-client.js - API 요청 공통 함수 (app.js · admin.js 가 사용)
// 반환: { ok, status, data }  - 인증 헤더(Bearer 토큰)는 호출하는 쪽에서 넘긴다.
//
// 요청 순서 (config.js)
//   USE_MOCK = true                 : 모든 API 를 임시 값(MockApi)으로
//   USE_MOCK = false
//     1) 백엔드에 연결한 API         : BackendApi (js/backend-api.js) → 실제 FastAPI
//     2) 백엔드에 아직 없는 API      : MOCK_MISSING_API = true 면 임시 값(MockApi), false 면 그대로 서버로 요청
//        빠진 API 목록은 D:\REQUIRE_API.md
async function requestApi(path, { method = "GET", body, token } = {}) {
  const cfg = window.APP_CONFIG || {};
  if (!cfg.USE_MOCK && window.BackendApi && BackendApi.handles(method, path, body)) {
    const res = await BackendApi.request(path, { method, body });
    return { ok: res.status < 400, status: res.status, data: res.data };
  }
  if ((cfg.USE_MOCK || cfg.MOCK_MISSING_API) && window.MockApi) {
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
