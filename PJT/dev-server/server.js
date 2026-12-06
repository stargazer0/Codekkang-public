// dev-server/server.js - 프론트엔드 개발용 로컬 서버 (의존성 없음, Node 18+)
// ※ 이 폴더는 .gitignore 로 GitHub 에 올라가지 않는다.
//
// 실행:  node dev-server/server.js
//   - src/ 폴더를 http://127.0.0.1:5173 으로 서비스한다.
//   - 환경변수 BACKEND_URL 을 주면 /api/* 요청을 그 백엔드로 넘긴다 (프록시, CORS 불필요).
//       PowerShell:  $env:BACKEND_URL="http://127.0.0.1:8000"; node dev-server/server.js
//     이때 src/js/config.js 의 USE_MOCK 을 false 로 (또는 주소에 ?mock=0) 바꿔야 실제 API 를 쓴다.
//   - PORT 환경변수로 포트 변경 가능 (기본 5173)

const http = require("http");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "src");
const PORT = Number(process.env.PORT) || 5173;
const HOST = process.env.HOST || "127.0.0.1";
const BACKEND_URL = (process.env.BACKEND_URL || "").replace(/\/$/, "");

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".gif": "image/gif",
  ".webp": "image/webp",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2"
};

function proxy(req, res) {
  const target = new URL(req.url, BACKEND_URL);
  const upstream = http.request(target, { method: req.method, headers: { ...req.headers, host: target.host } }, (up) => {
    res.writeHead(up.statusCode || 502, up.headers);
    up.pipe(res);
  });
  upstream.on("error", (err) => {
    res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ detail: `백엔드(${BACKEND_URL})에 연결할 수 없어요: ${err.message}` }));
  });
  req.pipe(upstream);
}

function serveStatic(req, res) {
  let pathname;
  try { pathname = decodeURIComponent(new URL(req.url, "http://x").pathname); } catch (e) { pathname = "/"; }
  let file = path.join(ROOT, pathname);
  if (!file.startsWith(ROOT)) { res.writeHead(403); return res.end("Forbidden"); }
  if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
  if (pathname === "/admin") file = path.join(ROOT, "admin.html");

  fs.readFile(file, (err, buf) => {
    if (err) {
      res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
      return res.end("404 Not Found: " + pathname);
    }
    res.writeHead(200, {
      "Content-Type": TYPES[path.extname(file).toLowerCase()] || "application/octet-stream",
      "Cache-Control": "no-store"   // 수정한 파일이 바로 보이도록
    });
    res.end(buf);
  });
}

http.createServer((req, res) => {
  if (BACKEND_URL && (req.url.startsWith("/api/") || req.url.startsWith("/uploads/"))) return proxy(req, res);
  serveStatic(req, res);
}).listen(PORT, HOST, () => {
  console.log(`\n  코드깡 프론트엔드 개발 서버`);
  console.log(`  ▶ http://${HOST}:${PORT}/`);
  console.log(`  ▶ 관리자: http://${HOST}:${PORT}/admin.html`);
  console.log(BACKEND_URL ? `  /api → ${BACKEND_URL} (프록시)` : `  백엔드 없음 → config.js USE_MOCK=true 로 임시 값 사용`);
  console.log(`  종료: Ctrl+C\n`);
});
