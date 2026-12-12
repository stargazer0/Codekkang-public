// src/js/config.js - 프론트엔드 실행 설정
//
// USE_MOCK     true  : 백엔드 없이 모든 API 를 임시 값(js/mock/mock-data.js)으로 동작
//              false : 백엔드에 연결한 API(js/backend-api.js)는 실제 FastAPI 로 요청
// MOCK_MISSING_API  USE_MOCK = false 일 때 백엔드에 아직 없는 API 를 임시 값으로 처리 (D:\REQUIRE_API.md)
// API_BASE_URL 백엔드 주소. "" 이면 같은 주소(FastAPI 가 프론트와 API 를 함께 제공)로 요청한다.
//              다른 주소를 넣으면 백엔드에서 CORS 허용이 필요하다 (backend-api.js 로 연결한 API 는 항상 같은 주소로 요청)
// MOCK_LOG     true 면 mock 요청/응답을 브라우저 콘솔에 출력
//
// 주소창에 ?mock=0 / ?mock=1 을 붙이면 이 브라우저에서만 설정을 덮어쓴다 (localStorage 저장).
window.APP_CONFIG = {
  USE_MOCK: false,
  MOCK_MISSING_API: false,
  API_BASE_URL: "",
  MOCK_LOG: false
};

(function () {
  try {
    const q = new URLSearchParams(location.search).get("mock");
    if (q === "0" || q === "1") localStorage.setItem("app_use_mock", q);
    const saved = localStorage.getItem("app_use_mock");
    if (saved === "0" || saved === "1") window.APP_CONFIG.USE_MOCK = saved === "1";
  } catch (e) { /* 저장소 차단 환경 */ }
})();
