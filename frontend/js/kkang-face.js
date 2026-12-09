// js/kkang-face.js - 문제를 풀면 깡교수님 표정이 바뀐다 (타자 연습 프로그램의 캐릭터처럼)
//   맞힘 → 기쁨 (3번 연속이면 놀람) · 아깝게 틀림 → 아쉬움 · 틀림 → 걱정 (3번 연속이면 격려)
// 창 위 오른쪽 아래에 잠깐 얼굴 + 한마디가 뜨고, 바탕화면 깡교수님 얼굴도 같이 바뀐다.
// app.js 의 api() 가 보내는 'kkang:api' 이벤트(요청 경로 · 보낸 값 · 받은 값)를 듣는다. 서버 호출은 하지 않는다.
(() => {
  const FACES = { idle: "bot", good: "bot_celebrate", wow: "bot_wow", close: "bot_close", wrong: "bot_worried", again: "bot_encourage", dizzy: "bot_dizzy" };
  const LINES = {
    good: ["정답! 잘했어요 👏", "좋아요! 그 감각 그대로 ✨", "맞았어요! 😎"],
    wow: ["연속 정답! 완전히 감 잡았네요 🔥", "와, 계속 맞히고 있어요! 🤩"],
    comeback: ["방금 틀린 걸 이겨냈어요! 💪"],
    close: ["아깝다! 거의 다 왔어요 😣", "한 끗 차이예요! 조금만 고치면 돼요"],
    wrong: ["아쉬워요! 다시 한번 봐요", "괜찮아요, 천천히 다시 해봐요"],
    again: ["힘내요! 개념부터 다시 보면 쉬워져요 💪"],
    dizzy: ["어, 어지러워요… 🌀", "빙글빙글~ 그만 돌려요 😵", "세상이 돌아요… 🌀"]
  };
  const HOLD = { good: 2600, wow: 3200, close: 3800, wrong: 3800, again: 4200, dizzy: 2800 };
  const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
  let mood = "idle";        // 지금 표정 (idle 일 때만 눈동자가 마우스를 따라간다)
  let look = "bot";         // 지금 보고 있는 방향의 얼굴
  let rightStreak = 0;
  let wrongStreak = 0;
  let timer = null;
  let el = null;

  function draw(svg, face) {
    svg.dataset.px = face;
    if (window.CcleCcleUI) CcleCcleUI.drawPixels(svg, face);
  }

  function ensureEl() {
    if (el) return el;
    el = document.createElement("div");
    el.className = "kkang-react";
    el.setAttribute("role", "status");
    el.setAttribute("aria-live", "polite");
    el.hidden = true;
    el.innerHTML = `<svg class="kkang-react-face" width="64" height="64" aria-hidden="true"></svg><p class="kkang-react-text"></p>`;
    el.addEventListener("click", () => hide());
    document.body.appendChild(el);
    return el;
  }

  function hide() {
    clearTimeout(timer);
    mood = "idle";
    if (el) el.hidden = true;
    const bot = document.querySelector("#desk-coach-bot svg");
    if (bot) draw(bot, look);
    const coach = document.getElementById("desk-coach");
    if (coach) coach.classList.remove("mood-good", "mood-wrong", "mood-close", "dizzy");
  }

  // mood: good · wow · close · wrong · again · dizzy
  function react(m, text) {
    mood = m;
    const face = FACES[m] || FACES.idle;
    const box = ensureEl();
    draw(box.querySelector(".kkang-react-face"), face);
    box.querySelector(".kkang-react-text").textContent = text || pick(LINES[m] || LINES.good);
    box.className = `kkang-react mood-${m === "wow" ? "good" : m === "again" ? "wrong" : m}`;
    box.hidden = false;
    void box.offsetWidth;   // 애니메이션 다시 시작
    // 바탕화면 깡교수님도 같은 표정
    const bot = document.querySelector("#desk-coach-bot svg");
    if (bot) draw(bot, face);
    const coach = document.getElementById("desk-coach");
    if (coach) {
      coach.classList.remove("mood-good", "mood-wrong", "mood-close", "dizzy");
      void coach.offsetWidth;
      coach.classList.add(m === "good" || m === "wow" ? "mood-good" : m === "close" ? "mood-close" : m === "dizzy" ? "dizzy" : "mood-wrong");
    }
    clearTimeout(timer);
    timer = setTimeout(hide, HOLD[m] || 3000);
  }

  function right() {
    const comeback = wrongStreak > 0;
    rightStreak += 1;
    wrongStreak = 0;
    if (rightStreak >= 3) react("wow");
    else react("good", comeback ? pick(LINES.comeback) : null);
  }
  function wrong(isClose) {
    rightStreak = 0;
    wrongStreak += 1;
    if (isClose) react("close");
    else react(wrongStreak >= 3 ? "again" : "wrong");
  }
  // 점수 비율로 판단: 통과 → 맞힘, 80% 이상이거나 하나만 틀림 → 아깝게 틀림
  function byScore(passed, got, total) {
    if (passed) return right();
    const close = total > 1 && got > 0 && (got >= total - 1 || got / total >= 0.8);
    wrong(close);
  }

  window.addEventListener("kkang:api", (e) => {
    const { path = "", method, body = {}, data } = e.detail || {};
    if (method !== "POST" || !data || typeof data !== "object") return;
    const p = decodeURIComponent(path.split("?")[0]);
    if (p === "/api/quiz/check" || p === "/api/daily/answer" || /^\/api\/projects\/bk:[^/]+\/quiz$/.test(p)) {
      if (typeof data.correct === "boolean") (data.correct ? right() : wrong(false));
    } else if (/^\/api\/tasks\/[^/]+\/submit$/.test(p)) {
      byScore(!!data.passed, data.passed_count || 0, data.total || 0);
    } else if (/^\/api\/design\/[^/]+\/grade$/.test(p)) {
      byScore(!!data.passed, data.score || 0, data.total || 0);
    } else if (/^\/api\/projects\/[^/]+\/explain$/.test(p) && typeof data.score === "number" && "passed" in data) {
      if (data.passed) right(); else wrong(data.score >= 50);
    } else if (p === "/api/speech/evaluate" && typeof data.score === "number") {
      if (data.score >= 75) right(); else wrong(data.score >= 55);
    } else if (p === "/api/recommendations/level-check" && typeof data.passed === "number") {
      byScore(!!data.qualified, data.passed, data.total || 0);
    } else if (/^\/api\/vocab\/[^/]+\/review$/.test(p)) {
      // 단어 카드는 스스로 고르는 것이라 짧게만: 알았어요 → 기쁨, 몰라요 → 격려
      if (body.known) react("good", "외웠어요! 👍"); else react("again", "괜찮아요, 다음에 또 나와요");
    }
  });

  /* ---- 눈동자가 마우스 포인터를 따라간다 (바탕화면 깡교수님, 평소 표정일 때만) ---- */
  let lookFrame = 0;
  let lastXY = null;
  function updateLook() {
    lookFrame = 0;
    const svg = document.querySelector("#desk-coach-bot svg");
    if (!svg || !lastXY || !svg.getBoundingClientRect().width) return;
    const r = svg.getBoundingClientRect();
    const dx = lastXY[0] - (r.left + r.width / 2);
    const dy = lastXY[1] - (r.top + r.height * 0.55);
    const next = Math.hypot(dx, dy) < 24 ? "bot" : `bot_look_${dy < 0 ? "t" : "b"}${dx < 0 ? "l" : "r"}`;
    if (next === look) return;
    look = next;
    if (mood === "idle") draw(svg, look);
  }
  document.addEventListener("pointermove", (e) => {
    lastXY = [e.clientX, e.clientY];
    if (!lookFrame) lookFrame = requestAnimationFrame(updateLook);
  }, { passive: true });

  /* ---- 끌면서 빙글빙글 돌리면 어지러워한다 ----
     움직이는 방향이 한쪽으로 계속 꺾인 양(각도 합)이 한 바퀴 반을 넘으면 어지러움 */
  function watchSpin() {
    const handle = document.getElementById("desk-coach-bot");
    if (!handle) return;
    let spin = null;
    handle.addEventListener("pointerdown", (e) => { spin = { x: e.clientX, y: e.clientY, dir: null, turn: 0 }; });
    handle.addEventListener("pointermove", (e) => {
      if (!spin || mood === "dizzy") return;
      const vx = e.clientX - spin.x, vy = e.clientY - spin.y;
      if (Math.hypot(vx, vy) < 6) return;
      const dir = Math.atan2(vy, vx);
      if (spin.dir !== null) {
        let d = dir - spin.dir;
        if (d > Math.PI) d -= 2 * Math.PI;
        if (d < -Math.PI) d += 2 * Math.PI;
        spin.turn += d;
      }
      spin.dir = dir;
      spin.x = e.clientX;
      spin.y = e.clientY;
      if (Math.abs(spin.turn) > Math.PI * 3) { spin.turn = 0; react("dizzy"); }
    });
    const end = () => { spin = null; };
    handle.addEventListener("pointerup", end);
    handle.addEventListener("pointercancel", end);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", watchSpin);
  else watchSpin();

  window.KkangFace = { react, right, wrong };
})();
