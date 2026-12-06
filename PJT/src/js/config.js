// src/js/config.js - 프론트엔드 실행 설정
//
// USE_MOCK     true  : 백엔드 없이 임시 값(js/mock/mock-data.js)으로 동작
//              false : API_BASE_URL 의 실제 백엔드(FastAPI)를 호출
// API_BASE_URL 백엔드 주소. "" 이면 같은 주소(개발 서버 프록시)로 요청한다.
//              예) "http://127.0.0.1:8000"  (이 경우 백엔드에서 CORS 허용 필요)
// MOCK_LOG     true 면 mock 요청/응답을 브라우저 콘솔에 출력
//
// 주소창에 ?mock=0 / ?mock=1 을 붙이면 이 브라우저에서만 설정을 덮어쓴다 (localStorage 저장).
window.APP_CONFIG = {
  USE_MOCK: true,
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
