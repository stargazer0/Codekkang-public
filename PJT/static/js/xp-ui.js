// static/js/xp-ui.js - CcleCcle XP 바탕화면 UI 레이어
// 바탕화면 · 여러 개 동시에 띄우는 창 · 위젯 · 커서 훈수 말풍선 · 픽셀 아트 · 정답/오답 이펙트
// · 코드 화면 밝게/어둡게 · 오답 줄 하이라이트 말풍선
// app.js보다 먼저 로드되어 window.CcleCcleUI 로 기능을 제공한다. (app.js의 기능 로직은 그대로)
(function () {
  "use strict";

  // 바탕화면이 '오늘의 학습'을 대신하므로, 접속할 때 자동으로 뜨던 오늘의 학습 팝업은 끈다 (시작 버튼으로는 열 수 있음)
  try { localStorage.setItem("pystep_daily_dashboard_date", new Date().toISOString().slice(0, 10)); } catch (e) { /* 무시 */ }

  /* --------------------------------------------------------
     1. 픽셀 아트 (문자 하나 = 픽셀 하나, PAL의 색으로 칠함)
     -------------------------------------------------------- */
  const PAL = {
    k: "#1d2433", b: "#245edb", B: "#7fb2ff", y: "#ffd23f", g: "#3c9a2e", G: "#7dd35f",
    w: "#ffffff", r: "#d9452b", o: "#f08a1c", t: "#c9a26b", n: "#8a5a2b", p: "#ff9fb2", s: "#c8d3e6"
  };
  const BOT_TOP = ["....kkkk....", "....kyyk....", ".....kk.....", "..kkkkkkkk..", ".kbbbbbbbbk."];
  const BOT_BOTTOM = [".kbbbbbbbbk.", "..kkkkkkkk..", "...kg..gk..."];
  const ART = {
    // AI 코치 씨(C) / 씨봇: 기본 · 생각 · 기쁨 · 격려
    bot: BOT_TOP.concat([".kbwwbbwwbk.", ".kbwkbbwkbk.", ".kbbbbbbbbk.", ".kbbyyyybbk."], BOT_BOTTOM),
    bot_thinking: BOT_TOP.concat([".kbwwbbwwbk.", ".kbkwbbkwbk.", ".kbbbbbbbbk.", ".kbbbyybbbk."], BOT_BOTTOM),
    bot_celebrate: BOT_TOP.concat([".kbkbbbbkbk.", ".kkbkbbkbkk.", ".kpbbbbbbpk.", ".kbykkkkybk."], BOT_BOTTOM),
    bot_encourage: BOT_TOP.concat([".kbwwbbwwbk.", ".kbwkbbwkbk.", ".kpbbbbbbpk.", ".kbbkyykbbk."], BOT_BOTTOM),
    star: ["....yy....", "....yy....", "...yyyy...", "yyyyyyyyyy", ".yyyyyyyy.", "..yyyyyy..", "..yyyyyy..", ".yyy..yyy.", ".yy....yy.", "y........y"],
    // 바탕화면 아이콘
    book: ["............", ".kkkkkkkkkk.", ".kbbbbkwwwk.", ".kbBBbkwkwk.", ".kbbbbkwwwk.", ".kbBBbkwkwk.", ".kbbbbkwwwk.", ".kbbbbkwwwk.", ".kyyyykwwwk.", ".kkkkkkkkkk.", "............", "............"],
    note: ["............", "..kkkkkkk...", "..kwwwwwkk..", "..kwkkkwwk..", "..kwwwwwwk..", "..kwkkkkwk..", "..kwwwwwwk..", "..kwrrwwwk..", "..kwrrkkwk..", "..kwwwwwwk..", "..kkkkkkkk..", "............"],
    game: ["............", "............", "..kkkkkkkk..", ".kggggggggk.", "kggkgggyyggk", "kgkkkggggyyk", "kggkgggyyggk", ".kggggggggk.", ".kgk....kgk.", "..k......k..", "............", "............"],
    house: ["............", ".....kk.....", "....krrk....", "...krrrrk...", "..krrrrrrk..", ".kkkkkkkkkk.", "..kyykkttk..", "..kyykkttk..", "..kkkkknnk..", "..kttttnnk..", "..kkkkkkkk..", "............"],
    lab: ["............", "....kkkk....", ".....kk.....", ".....kk.....", ".....kk.....", "....kwwk....", "...kwwwwk...", "..kwwwwwwk..", "..kGGyGGGk..", ".kGGGGGyGGk.", ".kkkkkkkkkk.", "............"],
    cloud: ["....wwww........", "..wwwwwwww..ww..", ".wwwwwwwwwwwwww.", "wwwwwwwwwwwwwwww", ".ssssssssssssss."]
  };

  function drawPixels(svg, name) {
    const rows = ART[name];
    if (!rows) return;
    svg.setAttribute("viewBox", `0 0 ${rows[0].length} ${rows.length}`);
    svg.setAttribute("shape-rendering", "crispEdges");
    let s = "";
    rows.forEach((row, y) => {
      for (let x = 0; x < row.length; x++) {
        const c = PAL[row[x]];
        if (c) s += `<rect x="${x}" y="${y}" width="1" height="1" fill="${c}"/>`;
      }
    });
    svg.innerHTML = s;
    svg.dataset.drawn = name;
  }

  function drawAllPixels(root) {
    (root || document).querySelectorAll("svg[data-px]").forEach(el => {
      if (el.dataset.drawn !== el.dataset.px) drawPixels(el, el.dataset.px);
    });
  }

  // 코치 표정: app.js가 wrapper에 state-xxx 클래스를 바꾸면 그림도 바꾼다
  function watchCoachMood() {
    const wrap = document.getElementById("coach-avatar-character");
    const svg = wrap && wrap.querySelector("svg[data-px]");
    if (!svg) return;
    const sync = () => {
      const m = (wrap.className.match(/state-(\w+)/) || [])[1];
      svg.dataset.px = ART["bot_" + m] ? "bot_" + m : "bot";
      drawPixels(svg, svg.dataset.px);
    };
    new MutationObserver(sync).observe(wrap, { attributes: true, attributeFilter: ["class"] });
    sync();
  }

  /* --------------------------------------------------------
     2. 정답 / 오답 픽셀 이펙트
     -------------------------------------------------------- */
  const reduceMotion = () => window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  let fxLayer = null;
  function layer() {
    if (!fxLayer) {
      fxLayer = document.createElement("div");
      fxLayer.className = "fx-layer";
      fxLayer.setAttribute("aria-hidden", "true");
      document.body.appendChild(fxLayer);
    }
    return fxLayer;
  }
  function centerOf(el) {
    const r = (el || document.body).getBoundingClientRect();
    return [r.left + r.width / 2, r.top + Math.min(r.height / 2, 220)];
  }
  function burst(x, y, colors, count) {
    if (reduceMotion()) return;
    for (let i = 0; i < count; i++) {
      const p = document.createElement("div");
      p.className = "fx-spark";
      p.style.left = `${x}px`;
      p.style.top = `${y}px`;
      p.style.background = colors[i % colors.length];
      layer().appendChild(p);
      const ang = Math.random() * Math.PI * 2;
      const dist = 60 + Math.random() * 120;
      // 4px 격자로 움직여서 픽셀 느낌 유지
      const dx = Math.round(Math.cos(ang) * dist / 4) * 4;
      const dy = Math.round(Math.sin(ang) * dist / 4) * 4;
      p.animate([
        { transform: "translate(0,0)", opacity: 1 },
        { transform: `translate(${dx}px, ${dy - 32}px)`, opacity: 1, offset: 0.7 },
        { transform: `translate(${dx}px, ${dy + 24}px)`, opacity: 0 }
      ], { duration: 950, easing: "steps(10)" }).onfinish = () => p.remove();
    }
  }
  function popup(kind, title, sub, x, y, ms) {
    const el = document.createElement("div");
    el.className = `fx-pop fx-pop-${kind}`;
    el.innerHTML = `<span class="fx-pop-title"></span>${sub ? '<small></small>' : ""}`;
    el.querySelector(".fx-pop-title").textContent = title;
    if (sub) el.querySelector("small").textContent = sub;
    el.style.left = `${Math.max(120, Math.min(window.innerWidth - 120, x))}px`;
    el.style.top = `${Math.max(70, y)}px`;
    layer().appendChild(el);
    const frames = reduceMotion()
      ? [{ opacity: 1 }, { opacity: 0 }]
      : [
        { transform: "translate(-50%,-50%) scale(.4)" },
        { transform: "translate(-50%,-50%) scale(1.15)", offset: 0.25 },
        { transform: "translate(-50%,-50%) scale(1)", offset: 0.4 },
        { transform: "translate(-50%,-65%) scale(1)", opacity: 0 }
      ];
    el.animate(frames, { duration: ms, easing: "steps(12)" }).onfinish = () => el.remove();
  }
  function shake(el) {
    if (!el || reduceMotion()) return;
    el.classList.remove("fx-shake");
    void el.offsetWidth;
    el.classList.add("fx-shake");
    setTimeout(() => el.classList.remove("fx-shake"), 450);
  }
  function floatText(text, el) {
    const target = el || document.getElementById("w-exp-fill") || document.body;
    const r = target.getBoundingClientRect();
    const f = document.createElement("div");
    f.className = "fx-float";
    f.textContent = text;
    f.style.left = `${r.left}px`;
    f.style.top = `${r.top}px`;
    layer().appendChild(f);
    f.animate([{ transform: "translateY(0)", opacity: 1 }, { transform: "translateY(-40px)", opacity: 0 }],
      { duration: 1300, easing: "steps(9)" }).onfinish = () => f.remove();
  }

  const fx = {
    // 정답: 노랑·초록·파랑 픽셀 폭죽 + CLEAR! 배지
    good(el, sub, title) {
      const [x, y] = centerOf(el);
      burst(x, y, ["#ffd23f", "#3c9a2e", "#7dd35f", "#245edb", "#ffffff"], 36);
      popup("good", title || "CLEAR!", sub || "정답이에요!", x, y, 1700);
    },
    // 작은 성공 (버그 줄 찾기, 예측 퀴즈 등)
    nice(el, sub) {
      const [x, y] = centerOf(el);
      burst(x, y, ["#ffd23f", "#7dd35f", "#245edb"], 16);
      popup("good", "NICE!", sub || "", x, y, 1200);
    },
    // 오답: 창 흔들기 + TRY AGAIN
    bad(el, sub) {
      shake(el);
      const [x, y] = centerOf(el);
      burst(x, y, ["#ffd23f", "#d9452b", "#1d2433"], 12);
      popup("bad", "TRY AGAIN", sub || "", x, y, 1400);
    },
    floatText
  };

  /* --------------------------------------------------------
     3. 코드 화면 밝게 / 어둡게 (모든 코드 편집기·코드 보기에 적용)
     -------------------------------------------------------- */
  const THEME_KEY = "cstep_editor_theme";
  function getEditorTheme() {
    try { return localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light"; } catch (e) { return "light"; }
  }
  function setEditorTheme(mode) {
    document.body.dataset.editor = mode;
    try { localStorage.setItem(THEME_KEY, mode); } catch (e) { /* 저장 못 해도 화면은 바뀜 */ }
    document.querySelectorAll("[data-editor-mode]").forEach(btn => {
      btn.setAttribute("aria-pressed", String(btn.dataset.editorMode === mode));
    });
    document.querySelectorAll(".err-layer").forEach(l => l._reposition && l._reposition());
  }
  function setupThemeToggles() {
    document.querySelectorAll("[data-editor-mode]").forEach(btn => {
      btn.addEventListener("click", () => setEditorTheme(btn.dataset.editorMode));
    });
    setEditorTheme(getEditorTheme());
  }

  /* --------------------------------------------------------
     4. 오답 줄 하이라이트 + 옆 말풍선
     -------------------------------------------------------- */
  const measureCanvas = document.createElement("canvas");
  function textWidth(text, font) {
    const ctx = measureCanvas.getContext("2d");
    ctx.font = font;
    return ctx.measureText(text.replace(/\t/g, "    ")).width;
  }

  function clearError(textarea) {
    const container = textarea && textarea.closest(".editor-container");
    if (!container) return;
    container.querySelectorAll(".err-layer").forEach(l => {
      if (l._cleanup) l._cleanup();
      l.remove();
    });
    container.classList.remove("has-error");
  }

  function markError(textarea, line, title, message) {
    if (!textarea) return;
    clearError(textarea);
    const lineNo = Number(line);
    const container = textarea.closest(".editor-container");
    if (!container || !lineNo) return;

    const layerEl = document.createElement("div");
    layerEl.className = "err-layer";
    layerEl.innerHTML = `
      <div class="err-band"><span class="err-band-num"></span></div>
      <div class="err-bubble" role="alert">
        <button class="err-bubble-close" type="button" aria-label="설명 닫기">×</button>
        <div class="err-bubble-head"><span class="err-dot"></span><span class="err-bubble-title"></span></div>
        <div class="err-bubble-body"></div>
      </div>`;
    layerEl.querySelector(".err-band-num").textContent = lineNo;
    layerEl.querySelector(".err-bubble-title").textContent = `${lineNo}번째 줄 · ${title || "문법 오류"}`;
    layerEl.querySelector(".err-bubble-body").textContent = message || "";
    container.appendChild(layerEl);
    container.classList.add("has-error");

    const band = layerEl.querySelector(".err-band");
    const bubble = layerEl.querySelector(".err-bubble");

    function reposition() {
      const cs = getComputedStyle(textarea);
      const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.5;
      const padTop = parseFloat(cs.paddingTop) || 0;
      const padLeft = parseFloat(cs.paddingLeft) || 0;
      const top = textarea.offsetTop + padTop + (lineNo - 1) * lh - textarea.scrollTop;
      band.style.top = `${top}px`;
      band.style.height = `${lh}px`;
      const visible = top + lh > textarea.offsetTop && top < textarea.offsetTop + textarea.clientHeight;
      layerEl.style.visibility = visible ? "visible" : "hidden";

      const lineText = textarea.value.split("\n")[lineNo - 1] || "";
      const textEnd = textarea.offsetLeft + padLeft + textWidth(lineText, cs.font) - textarea.scrollLeft;
      const bubbleW = Math.min(300, container.clientWidth - 40);
      bubble.style.width = `${bubbleW}px`;
      let left = textEnd + 22;
      // 줄 오른쪽에 자리가 없으면 줄 아래에 띄운다
      if (left + bubbleW > container.clientWidth - 8) {
        bubble.classList.add("below");
        left = Math.max(textarea.offsetLeft + 12, Math.min(textEnd - 40, container.clientWidth - bubbleW - 8));
        bubble.style.top = `${top + lh + 8}px`;
      } else {
        bubble.classList.remove("below");
        bubble.style.top = `${top - 6}px`;
      }
      bubble.style.left = `${left}px`;
    }

    const onScroll = () => reposition();
    const onInput = () => clearError(textarea);
    textarea.addEventListener("scroll", onScroll);
    textarea.addEventListener("input", onInput, { once: true });
    window.addEventListener("resize", onScroll);
    // 창 크기를 바꾸면 말풍선 위치도 다시 맞춘다
    const ro = window.ResizeObserver ? new ResizeObserver(onScroll) : null;
    if (ro) ro.observe(container);
    layerEl.querySelector(".err-bubble-close").addEventListener("click", () => bubble.remove());
    layerEl._reposition = reposition;
    layerEl._cleanup = () => {
      textarea.removeEventListener("scroll", onScroll);
      textarea.removeEventListener("input", onInput);
      window.removeEventListener("resize", onScroll);
      if (ro) ro.disconnect();
    };
    reposition();
    // 폰트가 늦게 로드되면 글자 폭이 바뀌므로 한 번 더 맞춘다
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => layerEl.isConnected && reposition());
  }

  /* --------------------------------------------------------
     5. 창 관리자: 각 탭(section)을 XP 창으로 감싸서 여러 개 동시에 띄운다
     -------------------------------------------------------- */
  const APPS = {
    "pane-course": { tab: "tab-nav-course", title: "문법 코스", icon: "book", w: 1180, h: 800 },
    "pane-notes": { tab: "tab-nav-notes", title: "오답 노트", icon: "note", w: 900, h: 640 },
    "pane-clean": { tab: "tab-nav-clean", title: "클린 코드 연구소", icon: "lab", w: 1000, h: 640 },
    "pane-games": { tab: "tab-nav-games", title: "미니게임", icon: "game", w: 1180, h: 820 },
    "pane-room": { tab: "tab-nav-room", title: "마이 룸", icon: "house", w: 1000, h: 760 }
  };
  const isPhone = () => window.matchMedia("(max-width: 700px)").matches;
  let zTop = 20;
  let openCount = 0;
  const wins = {};

  function makeWindow(paneId, app) {
    const pane = document.getElementById(paneId);
    if (!pane) return;
    const win = document.createElement("div");
    win.className = "app-window";
    win.dataset.app = paneId;
    win.setAttribute("role", "dialog");
    win.setAttribute("aria-label", app.title);
    win.innerHTML = `
      <div class="xp-titlebar app-titlebar">
        <svg data-px="${app.icon}" width="18" height="18" aria-hidden="true"></svg>
        <span class="xp-title-text">${app.title}</span>
        <span class="xp-title-btns">
          <button type="button" data-win="min" aria-label="${app.title} 최소화">_</button>
          <button type="button" data-win="max" aria-label="${app.title} 최대화">□</button>
          <button type="button" data-win="close" class="xp-close" aria-label="${app.title} 닫기">×</button>
        </span>
      </div>
      <div class="app-window-body"></div>`;
    pane.parentNode.insertBefore(win, pane);
    win.querySelector(".app-window-body").appendChild(pane);

    const taskBtn = document.createElement("button");
    taskBtn.type = "button";
    taskBtn.className = "xp-task";
    taskBtn.innerHTML = `<svg data-px="${app.icon}" width="16" height="16" aria-hidden="true"></svg><span>${app.title}</span>`;
    taskBtn.hidden = true;
    document.getElementById("xp-task-list").appendChild(taskBtn);

    wins[paneId] = { win, taskBtn, app };

    win.addEventListener("pointerdown", () => focusWin(paneId), true);
    win.querySelector('[data-win="min"]').addEventListener("click", () => minimize(paneId));
    win.querySelector('[data-win="max"]').addEventListener("click", () => toggleMax(paneId));
    win.querySelector('[data-win="close"]').addEventListener("click", () => closeWin(paneId));
    win.querySelector(".app-titlebar").addEventListener("dblclick", (e) => {
      if (!e.target.closest("button")) toggleMax(paneId);
    });
    taskBtn.addEventListener("click", () => {
      const isFront = win.classList.contains("focused") && !win.classList.contains("minimized");
      if (isFront) minimize(paneId);
      else { win.classList.remove("minimized"); focusWin(paneId); }
    });
    enableDrag(win);
  }

  function placeNew(win, app) {
    const layerEl = win.parentNode;
    const W = layerEl.clientWidth;
    const H = layerEl.clientHeight;
    const w = Math.min(app.w, W - 140);
    const h = Math.min(app.h, H - 24);
    // 바탕화면 아이콘 열을 가리지 않도록 오른쪽으로 비켜서 계단식으로 띄운다
    const step = (openCount % 6) * 28;
    win.style.width = `${Math.max(360, w)}px`;
    win.style.height = `${Math.max(280, h)}px`;
    win.style.left = `${Math.max(8, Math.min(W - w - 8, 120 + step))}px`;
    win.style.top = `${Math.max(8, Math.min(H - h - 8, 12 + step))}px`;
    openCount++;
  }

  function openWin(paneId) {
    const rec = wins[paneId];
    if (!rec) return;
    const { win, taskBtn, app } = rec;
    if (!win.classList.contains("open")) {
      win.classList.add("open");
      placeNew(win, app);
      if (!reduceMotion()) win.animate([{ transform: "scale(.92)", opacity: 0.3 }, { transform: "none", opacity: 1 }], { duration: 160, easing: "steps(4)" });
    }
    win.classList.remove("minimized");
    taskBtn.hidden = false;
    focusWin(paneId);
    document.body.classList.add("has-windows");
  }

  function focusWin(paneId) {
    Object.entries(wins).forEach(([id, r]) => {
      const front = id === paneId;
      r.win.classList.toggle("focused", front);
      r.taskBtn.classList.toggle("active", front && !r.win.classList.contains("minimized"));
    });
    const { win } = wins[paneId];
    // z-index가 모달(1000)·작업 표시줄(900)을 넘지 않게 정리
    if (zTop > 800) {
      zTop = 20;
      Object.values(wins).sort((a, b) => (+a.win.style.zIndex || 0) - (+b.win.style.zIndex || 0))
        .forEach(r => { r.win.style.zIndex = ++zTop; });
    }
    win.style.zIndex = ++zTop;
    // 앱 쪽 탭 상태도 맞춰서 기존 로직(마이 룸 새로고침 등)이 그대로 동작하게 한다
    const pane = document.getElementById(paneId);
    document.querySelectorAll(".tab-pane").forEach(p => p.classList.toggle("active", p === pane));
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === paneId));
  }

  function minimize(paneId) {
    const { win, taskBtn } = wins[paneId];
    win.classList.add("minimized");
    win.classList.remove("focused");
    taskBtn.classList.remove("active");
  }

  function toggleMax(paneId) {
    const { win } = wins[paneId];
    win.classList.toggle("maximized");
    win.querySelectorAll(".err-layer").forEach(l => l._reposition && l._reposition());
  }

  function closeWin(paneId) {
    const { win, taskBtn } = wins[paneId];
    win.classList.remove("open", "minimized", "maximized", "focused");
    taskBtn.hidden = true;
    taskBtn.classList.remove("active");
    if (!document.querySelector(".app-window.open")) document.body.classList.remove("has-windows");
  }

  function enableDrag(win) {
    const bar = win.querySelector(".app-titlebar");
    let start = null;
    bar.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || e.target.closest("button") || isPhone() || win.classList.contains("maximized")) return;
      start = { x: e.clientX, y: e.clientY, left: win.offsetLeft, top: win.offsetTop };
      bar.setPointerCapture(e.pointerId);
      win.classList.add("dragging");
    });
    bar.addEventListener("pointermove", (e) => {
      if (!start) return;
      const layerEl = win.parentNode;
      const left = start.left + e.clientX - start.x;
      const top = start.top + e.clientY - start.y;
      // 제목줄이 화면 밖으로 사라지지 않게 제한
      win.style.left = `${Math.max(-win.offsetWidth + 120, Math.min(layerEl.clientWidth - 120, left))}px`;
      win.style.top = `${Math.max(0, Math.min(layerEl.clientHeight - 32, top))}px`;
    });
    const end = () => { start = null; win.classList.remove("dragging"); };
    bar.addEventListener("pointerup", end);
    bar.addEventListener("pointercancel", end);
  }

  function setupWindows() {
    Object.entries(APPS).forEach(([paneId, app]) => makeWindow(paneId, app));
    // 상단 메뉴 탭(숨김) 클릭 = 해당 창 열기. app.js가 코드로 탭을 바꿔도(예: 아이템 사러 가기) 창이 열린다
    document.querySelectorAll(".tab-btn").forEach(btn => {
      btn.addEventListener("click", () => openWin(btn.dataset.tab));
    });
    // 처음 접속하면 창 없이 바탕화면만 보이게 한다 (app.js가 첫 탭에 붙인 active 표시는 무시됨)
  }

  /* --------------------------------------------------------
     6. 바탕화면: 아이콘 · 오늘의 학습 위젯 · 오답 메모지 · AI 코치
     -------------------------------------------------------- */
  function openFromDesktop(tabId) {
    const tab = document.getElementById(tabId);
    if (tab) tab.click();
  }

  function setupDesktop() {
    const touch = window.matchMedia("(hover: none)").matches;
    // 하늘의 픽셀 구름 (장식)
    const desktop = document.getElementById("desktop");
    [[18, 8, 112], [46, 22, 80], [70, 5, 96], [30, 46, 64]].forEach(([left, top, w]) => {
      const c = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      c.setAttribute("class", "desk-cloud");
      c.setAttribute("aria-hidden", "true");
      c.style.left = `${left}%`;
      c.style.top = `${top}%`;
      c.style.width = `${w}px`;
      drawPixels(c, "cloud");
      desktop.insertBefore(c, desktop.firstChild);
    });
    document.querySelectorAll(".desk-icon").forEach(icon => {
      // PC: 한 번 누르면 선택, 두 번 누르면 열기 / 터치 화면: 한 번 누르면 열기
      icon.addEventListener("click", () => {
        document.querySelectorAll(".desk-icon.selected").forEach(i => i.classList.remove("selected"));
        icon.classList.add("selected");
        if (touch || isPhone()) openFromDesktop(icon.dataset.open);
      });
      icon.addEventListener("dblclick", () => openFromDesktop(icon.dataset.open));
      icon.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); openFromDesktop(icon.dataset.open); } });
    });
    document.getElementById("desktop").addEventListener("click", (e) => {
      if (!e.target.closest(".desk-icon")) document.querySelectorAll(".desk-icon.selected").forEach(i => i.classList.remove("selected"));
    });
    document.querySelectorAll(".w-open, .sticky-note").forEach(el => {
      el.addEventListener("click", () => openFromDesktop(el.dataset.open));
    });
    const note = document.getElementById("w-notes");
    note.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); note.click(); } });

    const coachBtn = document.getElementById("desk-coach-bot");
    const coachBubble = document.getElementById("desk-coach-bubble");
    coachBtn.addEventListener("click", () => { coachBubble.hidden = !coachBubble.hidden; });

    // 사용자 정보 · 오답 수 · 현재 문제가 바뀔 때마다 위젯을 다시 그린다
    const watchIds = ["user-coins-display", "streak-count-display", "user-tier-name", "user-hint-display", "wrong-note-count", "problem-title-display", "stage-curr-num"];
    let pending = null;
    const schedule = () => { clearTimeout(pending); pending = setTimeout(refreshDesktop, 120); };
    const mo = new MutationObserver(schedule);
    watchIds.forEach(id => {
      const el = document.getElementById(id);
      if (el) mo.observe(el, { childList: true, characterData: true, subtree: true });
    });
    const exp = document.getElementById("user-exp-fill");
    if (exp) mo.observe(exp, { attributes: true, attributeFilter: ["style"] });
    refreshDesktop();
  }

  function appState() {
    // app.js의 STATE (전역 const) — 아직 없을 수도 있으니 조심해서 읽는다
    try { return typeof STATE !== "undefined" ? STATE : {}; } catch (e) { return {}; }
  }
  const text = (id) => { const el = document.getElementById(id); return el ? el.textContent.trim() : ""; };
  const setText = (id, value) => { const el = document.getElementById(id); if (el) el.textContent = value; };

  function refreshDesktop() {
    const st = appState();
    const user = st.user || {};
    setText("w-streak", `${user.streak || 0}일 연속`);
    setText("w-coins", user.coins ?? 0);
    setText("w-hints", (user.consumables && user.consumables.hint) ?? 0);
    const tier = (user.tier_name || "새싹 탐험가 (Lv.1)").replace(/\s*\((Lv\.\d+)\)/, " $1");
    const toNext = user.next_level_exp ? ` · 다음 레벨까지 ${Math.max(0, user.next_level_exp - (user.exp || 0))} EXP` : " · 최고 레벨!";
    setText("w-level", tier + (user.nickname ? toNext : ""));
    const fill = document.getElementById("w-exp-fill");
    const src = document.getElementById("user-exp-fill");
    if (fill && src) fill.style.width = src.style.width || "0%";

    // 이어서 하기: 지금 고른 단계 · 문제 번호 · 제목
    const select = document.getElementById("category-select");
    const cat = select && select.selectedOptions[0] ? select.selectedOptions[0].textContent.replace(/^\[[^\]]*\]\s*/, "").replace(/^\d+\.\s*/, "") : "문법 코스";
    setText("w-continue-title", `${cat} · 문제 ${text("stage-curr-num") || 1} / ${text("stage-total-num") || 16}`);
    const title = text("problem-title-display");
    setText("w-continue-sub", title && !title.includes("불러오는 중") ? title : "문제를 불러오는 중...");

    // 오답 메모지: 해결 안 된 오답의 문법 개념 (중복 제거, 최대 4개)
    const notes = Array.isArray(st.wrongNotes) ? st.wrongNotes.filter(n => !n.is_resolved) : [];
    const concepts = [...new Set(notes.map(n => n.concept_tag || n.problem_title).filter(Boolean))];
    setText("w-notes-title", `복습할 오답 ${notes.length}개`);
    const list = document.getElementById("w-notes-list");
    if (list) {
      list.innerHTML = "";
      const items = concepts.length ? concepts.slice(0, 4) : ["아직 틀린 문제가 없어요. 좋아요!"];
      items.forEach(c => { const li = document.createElement("li"); li.textContent = c; list.appendChild(li); });
      if (concepts.length > 4) { const li = document.createElement("li"); li.textContent = `그 밖에 ${concepts.length - 4}개 더`; list.appendChild(li); }
    }

    // AI 코치 인사
    const msg = document.getElementById("desk-coach-msg");
    if (msg) {
      const name = user.nickname ? `${user.nickname}님, ` : "";
      msg.innerHTML = "";
      const lead = document.createTextNode(`어서 와요! ${name}`);
      msg.appendChild(lead);
      if (concepts.length) {
        msg.appendChild(document.createTextNode("지난번엔 "));
        const b = document.createElement("strong"); b.textContent = concepts[0]; msg.appendChild(b);
        msg.appendChild(document.createTextNode("에서 막혔어요. 오답 메모지를 누르면 바로 복습할 수 있어요."));
      } else if (title && !title.includes("불러오는 중")) {
        msg.appendChild(document.createTextNode("오늘은 "));
        const b = document.createElement("strong"); b.textContent = title; msg.appendChild(b);
        msg.appendChild(document.createTextNode("부터 해볼까요? 바탕화면 아이콘을 두 번 누르면 창이 열려요."));
      } else {
        msg.appendChild(document.createTextNode("바탕화면 아이콘을 두 번 누르면 창이 열려요. 창은 여러 개 동시에 띄울 수 있어요."));
      }
    }
  }

  /* --------------------------------------------------------
     7. 마우스 포인터 훈수 말풍선: 랜덤하게, 길어도 10분 안에 한 번은 포인터 옆에 따라붙는다
     -------------------------------------------------------- */
  const TIPS = [
    "printf 끝에 \\n 을 안 넣으면 다음 출력이 같은 줄에 붙어요.",
    "세미콜론(;) 하나가 컴파일러를 울려요. 줄 끝 확인!",
    "if 안에 = 하나? 그건 비교가 아니라 대입이에요. == 로!",
    "배열은 0번부터! 크기가 3이면 마지막 칸은 [2]예요.",
    "%d는 정수, %s는 문자열, %c는 문자 하나. 짝을 맞춰줘요.",
    "{ 를 열었으면 } 로 닫았는지 손가락으로 세어봐요.",
    "에러 메시지는 첫 번째 것만 고쳐도 나머지가 사라질 때가 많아요.",
    "for (int i = 0; i < n; i++) — 사이는 쉼표 말고 세미콜론!",
    "막히면 힌트권 써도 돼요. 부끄러운 거 아니에요.",
    "&x는 'x의 주소', *p는 'p가 가리키는 곳의 값'.",
    "while문엔 꼭 탈출구(i++ 같은 증감식)를 만들어줘요.",
    "scanf 쓸 때는 변수 앞에 & 를 붙여야 해요.",
    "함수는 부르는 곳보다 위에 만들어둬야 C가 알아들어요.",
    "같은 줄을 10분째 보고 있다면… 물 한 잔 마시고 오기!",
    "return 0; 은 '잘 끝났어요'라는 뜻이에요.",
    "정답을 맞혔으면 클린 코드 연구소에도 한번 넣어봐요."
  ];
  const TIPS_KEY = "cstep_cursor_tips";
  const MIN_GAP = 3 * 60 * 1000;
  const MAX_GAP = 10 * 60 * 1000;
  let pointer = { x: window.innerWidth / 2, y: window.innerHeight / 2, at: 0 };
  let tipTimer = null;
  let tipHideTimer = null;
  let lastTip = -1;

  function tipsEnabled() {
    try { return localStorage.getItem(TIPS_KEY) !== "off"; } catch (e) { return true; }
  }
  function pickTip() {
    // 지금 화면에 노란 오답 줄이 있으면 그 얘기부터
    const err = document.querySelector(".app-window.open:not(.minimized) .err-bubble-title");
    if (err && Math.random() < 0.6) return `노란 줄 보이죠? "${err.textContent}" — 거기부터 고쳐봐요.`;
    let i;
    do { i = Math.floor(Math.random() * TIPS.length); } while (i === lastTip && TIPS.length > 1);
    lastTip = i;
    return TIPS[i];
  }
  function placeTip(tip) {
    const pad = 12;
    const w = tip.offsetWidth;
    const h = tip.offsetHeight;
    let x = pointer.x + 18;
    let y = pointer.y + 22;
    if (x + w > window.innerWidth - pad) x = pointer.x - w - 14;
    if (y + h > window.innerHeight - 48) y = pointer.y - h - 16;
    tip.style.transform = `translate(${Math.max(pad, x)}px, ${Math.max(pad, y)}px)`;
  }
  function showTip(force) {
    const tip = document.getElementById("cursor-tip");
    if (!tip || (!force && (!tipsEnabled() || document.hidden))) return scheduleTip();
    // 최근 1분 동안 마우스를 안 움직였으면(자리 비움) 조금 있다가 다시 시도
    if (!force && Date.now() - pointer.at > 60 * 1000) { tipTimer = setTimeout(() => showTip(false), 20 * 1000); return; }
    document.getElementById("cursor-tip-text").textContent = pickTip();
    tip.hidden = false;
    placeTip(tip);
    tip.classList.remove("leaving");
    clearTimeout(tipHideTimer);
    tipHideTimer = setTimeout(hideTip, 7000);
    scheduleTip();
  }
  function hideTip() {
    const tip = document.getElementById("cursor-tip");
    if (!tip || tip.hidden) return;
    tip.classList.add("leaving");
    setTimeout(() => { tip.hidden = true; tip.classList.remove("leaving"); }, reduceMotion() ? 0 : 300);
  }
  function scheduleTip(first) {
    clearTimeout(tipTimer);
    const delay = first
      ? 60 * 1000 + Math.random() * 120 * 1000          // 처음: 1~3분 뒤
      : MIN_GAP + Math.random() * (MAX_GAP - MIN_GAP);  // 그다음: 3~10분 사이 랜덤
    tipTimer = setTimeout(() => showTip(false), delay);
  }
  function setupCursorTips() {
    const tip = document.getElementById("cursor-tip");
    const toggle = document.getElementById("btn-toggle-tips");
    window.addEventListener("pointermove", (e) => {
      pointer = { x: e.clientX, y: e.clientY, at: Date.now() };
      if (tip && !tip.hidden) placeTip(tip);
    }, { passive: true });
    window.addEventListener("pointerdown", (e) => { pointer = { x: e.clientX, y: e.clientY, at: Date.now() }; }, { passive: true });
    if (tip) tip.addEventListener("click", hideTip);
    const syncToggle = () => {
      if (!toggle) return;
      const on = tipsEnabled();
      toggle.setAttribute("aria-pressed", String(on));
      toggle.title = on ? "마우스 훈수 말풍선 끄기" : "마우스 훈수 말풍선 켜기";
    };
    if (toggle) toggle.addEventListener("click", () => {
      const on = !tipsEnabled();
      try { localStorage.setItem(TIPS_KEY, on ? "on" : "off"); } catch (e) { /* 무시 */ }
      syncToggle();
      if (on) showTip(true); else hideTip();
    });
    syncToggle();
    scheduleTip(true);
  }

  /* --------------------------------------------------------
     8. 작업 표시줄: 사용자 정보 · 시계 · 시작 버튼
     -------------------------------------------------------- */
  function setupTaskbar() {
    // 숨긴 상단 메뉴의 사용자 정보(코인·힌트권·프로필 사진·오늘의 학습)를 작업 표시줄로 옮긴다
    const widget = document.getElementById("user-status-widget");
    const tray = document.getElementById("xp-tray");
    if (widget && tray) tray.insertBefore(widget, tray.firstChild);

    const clock = document.getElementById("xp-clock");
    const tick = () => {
      if (clock) clock.textContent = new Date().toLocaleTimeString("ko-KR", { hour: "numeric", minute: "2-digit" });
    };
    tick();
    setInterval(tick, 20000);

    const start = document.getElementById("xp-start-btn");
    if (start) start.addEventListener("click", () => {
      const daily = document.getElementById("btn-open-daily-dashboard");
      if (daily) daily.click();
    });
  }

  window.CcleCcleUI = { fx, markError, clearError, setEditorTheme, drawAllPixels, openWindow: openWin };

  document.addEventListener("DOMContentLoaded", () => {
    setupWindows();
    drawAllPixels();
    watchCoachMood();
    setupThemeToggles();
    setupTaskbar();
    setupDesktop();
    setupCursorTips();
  });
})();
