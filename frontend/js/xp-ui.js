// static/js/xp-ui.js - 코드깡 XP 바탕화면 UI 레이어
// 바탕화면 · 여러 개 동시에 띄우는 창 · 위젯 · 깡교수님 훈수 말풍선 · 픽셀 아트 · 정답/오답 이펙트
// · 낮/밤 테마 · 오답 줄 하이라이트 말풍선
// (내부 이름 CcleCcleUI는 예전 코드와의 호환을 위해 그대로 둔다)
// app.js보다 먼저 로드되어 window.CcleCcleUI 로 기능을 제공한다. (app.js의 기능 로직은 그대로)
(function () {
  "use strict";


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
    // AI 코치 깡교수님: 기본 · 생각 · 기쁨 · 격려
    bot: BOT_TOP.concat([".kbwwbbwwbk.", ".kbwkbbwkbk.", ".kbbbbbbbbk.", ".kbbyyyybbk."], BOT_BOTTOM),
    bot_thinking: BOT_TOP.concat([".kbwwbbwwbk.", ".kbkwbbkwbk.", ".kbbbbbbbbk.", ".kbbbyybbbk."], BOT_BOTTOM),
    bot_celebrate: BOT_TOP.concat([".kbkbbbbkbk.", ".kkbkbbkbkk.", ".kpbbbbbbpk.", ".kbykkkkybk."], BOT_BOTTOM),
    bot_encourage: BOT_TOP.concat([".kbwwbbwwbk.", ".kbwkbbwkbk.", ".kpbbbbbbpk.", ".kbbkyykbbk."], BOT_BOTTOM),
    // 걱정 (틀렸을 때: 처진 눈썹 · 시무룩한 입) · 놀람 (연속 정답)
    bot_worried: BOT_TOP.concat([".kkbbbbbbkk.", ".kbwkbbkwbk.", ".kbbbbbbbbk.", ".kbbkkkkbbk."], [".kbkbbbbkbk.", "..kkkkkkkk..", "...kg..gk..."]),
    bot_wow: BOT_TOP.concat([".kwwwbbwwwk.", ".kwkwbbwkwk.", ".kbbbkkbbbk.", ".kbbbkkbbbk."], BOT_BOTTOM),
    // 눈동자가 마우스 포인터 쪽을 본다 (왼위 · 오른위 · 왼아래 · 오른아래 = 기본 얼굴)
    bot_look_tl: BOT_TOP.concat([".kbkwbbkwbk.", ".kbwwbbwwbk.", ".kbbbbbbbbk.", ".kbbyyyybbk."], BOT_BOTTOM),
    bot_look_tr: BOT_TOP.concat([".kbwkbbwkbk.", ".kbwwbbwwbk.", ".kbbbbbbbbk.", ".kbbyyyybbk."], BOT_BOTTOM),
    bot_look_bl: BOT_TOP.concat([".kbwwbbwwbk.", ".kbkwbbkwbk.", ".kbbbbbbbbk.", ".kbbyyyybbk."], BOT_BOTTOM),
    bot_look_br: BOT_TOP.concat([".kbwwbbwwbk.", ".kbwkbbwkbk.", ".kbbbbbbbbk.", ".kbbyyyybbk."], BOT_BOTTOM),
    // 어지러움 (빙글빙글 돌렸을 때: 소용돌이 눈 · 물결 입)
    bot_dizzy: BOT_TOP.concat([".kbwkbbkwbk.", ".kbkwbbwkbk.", ".kpbbbbbbpk.", ".kbykyykybk."], BOT_BOTTOM),
    // 아쉬움 (아깝게 틀렸을 때: 한쪽 눈 질끈 · 식은땀 · 삐뚤어진 입)
    bot_close: BOT_TOP.concat([".kbwwbbbbBk.", ".kbwkbkkbBk.", ".kbbbbbbbbk.", ".kbbykkybbk."], BOT_BOTTOM),
    star: ["....yy....", "....yy....", "...yyyy...", "yyyyyyyyyy", ".yyyyyyyy.", "..yyyyyy..", "..yyyyyy..", ".yyy..yyy.", ".yy....yy.", "y........y"],
    // 바탕화면 아이콘
    book: ["............", ".kkkkkkkkkk.", ".kbbbbkwwwk.", ".kbBBbkwkwk.", ".kbbbbkwwwk.", ".kbBBbkwkwk.", ".kbbbbkwwwk.", ".kbbbbkwwwk.", ".kyyyykwwwk.", ".kkkkkkkkkk.", "............", "............"],
    note: ["............", "..kkkkkkk...", "..kwwwwwkk..", "..kwkkkwwk..", "..kwwwwwwk..", "..kwkkkkwk..", "..kwwwwwwk..", "..kwrrwwwk..", "..kwrrkkwk..", "..kwwwwwwk..", "..kkkkkkkk..", "............"],
    game: ["............", "............", "..kkkkkkkk..", ".kggggggggk.", "kggkgggyyggk", "kgkkkggggyyk", "kggkgggyyggk", ".kggggggggk.", ".kgk....kgk.", "..k......k..", "............", "............"],
    house: ["............", ".....kk.....", "....krrk....", "...krrrrk...", "..krrrrrrk..", ".kkkkkkkkkk.", "..kyykkttk..", "..kyykkttk..", "..kkkkknnk..", "..kttttnnk..", "..kkkkkkkk..", "............"],
    lab: ["............", "....kkkk....", ".....kk.....", ".....kk.....", ".....kk.....", "....kwwk....", "...kwwwwk...", "..kwwwwwwk..", "..kGGyGGGk..", ".kGGGGGyGGk.", ".kkkkkkkkkk.", "............"],
    // 학습 메뉴 아이콘: 단어 카드 · 프로젝트 폴더 · 정렬 막대 · 쌓인 블록 · 설계도 · 달력(하루 3제)
    cards: ["............", "..kkkkkkkk..", "..kyyyyyyk..", ".kkkkkkkkyk.", ".kwwwwwwkyk.", ".kwkkkkwkyk.", ".kwwwwwwkkk.", ".kwkkkwwk...", ".kwwwwwwk...", ".kkkkkkkk...", "............", "............"],
    folder: ["............", ".kkkk.......", ".kyyyk......", ".kyyyykkkkk.", ".kyyyyyyyyk.", ".kooooooook.", ".kyyyyyyyyk.", ".kyyyyyyyyk.", ".kyyyyyyyyk.", ".kkkkkkkkkk.", "............", "............"],
    chart: ["............", "........kkk.", "........kgk.", ".....kkkkgk.", ".....kbkkgk.", "..kkkkbkkgk.", "..kykkbkkgk.", "..kykkbkkgk.", "..kykkbkkgk.", "kkkkkkkkkkkk", "............", "............"],
    blocks: ["............", "...kkkkkk...", "...kyyyyk...", "...kyyyyk...", "..kkkkkkkk..", "..kggggggk..", "..kggggggk..", ".kkkkkkkkkk.", ".kbbbbbbbbk.", ".kbbbbbbbbk.", ".kkkkkkkkkk.", "............"],
    blueprint: ["............", ".kkkkkkkkkk.", ".kbbbbbbbbk.", ".kbwwwbbbbk.", ".kbwbwbwwbk.", ".kbwwwbwbbk.", ".kbbbbbwwbk.", ".kbwwwwbbbk.", ".kbbbbbbbbk.", ".kkkkkkkkkk.", "............", "............"],
    calendar: ["............", "..k......k..", ".kkkkkkkkkk.", ".krrrrrrrrk.", ".kkkkkkkkkk.", ".kwwkkkwwwk.", ".kwwwwkwwwk.", ".kwwwkkwwwk.", ".kwwwwkwwwk.", ".kwwkkkwwwk.", ".kkkkkkkkkk.", "............"],
    cloud: ["....wwww........", "..wwwwwwww..ww..", ".wwwwwwwwwwwwww.", "wwwwwwwwwwwwwwww", ".ssssssssssssss."],
    // 깡교수님 코치(마이크) · 밤 테마 달
    mic: ["............", ".....kk.....", "....krrk....", "....krrk....", "....krrk....", "..k.krrk.k..", "..k.kkkk.k..", "...k....k...", "....kkkk....", "......k.....", "....kkkk....", "............"],
    moon: ["...yyyy...", ".yyyyy....", "yyyyy.....", "yyyy......", "yyyy......", "yyyy......", "yyyyy.....", ".yyyyy....", "..yyyyyy..", "...yyyy..."]
  };

  // 기본 프로필 캐릭터 '깡냥이': 동글동글 고양이 (몸 색 5가지 · 볼터치 · 반짝이는 눈)
  // 'Y' = 몸 색, 'P' = 볼터치 · 코 (색마다 잘 보이는 색으로 바꾼다), 'w' = 눈 반짝이
  const BUDDY = [
    "..............",
    "..kk......kk..",
    ".kYYk....kYYk.",
    ".kYPYkkkkYPYk.",
    "kYYYYYYYYYYYYk",
    "kYYYYYYYYYYYYk",
    "kYYwkYYYYwkYYk",
    "kYYkkYYYYkkYYk",
    "kPPYYYPPYYYPPk",
    "kYYYYkYYkYYYYk",
    "kYYYYYkkYYYYYk",
    ".kYYYYYYYYYYk.",
    "..kkkkkkkkkk..",
    ".............."
  ];
  const BUDDY_COLORS = { cheese: ["o", "p"], lemon: ["y", "p"], peach: ["p", "r"], sky: ["B", "p"], mint: ["G", "p"] };
  Object.entries(BUDDY_COLORS).forEach(([name, [body, blush]]) => {
    ART[`buddy_${name}`] = BUDDY.map(row => row.replace(/Y/g, body).replace(/P/g, blush));
  });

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

  // 정답 · 오답 임팩트: 지금 보이는 화면(작업 표시줄 위)의 가운데에 띄운다
  let lastImpact = 0;
  function screenCenter() {
    const bar = document.querySelector(".xp-taskbar");
    const bottom = bar ? bar.getBoundingClientRect().top : window.innerHeight;
    return [Math.round(window.innerWidth / 2), Math.round(bottom / 2)];
  }
  function ring(kind, x, y) {
    if (reduceMotion()) return;
    const r = document.createElement("div");
    r.className = `fx-ring fx-ring-${kind}`;
    r.style.left = `${x}px`;
    r.style.top = `${y}px`;
    layer().appendChild(r);
    r.animate([
      { transform: "translate(-50%,-50%) scale(.2)", opacity: 1 },
      { transform: "translate(-50%,-50%) scale(1)", opacity: .9, offset: .5 },
      { transform: "translate(-50%,-50%) scale(1.5)", opacity: 0 }
    ], { duration: 700, easing: "steps(8)" }).onfinish = () => r.remove();
  }
  function flash(kind) {
    if (reduceMotion()) return;
    const f = document.createElement("div");
    f.className = `fx-flash fx-flash-${kind}`;
    layer().appendChild(f);
    f.animate([{ opacity: 0 }, { opacity: 1, offset: .2 }, { opacity: 0 }], { duration: 500, easing: "steps(5)" }).onfinish = () => f.remove();
  }
  function impact(kind, title, sub, { sparks } = {}) {
    lastImpact = Date.now();
    const [x, y] = screenCenter();
    flash(kind);
    ring(kind, x, y);
    if (kind === "good") burst(x, y, ["#ffd23f", "#3c9a2e", "#7dd35f", "#245edb", "#ffffff"], sparks || 40);
    else burst(x, y, ["#ffd23f", "#d9452b", "#1d2433"], sparks || 14);
    popup(`${kind} fx-pop-impact`, title, sub, x, y, kind === "good" ? 1700 : 1400);
  }

  const fx = {
    impact,
    // 정답: 노랑·초록·파랑 픽셀 폭죽 + CLEAR! 배지 (화면 가운데)
    good(el, sub, title) {
      impact("good", title || "CLEAR!", sub || "정답이에요!");
    },
    // 작은 성공 (버그 줄 찾기, 예측 퀴즈 등)
    nice(el, sub) {
      impact("good", "NICE!", sub || "", { sparks: 20 });
    },
    // 오답: 창 흔들기 + TRY AGAIN (화면 가운데)
    bad(el, sub) {
      shake(el);
      impact("bad", "TRY AGAIN", sub || "");
    },
    // 오답 메모지: 흔들기 + 닫기 전까지 남는 노란 메모 (box 안, 보기 위에 붙는다)
    miss(box, { title, html }) {
      shake(box);
      if (Date.now() - lastImpact > 600) impact("bad", "TRY AGAIN", "");
      const old = box.querySelector(":scope > .miss-note");
      if (old) old.remove();
      const note = document.createElement("div");
      note.className = "miss-note";
      note.setAttribute("role", "alert");
      note.innerHTML = `<button class="miss-x" type="button" aria-label="닫기">✕</button><div class="miss-title"></div><div class="miss-body">${html || ""}</div>`;
      note.querySelector(".miss-title").textContent = title || "TRY AGAIN";
      note.querySelector(".miss-x").addEventListener("click", () => note.remove());
      const anchor = box.querySelector(".tracer-options-grid, .course-order, form, .editor-container");
      if (getComputedStyle(box).position === "static") box.style.position = "relative";
      note.style.top = `${anchor ? anchor.offsetTop : 60}px`;
      box.appendChild(note);
      return note;
    },
    floatText
  };

  /* --------------------------------------------------------
     3. 낮 / 밤 테마: 다크 모드는 코드 화면만이 아니라 사이트 전체가 밤하늘로 바뀐다
     -------------------------------------------------------- */
  const THEME_KEY = "kkang_site_theme";
  function getSiteTheme() {
    try {
      const saved = localStorage.getItem(THEME_KEY);
      if (saved === "night" || saved === "day") return saved;
      // 예전에 코드 화면만 어둡게 쓰던 사람은 밤 테마로 이어준다
      if (localStorage.getItem("cstep_editor_theme") === "dark") return "night";
    } catch (e) { /* 저장소 차단 */ }
    // 처음엔 발표자료와 같은 낮 화면으로 시작 (밤 테마는 작업 표시줄 ☾ 버튼으로)
    return "day";
  }
  function setSiteTheme(mode) {
    const night = mode === "night";
    document.body.dataset.theme = night ? "night" : "day";
    document.body.dataset.editor = night ? "dark" : "light";
    document.documentElement.style.colorScheme = night ? "dark" : "light";
    try { localStorage.setItem(THEME_KEY, night ? "night" : "day"); } catch (e) { /* 저장 못 해도 화면은 바뀜 */ }
    document.querySelectorAll("[data-site-mode]").forEach(btn => {
      btn.setAttribute("aria-pressed", String(btn.dataset.siteMode === (night ? "night" : "day")));
    });
    document.querySelectorAll(".err-layer").forEach(l => l._reposition && l._reposition());
    if (setupDesktop.ready) decorateSky();
  }
  // 예전 코드 호환: 코드 화면 어둡게 = 밤 테마
  function setEditorTheme(mode) { setSiteTheme(mode === "dark" ? "night" : "day"); }
  function setupThemeToggles() {
    document.querySelectorAll("[data-site-mode]").forEach(btn => {
      btn.addEventListener("click", () => setSiteTheme(btn.dataset.siteMode));
    });
    setSiteTheme(getSiteTheme());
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
    "pane-daily": { tab: "tab-nav-daily", title: "하루 3제", icon: "calendar", w: 760, h: 780 },
    "pane-vocab": { tab: "tab-nav-vocab", title: "개념 단어장", icon: "cards", w: 860, h: 760 },
    "pane-project": { tab: "tab-nav-project", title: "가상 프로젝트", icon: "folder", w: 1100, h: 820 },
    "pane-algo": { tab: "tab-nav-algo", title: "알고리즘 모드", icon: "chart", w: 1060, h: 820 },
    "pane-ds": { tab: "tab-nav-ds", title: "자료구조 모드", icon: "blocks", w: 1060, h: 820 },
    "pane-design": { tab: "tab-nav-design", title: "설계 시뮬레이터", icon: "blueprint", w: 980, h: 820 },
    "pane-notes": { tab: "tab-nav-notes", title: "오답 노트", icon: "note", w: 940, h: 720 },
    "pane-coach": { tab: "tab-nav-coach", title: "깡교수님 코치", icon: "mic", w: 980, h: 800 },
    "pane-room": { tab: "tab-nav-room", title: "마이 룸", icon: "house", w: 1000, h: 760 }
  };
  // 창 안 [＋ 내 단어 추가] 버튼을 넣지 않는 창 (단어장은 자체 버튼이 있고, 마이 룸은 문제를 풀지 않는다)
  const NO_ADDWORD = new Set(["pane-vocab", "pane-room"]);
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
      <div class="app-window-body"></div>
      ${["n", "s", "e", "w", "ne", "nw", "se", "sw"].map(d => `<i class="win-rs win-rs-${d}" data-rs="${d}" aria-hidden="true"></i>`).join("")}`;
    pane.parentNode.insertBefore(win, pane);
    win.querySelector(".app-window-body").appendChild(pane);
    // 문제를 풀다가 모르는 단어: 개념 단어장처럼 창 안 오른쪽 위에 [＋ 내 단어 추가]
    if (!NO_ADDWORD.has(paneId)) {
      const html = `<button type="button" class="btn btn-run addword-btn win-addword" data-win="addword"
        title="모르는 단어를 드래그해서 고른 뒤 누르면 그 단어가 바로 들어가요" aria-label="${app.title}에서 모르는 단어를 내 단어장에 추가">＋ 내 단어 추가</button>`;
      // 창 머리글이 있으면 그 오른쪽에 (이미 있는 버튼 · 표시와 나란히), 없으면 창 안 오른쪽 위에 띄운다
      const head = pane.querySelector(":scope > .notes-header");
      if (head) {
        const box = document.createElement("div");
        box.className = "win-header-actions";
        [...head.children].slice(1).forEach(el => box.appendChild(el));
        box.insertAdjacentHTML("afterbegin", html);
        head.appendChild(box);
      } else {
        pane.insertAdjacentHTML("afterbegin", html);
      }
    }

    const taskBtn = document.createElement("button");
    taskBtn.type = "button";
    taskBtn.className = "xp-task";
    taskBtn.innerHTML = `<svg data-px="${app.icon}" width="16" height="16" aria-hidden="true"></svg><span>${app.title}</span>`;
    taskBtn.hidden = true;
    document.getElementById("xp-task-list").appendChild(taskBtn);

    wins[paneId] = { win, taskBtn, app };

    win.addEventListener("pointerdown", () => focusWin(paneId), true);
    win.querySelector('[data-win="min"]').addEventListener("click", () => minimize(paneId));
    // 문제를 풀다가 모르는 단어: 창 안에서 드래그해 둔 글자를 그대로 넣어 '내 단어 추가' 창을 연다
    const addBtn = win.querySelector('[data-win="addword"]');
    if (addBtn) {
      let picked = "";
      const pickSel = () => {
        const sel = window.getSelection && window.getSelection();
        if (!sel || sel.isCollapsed) return "";
        const node = sel.anchorNode && (sel.anchorNode.nodeType === 1 ? sel.anchorNode : sel.anchorNode.parentElement);
        return node && win.contains(node) ? sel.toString().trim().slice(0, 40) : "";
      };
      addBtn.addEventListener("pointerdown", () => { picked = pickSel(); });
      addBtn.addEventListener("click", () => {
        if (typeof window.openAddWord === "function") window.openAddWord({ term: picked || pickSel(), source: app.title });
        picked = "";
      });
    }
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
    enableResize(win);
  }

  function placeNew(win, app) {
    const layerEl = win.parentNode;
    const W = layerEl.clientWidth;
    const H = layerEl.clientHeight;
    const w = Math.min(app.w, W - 140);
    const h = Math.min(app.h, H - 24);
    // 화면 가운데에 띄운다. 이미 열린 창이 있으면 겹치지 않게 조금씩 비켜서
    const others = document.querySelectorAll(".app-window.open:not(.minimized)").length - 1;
    const step = Math.max(0, Math.min(others, 5)) * 28;
    const ww = Math.max(360, w), hh = Math.max(280, h);
    win.style.width = `${ww}px`;
    win.style.height = `${hh}px`;
    win.style.left = `${Math.max(8, Math.min(W - ww - 8, Math.round((W - ww) / 2) + step))}px`;
    win.style.top = `${Math.max(8, Math.min(H - hh - 8, Math.round((H - hh) / 2) + step))}px`;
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

  // 보이는 창이 하나라도 있으면 뒤 바탕화면을 흐리게 (theme-xp.css 의 .window-layer::before)
  function syncBlur() {
    const has = !!document.querySelector(".app-window.open:not(.minimized)");
    document.body.classList.toggle("has-visible-windows", has);
    if (!has) document.body.classList.remove("blur-off");
  }
  // 마우스가 창 밖(바탕화면 · 작업 표시줄)으로 나가면 블러를 풀어 다른 기능을 고를 수 있게, 창 위로 오면 다시 흐리게.
  // 창에서 왼쪽 아래 깡교수님으로 가는 길에 바탕화면을 잠깐 지나가도 블러가 번쩍 풀리지 않게,
  // 블러는 창 밖에 잠시(0.45초) 머물렀을 때만 푼다. 깡교수님 · 말풍선 · 알림 위에서는 풀지 않는다.
  const KEEP_BLUR = ".app-window, .modal-overlay.open, .kkang-shutdown, .desk-coach, .toast-stack, .fx-layer";
  let blurTimer = null;
  document.addEventListener("pointermove", (e) => {
    if (!document.body.classList.contains("has-visible-windows")) return;
    const t = e.target instanceof Element ? e.target : null;
    const keep = !!(t && t.closest(KEEP_BLUR));
    if (keep) {
      clearTimeout(blurTimer); blurTimer = null;
      document.body.classList.remove("blur-off");
      return;
    }
    if (document.body.classList.contains("blur-off") || blurTimer) return;
    blurTimer = setTimeout(() => {
      blurTimer = null;
      if (document.body.classList.contains("has-visible-windows")) document.body.classList.add("blur-off");
    }, 450);
  }, { passive: true });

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
    syncBlur();
  }

  function minimize(paneId) {
    const { win, taskBtn } = wins[paneId];
    win.classList.add("minimized");
    win.classList.remove("focused");
    taskBtn.classList.remove("active");
    syncBlur();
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
    syncBlur();
  }

  function enableDrag(win) {
    const bar = win.querySelector(".app-titlebar");
    let start = null;
    bar.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || e.target.closest("button") || isPhone()) return;
      // 최대화한 창도 제목줄을 끌면 원래 크기로 돌아가며 마우스를 따라온다 (윈도우와 같은 동작)
      start = { x: e.clientX, y: e.clientY, left: win.offsetLeft, top: win.offsetTop, fromMax: win.classList.contains("maximized") };
      bar.setPointerCapture(e.pointerId);
      win.classList.add("dragging");
    });
    bar.addEventListener("pointermove", (e) => {
      if (!start) return;
      const layerEl = win.parentNode;
      if (start.fromMax) {
        if (Math.hypot(e.clientX - start.x, e.clientY - start.y) < 6) return;
        const lr = layerEl.getBoundingClientRect();
        const ratio = Math.min(1, Math.max(0, (e.clientX - lr.left) / lr.width));
        win.classList.remove("maximized");
        // 잡은 자리가 제목줄의 같은 비율 위치에 오도록
        const left = e.clientX - lr.left - ratio * win.offsetWidth;
        const top = Math.max(0, e.clientY - lr.top - 14);
        win.style.left = `${left}px`;
        win.style.top = `${top}px`;
        start = { x: e.clientX, y: e.clientY, left, top, fromMax: false };
        win.querySelectorAll(".err-layer").forEach(l => l._reposition && l._reposition());
      }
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

  // 창 가장자리 · 모서리 8곳을 끌어 크기 조절 (최대화 · 휴대폰에서는 숨김)
  function enableResize(win) {
    const MIN_W = 360, MIN_H = 260;
    win.querySelectorAll(".win-rs").forEach(h => {
      let st = null;
      h.addEventListener("pointerdown", (e) => {
        if (e.button !== 0 || isPhone() || win.classList.contains("maximized")) return;
        e.preventDefault();
        st = { x: e.clientX, y: e.clientY, left: win.offsetLeft, top: win.offsetTop, w: win.offsetWidth, h: win.offsetHeight, d: h.dataset.rs };
        h.setPointerCapture(e.pointerId);
        win.classList.add("resizing");
      });
      h.addEventListener("pointermove", (e) => {
        if (!st) return;
        const W = win.parentNode.clientWidth, H = win.parentNode.clientHeight;
        const dx = e.clientX - st.x, dy = e.clientY - st.y;
        let { left, top, w, h: hh } = st;
        if (st.d.includes("e")) w = Math.min(W - left, Math.max(MIN_W, st.w + dx));
        if (st.d.includes("s")) hh = Math.min(H - top, Math.max(MIN_H, st.h + dy));
        if (st.d.includes("w")) {
          const nl = Math.max(0, Math.min(st.left + st.w - MIN_W, st.left + dx));
          w = st.w + (st.left - nl); left = nl;
        }
        if (st.d.includes("n")) {
          const nt = Math.max(0, Math.min(st.top + st.h - MIN_H, st.top + dy));
          hh = st.h + (st.top - nt); top = nt;
        }
        Object.assign(win.style, { left: `${left}px`, top: `${top}px`, width: `${w}px`, height: `${hh}px` });
      });
      const end = () => {
        if (!st) return;
        st = null;
        win.classList.remove("resizing");
        win.querySelectorAll(".err-layer").forEach(l => l._reposition && l._reposition());
      };
      h.addEventListener("pointerup", end);
      h.addEventListener("pointercancel", end);
    });
  }

  function setupWindows() {
    Object.entries(APPS).forEach(([paneId, app]) => makeWindow(paneId, app));
    // 상단 메뉴 탭(숨김) 클릭 = 해당 창 열기. app.js가 코드로 탭을 바꿔도 창이 열린다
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

  // 하늘 장식: 낮에는 픽셀 구름, 밤에는 달과 반짝이는 별
  function decorateSky() {
    const desktop = document.getElementById("desktop");
    if (!desktop) return;
    desktop.querySelectorAll(".desk-cloud, .desk-moon, .desk-star").forEach(el => el.remove());
    const svg = (cls, art, left, top, w) => {
      const c = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      c.setAttribute("class", cls);
      c.setAttribute("aria-hidden", "true");
      c.style.left = `${left}%`;
      c.style.top = `${top}%`;
      c.style.width = `${w}px`;
      drawPixels(c, art);
      desktop.insertBefore(c, desktop.firstChild);
    };
    if (document.body.dataset.theme === "night") {
      svg("desk-moon", "moon", 62, 6, 64);
      [[14, 6], [24, 18], [33, 9], [41, 30], [49, 14], [55, 38], [71, 24], [78, 10], [84, 33], [20, 40], [37, 52], [66, 48]].forEach(([l, t], i) => {
        const s = document.createElement("i");
        s.className = "desk-star";
        s.setAttribute("aria-hidden", "true");
        s.style.left = `${l}%`;
        s.style.top = `${t}%`;
        s.style.animationDelay = `${(i % 5) * 0.6}s`;
        desktop.insertBefore(s, desktop.firstChild);
      });
    } else {
      // 발표자료와 같은 계단식 픽셀 구름 (그림은 static/img/cloud.svg)
      [[40, 5, 180], [7, 60, 150], [60, 44, 130], [22, 24, 96]].forEach(([l, t, w]) => {
        const c = document.createElement("i");
        c.className = "desk-cloud deck-cloud";
        c.setAttribute("aria-hidden", "true");
        c.style.left = `${l}%`;
        c.style.top = `${t}%`;
        c.style.width = `${w}px`;
        desktop.insertBefore(c, desktop.firstChild);
      });
    }
  }

  /* 바탕화면 아이콘 끌어서 옮기기
     - 바탕화면을 칸(grid)으로 나누고, 놓은 자리에서 가장 가까운 칸에 맞춰 놓는다
     - 다른 아이콘이 있는 칸에 놓으면 두 아이콘의 자리가 서로 바뀐다
     - PC와 휴대폰 배치는 따로 이 기기에 기억 · 작업 표시줄 ⊞ 버튼으로 원래 자리로 */
  const ICON_KEY = "kkang_icon_cells_v1";
  let iconDragAt = 0;
  const iconJustDragged = () => Date.now() - iconDragAt < 400;
  function setupIconDrag() {
    const box = document.getElementById("desk-icons");
    if (!box) return;
    const icons = [...box.querySelectorAll(".desk-icon")];
    const hint = document.createElement("div");
    hint.className = "desk-drop-hint";
    box.appendChild(hint);

    const storeKey = () => `${ICON_KEY}_${isPhone() ? "phone" : "pc"}`;
    const read = () => { try { return JSON.parse(localStorage.getItem(storeKey()) || "{}") || {}; } catch (e) { return {}; } };
    const clampN = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
    const cellKey = (c) => `${c[0]},${c[1]}`;
    let grid = { cw: 100, ch: 96, cols: 1, rows: icons.length };
    let cells = {};

    const measure = () => {
      if (isPhone()) {
        const cols = 4;
        const rows = Math.ceil(icons.length / cols);
        const ch = 88;
        box.style.height = `${rows * ch}px`;
        grid = { cw: box.clientWidth / cols, ch, cols, rows };
      } else {
        box.style.height = "";
        // 이름이 두 줄인 아이콘(설계 시뮬레이터 등)도 겹치지 않게 가장 큰 아이콘 높이에 맞춘다
        const ch = Math.max(78, ...icons.map(ic => ic.offsetHeight + 8));
        const cw = 100;
        grid = { cw, ch, cols: Math.max(1, Math.floor(box.clientWidth / cw)), rows: Math.max(1, Math.floor(box.clientHeight / ch)) };
      }
    };
    // PC는 왼쪽 위부터 아래로(세로 열), 휴대폰은 왼쪽부터 오른쪽으로(가로 줄) 채운다
    const order = (i) => isPhone() ? [i % grid.cols, Math.floor(i / grid.cols)] : [Math.floor(i / grid.rows), i % grid.rows];
    const fits = (c) => Array.isArray(c) && c[0] >= 0 && c[1] >= 0 && c[0] < grid.cols && c[1] < grid.rows;
    const place = (icon, c) => {
      icon.style.left = `${c[0] * grid.cw + (grid.cw - icon.offsetWidth) / 2}px`;
      icon.style.top = `${c[1] * grid.ch}px`;
    };
    const cellAt = (icon) => [
      clampN(Math.round((icon.offsetLeft + icon.offsetWidth / 2 - grid.cw / 2) / grid.cw), 0, grid.cols - 1),
      clampN(Math.round(icon.offsetTop / grid.ch), 0, grid.rows - 1)
    ];

    const layout = (useSaved = true) => {
      measure();
      const saved = useSaved ? read() : {};
      const used = new Set();
      cells = {};
      icons.forEach(ic => {
        const c = saved[ic.dataset.open];
        if (fits(c) && !used.has(cellKey(c))) { cells[ic.dataset.open] = c; used.add(cellKey(c)); }
      });
      icons.forEach((ic, i) => {
        if (cells[ic.dataset.open]) return;
        let c = order(i);
        for (let k = 0; (!fits(c) || used.has(cellKey(c))) && k < grid.cols * grid.rows; k++) c = order(k);
        cells[ic.dataset.open] = c;
        used.add(cellKey(c));
      });
      icons.forEach(ic => place(ic, cells[ic.dataset.open]));
      box.classList.add("icons-placed");
    };
    const save = () => { try { localStorage.setItem(storeKey(), JSON.stringify(cells)); } catch (e) { /* 저장 못 해도 옮기기는 됨 */ } };

    icons.forEach(icon => {
      let d = null;
      icon.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        d = { x: e.clientX, y: e.clientY, left: icon.offsetLeft, top: icon.offsetTop, moved: false, id: e.pointerId };
      });
      icon.addEventListener("pointermove", (e) => {
        if (!d) return;
        const dx = e.clientX - d.x;
        const dy = e.clientY - d.y;
        if (!d.moved) {
          if (Math.hypot(dx, dy) < 6) return; // 살짝 흔들린 클릭은 끌기로 보지 않는다
          d.moved = true;
          try { icon.setPointerCapture(d.id); } catch (err) { /* 무시 */ }
          icon.classList.add("dragging");
          hint.style.width = `${grid.cw}px`;
          hint.style.height = `${grid.ch}px`;
        }
        icon.style.left = `${clampN(d.left + dx, 0, box.clientWidth - icon.offsetWidth)}px`;
        icon.style.top = `${clampN(d.top + dy, 0, box.clientHeight - icon.offsetHeight)}px`;
        const c = cellAt(icon);
        hint.style.left = `${c[0] * grid.cw}px`;
        hint.style.top = `${c[1] * grid.ch}px`;
        hint.classList.add("on");
      });
      const end = () => {
        if (!d) return;
        const moved = d.moved;
        d = null;
        if (!moved) return;
        iconDragAt = Date.now();
        // 끌어다 놓을 때만 칸으로 미끄러지는 효과 (새로고침 · 로그아웃 때 아이콘이 움직여 보이지 않게)
        box.classList.add("icons-snap");
        clearTimeout(box._snapTimer);
        box._snapTimer = setTimeout(() => box.classList.remove("icons-snap"), 300);
        icon.classList.remove("dragging");
        hint.classList.remove("on");
        const id = icon.dataset.open;
        const from = cells[id];
        const to = cellAt(icon);
        const other = icons.find(o => o !== icon && cellKey(cells[o.dataset.open]) === cellKey(to));
        if (other) { cells[other.dataset.open] = from; place(other, from); }
        cells[id] = to;
        place(icon, to);
        save();
        document.querySelectorAll(".desk-icon.selected").forEach(i => i.classList.remove("selected"));
        icon.classList.add("selected");
      };
      icon.addEventListener("pointerup", end);
      icon.addEventListener("pointercancel", end);
      icon.addEventListener("lostpointercapture", end);
    });

    const resetBtn = document.getElementById("btn-reset-icons");
    if (resetBtn) resetBtn.addEventListener("click", () => {
      try { localStorage.removeItem(storeKey()); } catch (e) { /* 무시 */ }
      layout(false);
    });
    let t = null;
    window.addEventListener("resize", () => { clearTimeout(t); t = setTimeout(() => layout(), 120); });
    requestAnimationFrame(() => layout());
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => layout());
  }

  /* 오늘의 학습 위젯: 고정을 풀어 끌어서 옮기고 크기를 바꿀 수 있게.
     작게 줄이면 내용이 간략 모드(compact) → 아주 작으면 핵심만(mini)으로 바뀐다. 위치·크기는 이 기기에 기억 */
  const WTODAY_KEY = "kkang_wtoday_box";
  function setupTodayWidget() {
    const w = document.getElementById("w-today");
    if (!w) return;
    const bar = w.querySelector(".w-today-bar");
    const layerEl = document.getElementById("desktop");
    const read = () => { try { return JSON.parse(localStorage.getItem(WTODAY_KEY) || "null"); } catch (e) { return null; } };
    // 간략히 보기는 사용자가 버튼으로 고른 상태 (크기와 따로 기억 → 다시 누르면 항상 원래대로)
    let folded = !!(read() || {}).folded;
    const save = () => {
      const box = w.classList.contains("floating")
        ? { left: w.offsetLeft, top: w.offsetTop, width: w.offsetWidth, height: w.offsetHeight } : (read() || {});
      try { localStorage.setItem(WTODAY_KEY, JSON.stringify({ ...box, folded })); } catch (e) { /* 무시 */ }
    };
    const foldBtn = document.getElementById("w-today-fold");
    const paintFold = () => {
      if (!foldBtn) return;
      foldBtn.textContent = folded ? "▾" : "▴";
      foldBtn.setAttribute("aria-pressed", String(folded));
      foldBtn.title = folded ? "자세히 보기" : "간략히 보기";
      foldBtn.setAttribute("aria-label", foldBtn.title);
    };
    const clamp = () => {
      const W = layerEl.clientWidth, H = layerEl.clientHeight;
      w.style.width = `${Math.min(w.offsetWidth, W - 16)}px`;
      w.style.height = `${Math.min(w.offsetHeight, H - 16)}px`;
      w.style.left = `${Math.max(8, Math.min(W - w.offsetWidth - 8, w.offsetLeft))}px`;
      w.style.top = `${Math.max(8, Math.min(H - Math.min(w.offsetHeight, 60), w.offsetTop))}px`;
    };
    // 간략화: 버튼으로 고른 상태 + 폭이 너무 좁을 때만 자동 (높이가 낮으면 창 안에서 스크롤)
    const fit = () => {
      const width = w.offsetWidth, height = w.offsetHeight;
      w.classList.toggle("w-compact", folded || width < 300);
      w.classList.toggle("w-mini", width < 250 || (w.classList.contains("floating") && height < 170));
    };
    // 접속하면 오른쪽 위에 놓고, 오답 메모지를 바로 아래에 붙인다 (docked).
    // 사용자가 위젯을 끌어서 옮기면 그때부터 메모지는 따로 논다
    const note = document.getElementById("w-notes");
    const NOTE_GAP = 20;
    let docked = false;
    const noteRoom = () => (docked && note ? note.offsetHeight + NOTE_GAP : 0);
    const dockNote = () => {
      if (!docked || !w.classList.contains("floating")) return;
      const p = w.parentElement;
      p.style.paddingTop = `${Math.max(0, w.offsetTop + w.offsetHeight + NOTE_GAP - p.offsetTop)}px`;
    };
    // 내용 높이에 맞춰 창 높이를 다시 잡는다 (화면을 넘으면 그만큼만, 붙어 있으면 메모지 자리는 남기고)
    const fitHeight = () => {
      if (!w.classList.contains("floating")) return;
      w.style.height = "auto";
      const want = w.offsetHeight;
      w.style.height = `${Math.max(120, Math.min(want, layerEl.clientHeight - w.offsetTop - noteRoom() - 8))}px`;
      clamp();
      dockNote();
    };
    const toggleFold = (on) => {
      folded = on;
      paintFold();
      fit();
      fitHeight();
      fit();
      save();
    };
    if (foldBtn) foldBtn.addEventListener("click", () => toggleFold(!folded));
    // 제목줄을 두 번 눌러도 간략히/자세히 전환
    bar.addEventListener("dblclick", (e) => { if (!e.target.closest("button")) toggleFold(!folded); });
    paintFold();
    fit();
    const float = (box) => {
      if (isPhone()) { fit(); return; }
      if (box && !box.width) box = null;   // 간략히 상태만 저장돼 있으면 자리는 기본값
      const r = w.getBoundingClientRect();
      const base = layerEl.getBoundingClientRect();
      docked = !box;
      // 처음 크기는 바로 아래 붙는 오답 메모지가 화면 안에 들어오게
      const room = layerEl.clientHeight - noteRoom() - 8 - (r.top - base.top);
      w.classList.add("floating");
      w.parentElement.classList.add("w-today-floating");
      w.style.left = `${box ? box.left : r.left - base.left}px`;
      w.style.top = `${box ? box.top : r.top - base.top}px`;
      w.style.width = `${box ? box.width : r.width}px`;
      w.style.height = `${box ? box.height : Math.max(200, Math.min(r.height, room))}px`;
      clamp();
      fit();
      dockNote();
    };
    const unfloat = () => {
      w.classList.remove("floating", "w-compact", "w-mini");
      w.parentElement.classList.remove("w-today-floating");
      w.parentElement.style.paddingTop = "";
      ["left", "top", "width", "height"].forEach(k => { w.style[k] = ""; });
      w.classList.toggle("w-compact", folded);
    };
    // 기본 자리(오른쪽 위 + 메모지 아래)로 되돌리기
    const dockDefault = () => {
      if (isPhone()) return;
      unfloat();
      float(null);
    };

    // 접속할 때마다 오른쪽 위 기본 자리에서 시작 (간략히 보기 여부만 기억)
    requestAnimationFrame(dockDefault);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (docked) dockDefault(); });
    const resetBtn = document.getElementById("btn-reset-icons");
    if (resetBtn) resetBtn.addEventListener("click", dockDefault);

    let drag = null;
    bar.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || e.target.closest("button") || isPhone()) return;
      if (!w.classList.contains("floating")) float();
      drag = { x: e.clientX, y: e.clientY, left: w.offsetLeft, top: w.offsetTop, moved: false };
      bar.setPointerCapture(e.pointerId);
      w.classList.add("dragging");
    });
    bar.addEventListener("pointermove", (e) => {
      if (!drag) return;
      if (!drag.moved && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) >= 4) {
        drag.moved = true;
        // 직접 옮기면 메모지와 떨어진다 (메모지는 지금 보이는 자리에 그대로 남는다)
        docked = false;
      }
      w.style.left = `${drag.left + e.clientX - drag.x}px`;
      w.style.top = `${drag.top + e.clientY - drag.y}px`;
      clamp();
    });
    const end = () => { if (drag) { drag = null; w.classList.remove("dragging"); save(); } };
    bar.addEventListener("pointerup", end);
    bar.addEventListener("pointercancel", end);

    // 오른쪽 아래 모서리(브라우저 기본 크기 조절)로 바꾼 크기도 기억하고 간략화 판단
    let saveTimer = null;
    if (window.ResizeObserver) new ResizeObserver(() => {
      if (!w.classList.contains("floating")) return;
      fit();
      dockNote();   // 붙어 있는 동안 크기가 바뀌면 메모지도 따라 내려가거나 올라온다
      clearTimeout(saveTimer);
      saveTimer = setTimeout(save, 300);
    }).observe(w);

    window.addEventListener("resize", () => {
      if (isPhone()) unfloat();
      else if (docked || !w.classList.contains("floating")) dockDefault();
      else clamp();
    });
  }

  /* 바탕화면 오답 메모지 · 깡교수님: 끌어서 원하는 자리로 옮기기 (원래 자리에서 얼마나 옮겼는지를 이 기기에 기억).
     휴대폰에서는 화면 흐름대로 쌓이므로 옮기지 않는다. ⊞ 버튼을 누르면 아이콘과 함께 원래 자리로 */
  const MOVE_KEY = "kkang_desk_moves_v1";
  const movedAt = new WeakMap();
  function justMoved(el) { return Date.now() - (movedAt.get(el) || 0) < 350; }
  function makeMovable(el, handles, name, { remember = true } = {}) {
    if (!el) return null;
    el.classList.add("desk-movable");
    const read = () => { try { return JSON.parse(localStorage.getItem(MOVE_KEY) || "{}") || {}; } catch (e) { return {}; } };
    const write = (all) => { try { localStorage.setItem(MOVE_KEY, JSON.stringify(all)); } catch (e) { /* 저장 못 해도 옮기기는 됨 */ } };
    // remember: false → 접속할 때마다 원래 자리에서 시작 (이번 접속 동안만 옮긴 자리 유지)
    if (!remember) { const all = read(); if (all[name]) { delete all[name]; write(all); } }
    let off = { x: 0, y: 0 };
    const apply = () => { el.style.translate = (off.x || off.y) ? `${off.x}px ${off.y}px` : ""; };
    // 화면(작업 표시줄 위) 밖으로 나가지 않게
    const clamp = () => {
      el.style.translate = "";
      const r = el.getBoundingClientRect();
      const bar = document.getElementById("xp-taskbar");
      const bottom = window.innerHeight - (bar ? bar.offsetHeight : 40);
      off.x = Math.max(8 - r.left, Math.min(window.innerWidth - 8 - r.right, off.x));
      off.y = Math.max(8 - r.top, Math.min(bottom - 8 - r.bottom, off.y));
      apply();
    };
    const restore = () => {
      const saved = isPhone() ? null : read()[name];
      off = saved ? { x: +saved.x || 0, y: +saved.y || 0 } : { x: 0, y: 0 };
      if (isPhone()) apply(); else clamp();
    };
    let drag = null;
    handles.filter(Boolean).forEach(h => {
      h.addEventListener("pointerdown", (e) => {
        if (e.button !== 0 || isPhone()) return;
        drag = { h, id: e.pointerId, sx: e.clientX, sy: e.clientY, ox: off.x, oy: off.y, moved: false };
        // 마우스를 빠르게 움직여 손잡이 밖으로 나가도 계속 따라오게 처음부터 잡아 둔다
        try { h.setPointerCapture(e.pointerId); } catch (err) { /* 무시 */ }
      });
      h.addEventListener("pointermove", (e) => {
        if (!drag || drag.h !== h) return;
        const dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
        if (!drag.moved) {
          if (Math.hypot(dx, dy) < 6) return;   // 살짝 누른 건 클릭으로
          drag.moved = true;
          el.classList.add("moving");
        }
        off.x = drag.ox + dx;
        off.y = drag.oy + dy;
        apply();
      });
      const end = () => {
        if (!drag || drag.h !== h) return;
        if (drag.moved) {
          el.classList.remove("moving");
          clamp();
          movedAt.set(el, Date.now());
          const all = read();
          all[name] = { x: Math.round(off.x), y: Math.round(off.y) };
          write(all);
        }
        drag = null;
      };
      h.addEventListener("pointerup", end);
      h.addEventListener("pointercancel", end);
      // 옮긴 직후의 클릭(메모지 열기 · 말풍선 토글)은 막는다
      h.addEventListener("click", (e) => { if (justMoved(el)) { e.stopImmediatePropagation(); e.preventDefault(); } }, true);
    });
    const reset = document.getElementById("btn-reset-icons");
    if (reset) reset.addEventListener("click", () => {
      const all = read();
      delete all[name];
      write(all);
      off = { x: 0, y: 0 };
      apply();
    });
    window.addEventListener("resize", restore);
    requestAnimationFrame(() => requestAnimationFrame(restore));
    // 크기가 바뀌는 요소는 바뀔 때마다 화면 안으로 다시 맞춘다
    return { restore, dragging: () => !!(drag && drag.moved) };
  }

  function setupDesktop() {
    const touch = window.matchMedia("(hover: none)").matches;
    setupDesktop.ready = true;
    decorateSky();
    setupTodayWidget();
    setupIconDrag();
    const noteEl = document.getElementById("w-notes");
    makeMovable(noteEl, [noteEl], "notes", { remember: false });   // 접속하면 오늘의 학습 바로 아래로
    // 깡교수님은 바탕화면(블러 처리되는 층) 밖, 창들보다 위에 둬서 창을 띄워도 표정이 선명하게 보이게 한다
    const coachEl = document.getElementById("desk-coach");
    if (coachEl && !isPhone()) {
      document.body.appendChild(coachEl);
      coachEl.classList.add("desk-coach-float");
    }
    makeMovable(document.getElementById("desk-coach"),
      [document.getElementById("desk-coach-bot"), document.getElementById("desk-coach-bubble")], "coach_float");   // 창 위로 꺼낸 뒤의 자리 (예전 'coach' 기록은 기준 위치가 달라 쓰지 않음)
    document.querySelectorAll(".desk-icon").forEach(icon => {
      // PC: 한 번 누르면 선택, 두 번 누르면 열기 / 터치 화면: 한 번 누르면 열기 (끌어서 옮긴 직후엔 열지 않음)
      icon.addEventListener("click", () => {
        if (iconJustDragged()) return;
        document.querySelectorAll(".desk-icon.selected").forEach(i => i.classList.remove("selected"));
        icon.classList.add("selected");
        if (touch || isPhone()) openFromDesktop(icon.dataset.open);
      });
      icon.addEventListener("dblclick", () => { if (!iconJustDragged()) openFromDesktop(icon.dataset.open); });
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
    // 바탕화면 깡교수님: 평소엔 말풍선을 숨겨 두고, 누를 때만 '지금 하고 있는 것'에 맞는 도움말을 띄운다
    coachBubble.hidden = true;
    coachBtn.addEventListener("click", () => {
      if (!coachBubble.hidden && coachBubble.dataset.by === "click") return hideCoachBubble();
      showCoachBubble(coachContextMessage(), 9000, "click");
    });
    coachBubble.addEventListener("click", () => hideCoachBubble());
    coachBtn.title = "눌러서 지금 상황에 맞는 도움말 보기 · 끌어서 옮기기";
    coachBtn.setAttribute("aria-label", "깡교수님 도움말 보기");
    document.querySelectorAll(".w-skill").forEach(el => el.addEventListener("click", () => openFromDesktop(el.dataset.open)));
    const wProject = document.getElementById("w-project");
    if (wProject) wProject.addEventListener("click", () => {
      if (wProject.dataset.project && typeof window.openTarget === "function") {
        window.openTarget({ kind: "project", id: wProject.dataset.project, step: wProject.dataset.step || null });
      } else {
        openFromDesktop("tab-nav-project");
      }
    });

    // 사용자 정보 · 오답 수가 바뀔 때마다 위젯을 다시 그린다 (하루 3제 진행은 app.js가 refreshDesktop을 직접 부름)
    const watchIds = ["streak-count-display", "user-tier-name", "wrong-note-count"];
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
  const setText = (id, value) => { const el = document.getElementById(id); if (el) el.textContent = value; };

  function refreshDesktop() {
    const st = appState();
    const user = st.user || {};
    setText("w-streak", `${user.streak || 0}일 연속`);
    const tier = (user.tier_name || "새싹 탐험가 (Lv.1)").replace(/\s*\((Lv\.\d+)\)/, " $1");
    const toNext = user.next_level_exp ? ` · 다음 레벨까지 ${Math.max(0, user.next_level_exp - (user.exp || 0))} EXP` : " · 최고 레벨!";
    setText("w-level", tier + (user.nickname ? toNext : ""));
    const fill = document.getElementById("w-exp-fill");
    const src = document.getElementById("user-exp-fill");
    if (fill && src) fill.style.width = src.style.width || "0%";

    // 하루 3제: 오늘 푼 문제 수 · 다음 할 일
    const home = st.home;
    const daily = home && home.daily;
    if (daily) {
      setText("w-continue-title", daily.completed ? `오늘의 3문제 완주! ✓ ${daily.correct} / ${daily.total}` : `오늘의 3문제 · ${daily.answered} / ${daily.total}`);
      setText("w-continue-sub", daily.completed
        ? (home.vocab.due ? `남는 시간엔 복습할 단어 ${home.vocab.due}개를 넘겨볼까요?` : "오늘 할 일 끝! 가상 프로젝트에 도전해봐요.")
        : "출근길 5분이면 끝나요. 단어 1 · 알고리즘 1 · 설계 1");
    }
    const openBtn = document.querySelector("#w-today .w-open");
    if (openBtn && daily) {
      const next = daily.completed ? (home.vocab.due ? ["tab-nav-vocab", "▶ 개념 단어장 복습"] : ["tab-nav-project", "▶ 가상 프로젝트 열기"]) : ["tab-nav-daily", "▶ 하루 3제 풀기"];
      openBtn.dataset.open = next[0];
      openBtn.textContent = next[1];
    }

    // 오답 메모지: 해결 안 된 오답의 개념 (중복 제거, 최대 4개)
    const notes = Array.isArray(st.wrongNotes) ? st.wrongNotes.filter(n => !n.is_resolved) : [];
    const concepts = [...new Set(notes.map(n => n.concept_tag || n.problem_title).filter(Boolean))];
    setText("w-notes-title", `복습할 오답 ${notes.length}개`);
    const list = document.getElementById("w-notes-list");
    if (list) {
      list.innerHTML = "";
      const items = concepts.length ? concepts.slice(0, 4) : ["아직 틀린 문제가 없어요. 좋아요!"];
      // 긴 항목은 CSS로 한 줄만 보이고(…), 마우스를 올리면 전체 내용이 뜬다
      items.forEach(c => { const li = document.createElement("li"); li.textContent = c; li.title = c; list.appendChild(li); });
      if (concepts.length > 4) { const li = document.createElement("li"); li.textContent = `그 밖에 ${concepts.length - 4}개 더`; list.appendChild(li); }
    }

    // 핵심 학습: 가상 프로젝트 이어서 하기 (Top-down 6단계 중 어디까지 했는지)
    const wp = document.getElementById("w-project");
    const cur = home && home.projects && home.projects.current;
    if (wp) {
      const NAMES = { brief: "① 의뢰서", blueprint: "② 설계도", code: "③ 전체 코드", core: "④ 핵심 코드", tasks: "⑤ 과제", final: "⑥ 완성 실행" };
      wp.dataset.project = cur ? cur.id : "";
      wp.dataset.step = cur ? (cur.next_step || "") : "";
      setText("w-project-title", cur ? cur.title : "Top-down 프로젝트 시작하기");
      setText("w-project-sub", cur ? `다음 단계: ${NAMES[cur.next_step] || "완성!"} · 눌러서 이어서 하기` : "완성된 프로그램부터 보고 거꾸로 배우는 코드깡의 핵심 학습이에요.");
      const dots = document.getElementById("w-project-dots");
      if (dots) {
        const done = cur ? cur.steps_done : [];
        dots.innerHTML = Object.keys(NAMES).map(s => `<i class="${done.includes(s) ? "on" : ""}"></i>`).join("") + (cur ? `<small>${done.length}/6</small>` : "");
      }
    }

    // 내 수준 (레벨 테스트 결과)
    const skill = document.getElementById("w-skill");
    if (skill) {
      const lv = { 1: "하", 2: "중", 3: "상" }[user.skill_level];
      skill.textContent = lv ? `내 수준: ${lv} · 맞춤 학습법 보기` : "레벨 테스트 보고 내 수준 확인하기";
      skill.classList.toggle("todo", !lv);
    }

    // 바탕화면 깡교수님 말풍선은 누를 때만 그 순간의 상황으로 만든다 (coachContextMessage) — 여기서는 갱신하지 않음
  }

  /* --------------------------------------------------------
     7. 깡교수님의 훈수 말풍선: 랜덤하게, 길어도 10분 안에 한 번은 포인터 옆에 따라붙는다
        내용은 '지금 보고 있는 창'과 '방금 틀린 개념'에 맞춰 바뀌고(동기화),
        바탕화면 깡교수님 말풍선에도 같은 내용이 뜬다.
     -------------------------------------------------------- */
  /* --------------------------------------------------------
     7-0. 바탕화면 깡교수님 말풍선
        - 처음 접속하면 인사 말풍선이 5초 동안 뜨고 닫힌다 (greetCoach)
        - 깡교수님을 누르면 '지금 보고 있는 창 · 학습 상태'에 맞는 도움말을 띄운다 (coachContextMessage)
     -------------------------------------------------------- */
  const PANE_LABEL = {
    "pane-daily": "하루 3제", "pane-vocab": "개념 단어장", "pane-project": "가상 프로젝트", "pane-algo": "알고리즘",
    "pane-ds": "자료구조", "pane-design": "설계 시뮬레이터", "pane-notes": "오답 노트", "pane-coach": "깡교수님 코치", "pane-room": "마이 룸"
  };
  // 창마다 '지금 할 일' 안내 (누를 때 첫 줄)
  const PANE_GUIDE = {
    "pane-project": "의뢰서 → 설계도 → 전체 코드 → 핵심 코드 → 과제 → 완성 실행 순서로 가면 돼요. 막힌 개념은 개념 단어장에 자동으로 모여요.",
    "pane-vocab": "카드를 눌러 뜻을 확인하고 '알았어요 / 몰라요'로 넘겨요. 틀린 개념 목록부터 복습하면 효과가 제일 좋아요.",
    "pane-daily": "단어 1 · 알고리즘 1 · 설계 1, 딱 3문제예요. 틀린 문제의 개념은 개념 단어장에 담아둘게요.",
    "pane-algo": "개념 → 퀴즈 → 따라가기 → 과제 순서예요. '따라가기'에서 값이 어떻게 바뀌는지 한 줄씩 보면 쉬워요.",
    "pane-ds": "직접 넣고 빼보는 시뮬레이션이 핵심이에요. 넣는 순서와 꺼내는 순서를 비교해 보세요.",
    "pane-design": "요구사항에서 '자주 하는 일'을 먼저 찾고, 그에 맞는 자료구조와 흐름 순서를 골라요.",
    "pane-notes": "틀린 문제를 다시 풀어 맞히면 해결 처리돼요. 메모를 남겨두면 다음 복습 때 도움이 돼요.",
    "pane-coach": "말로 설명하기는 정답보다 '왜 그런지'를 말하는 게 점수에 중요해요. 핵심 단어를 꼭 넣어보세요.",
    "pane-room": "학습하면 출석이 자동으로 인정되고 경험치가 쌓여요. 퀘스트를 다 하면 보상 상자도 열 수 있어요."
  };
  let coachHideTimer = null;
  function setCoachMsg(html) {
    const msg = document.getElementById("desk-coach-msg");
    if (msg) msg.innerHTML = html;
  }
  const AUTO_BUBBLE_MS = 2000;
  function showCoachBubble(html, ms = 5000, by = "auto") {
    const bubble = document.getElementById("desk-coach-bubble");
    if (!bubble) return;
    setCoachMsg(html);
    bubble.dataset.by = by;
    bubble.hidden = false;
    bubble.classList.remove("leaving");
    clearTimeout(coachHideTimer);
    // 깡교수님이 스스로 띄우는 말(인사 · 정답/오답 반응 · 난이도 제안 등)은 2초 뒤에 닫는다.
    // 직접 눌러서 연 도움말("click")만 읽을 시간을 넉넉히 둔다.
    if (by !== "click" && by !== "say" && by !== "ask") ms = AUTO_BUBBLE_MS;
    if (ms) coachHideTimer = setTimeout(hideCoachBubble, ms);
  }
  function hideCoachBubble() {
    const bubble = document.getElementById("desk-coach-bubble");
    if (!bubble || bubble.hidden) return;
    clearTimeout(coachHideTimer);
    bubble.classList.add("leaving");
    setTimeout(() => { bubble.hidden = true; bubble.classList.remove("leaving"); bubble.dataset.by = ""; }, reduceMotion() ? 0 : 250);
  }
  const escText = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  // 지금 상황에 맞는 도움말: ① 방금 틀린 개념 ② 보고 있는 창 ③ 바탕화면이면 오늘 할 일
  function coachContextMessage() {
    const st = appState();
    const user = st.user || {};
    const name = user.nickname ? `${escText(user.nickname)}님, ` : "";
    const pane = focusedPaneId();
    const recent = liveTip && Date.now() - liveTip.at < 10 * 60 * 1000 ? `<br><small>방금 막힌 부분: ${escText(liveTip.text)}</small>` : "";
    if (pane && PANE_GUIDE[pane]) {
      return `<strong>${PANE_LABEL[pane]}</strong><br>${PANE_GUIDE[pane]}${recent}`;
    }
    const home = st.home || {};
    const daily = home.daily;
    const notes = Array.isArray(st.wrongNotes) ? st.wrongNotes.filter(n => !n.is_resolved) : [];
    const concept = notes.map(n => n.concept_tag || n.problem_title).find(Boolean);
    const cur = home.projects && home.projects.current;
    let todo;
    if (recent) todo = `${name}방금 막힌 개념부터 볼까요?${recent}`;
    else if (daily && !daily.completed) todo = `${name}오늘의 <strong>하루 3제</strong>가 ${daily.total - daily.answered}문제 남았어요. 5분이면 끝나요!`;
    else if (cur) todo = `${name}<strong>${escText(cur.title)}</strong> 프로젝트를 이어서 해볼까요? 바탕화면 '가상 프로젝트'를 두 번 누르면 열려요.`;
    else if (concept) todo = `${name}<strong>${escText(concept)}</strong> 개념이 아직 헷갈려요. 개념 단어장의 틀린 개념에서 복습해요.`;
    else todo = `${name}오늘은 <strong>가상 프로젝트</strong>의 내 학습을 시작해 볼까요? 관심사에 맞는 프로젝트를 만들어 드려요.`;
    return todo;
  }
  // 로그인 직후 한 번: 인사 말풍선 5초
  function greetCoach() {
    const st = appState();
    const user = st.user || {};
    const name = user.nickname ? `${escText(user.nickname)}님, ` : "";
    // 연속 학습 일수에 따라 인사가 바뀐다 (2일째부터)
    const streak = user.streak || 0;
    let hello;
    // 연속 학습일은 오늘의 퀘스트(출석 · 하루 3제 완주 · 설계 채점)를 모두 끝낸 날만 늘어난다
    if (user.streak_done_today && streak >= 2) hello = `${name}오늘로 <strong>${streak}일째</strong> 연속이에요! 꾸준함이 최고예요`;
    else if (user.streak_done_today) hello = `${name}오늘의 퀘스트 완료! 오늘이 연속 학습일로 인정됐어요`;
    else if (streak >= 1) hello = `${name}오늘의 퀘스트 3개를 모두 끝내면 <strong>${streak + 1}일째</strong> 연속 학습일로 인정돼요!`;
    else hello = `어서 와요! ${name}오늘의 퀘스트 3개를 모두 끝내면 오늘이 연속 학습일로 인정돼요`;
    showCoachBubble(`${hello}<br><small>저를 누르면 지금 하는 것에 맞는 도움말을 알려줘요.</small>`, 6000, "greet");
  }

  // 창마다 그 화면에서 도움이 되는 훈수
  const CONTEXT_TIPS = {
    "pane-design": [
      "'○○로 찾는다'가 보이면 딕셔너리, '먼저 온 순서'면 큐, '최근 것부터'면 스택!",
      "흐름도 블록은 끌어서 옮길 수 있어요. 판단(마름모) 앞에 필요한 값이 준비됐는지 보세요.",
      "설계는 '무엇을 자주 하나?'부터. 찾기가 많은지, 넣고 빼기가 많은지 먼저 따져봐요.",
      "흐름도는 시작 → 입력 → 판단/처리 → 출력 → 끝. 이 뼈대부터 맞추면 반은 끝나요."
    ],
    "pane-vocab": [
      "뜻이 떠오르면 Space로 뒤집어 확인! 헷갈리면 솔직하게 '몰라요'가 더 빨리 외워져요.",
      "모르는 단어는 퀴즈·과제 화면의 버튼으로 '내 단어'에 넣어둘 수 있어요."
    ],
    "pane-project": [
      "모든 과제를 통과하면 ⑥ 완성 실행에서 내 코드가 합쳐진 프로그램을 돌려볼 수 있어요.",
      "막히는 핵심 코드 카드가 있으면 바로 아래 개념 버튼부터 눌러봐요. Top-down의 핵심이에요."
    ],
    "pane-algo": [
      "코드 쓰기 전에 흐름도부터. 말로 단계를 적으면 코드가 따라와요.",
      "이진 탐색은 정렬된 데이터에서만. 정렬부터 확인해요.",
      "재귀 함수엔 멈추는 조건(base case)이 꼭 있어야 해요."
    ],
    "pane-ds": [
      "자료구조는 '무엇을 자주 하는지'가 정해요. 찾기? 넣고 빼기? 중복 막기?",
      "리스트 맨 앞에서 꺼내는 pop(0)은 느려요. 큐가 필요하면 deque의 popleft()!"
    ],
    "pane-notes": [
      "오답 카드를 펼치면 '내 답이 왜 틀렸는지'가 나와요. 메모 한 줄이 기억을 오래 붙잡아요.",
      "같은 개념에서 두 번 틀렸다면, 단어장에 그 개념을 추가해두세요."
    ],
    "pane-coach": [
      "말로 설명할 땐 '정의 → 동작 → 예시 → 언제 쓰나' 순서가 가장 잘 들려요.",
      "레벨 테스트는 언제든 다시 볼 수 있어요. 실력이 늘면 한 번 더!"
    ]
  };
  // learn.js가 '방금 틀린 개념'을 알려주면 여기에 보관 → 커서 말풍선 · 바탕화면 깡교수님이 같이 쓴다
  let liveTip = null;
  function pushTip(text, { show = true } = {}) {
    if (!text) return;
    liveTip = { text, at: Date.now(), shown: 0 };
    refreshDesktop();
    if (show && tipsEnabled()) setTimeout(() => showTip(false, true), 1200);
  }
  function focusedPaneId() {
    const w = document.querySelector(".app-window.open.focused:not(.minimized)");
    return w && w.dataset.app;
  }
  const TIPS = [
    "if / for / while / def 줄 끝에는 콜론(:)! 그다음 줄은 4칸 들여쓰기.",
    "리스트는 0번부터! 길이가 3이면 마지막 칸은 [2], 또는 [-1]이에요.",
    "if 안에 = 하나? 그건 대입이에요. 같은지 비교는 == 로!",
    "print는 보여주기만, return은 값을 돌려주기. 과제 함수는 return!",
    "코드 쓰기 전에 흐름도부터. 말로 단계를 적으면 코드가 따라와요.",
    "'이름으로 찾기'가 많으면 딕셔너리, '먼저 온 순서'면 큐예요.",
    "중복을 없애고 싶다면? set() 한 번이면 끝!",
    "이진 탐색은 정렬된 데이터에서만. 정렬부터 확인해요.",
    "재귀 함수엔 멈추는 조건(base case)이 꼭 있어야 해요.",
    "막히면 힌트를 봐도 돼요. 부끄러운 거 아니에요.",
    "while문엔 꼭 탈출구를 만들어줘요. 조건이 언젠가 거짓이 되게!",
    "에러 메시지는 맨 아래 줄부터 읽으면 원인이 보여요.",
    "함수 하나 = 일 하나. 길어지면 쪼개는 게 좋은 설계예요.",
    "같은 줄을 10분째 보고 있다면… 물 한 잔 마시고 오기!",
    "하루 3제만 해도 일주일이면 21문제예요. 꾸준함이 이겨요.",
    "외운 단어는 1일 → 3일 → 7일 뒤에 다시 나와요. 잊기 전에 복습!"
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
    // 1) 방금 틀린 개념 (최근 10분, 최대 2번까지 다시 짚어준다)
    if (liveTip && Date.now() - liveTip.at < 10 * 60 * 1000 && liveTip.shown < 2) {
      liveTip.shown += 1;
      return liveTip.text;
    }
    // 2) 지금 화면에 노란 오답 줄이 있으면 그 얘기부터
    const err = document.querySelector(".app-window.open:not(.minimized) .err-bubble-title");
    if (err && Math.random() < 0.6) return `노란 줄 보이죠? "${err.textContent}" — 거기부터 고쳐봐요.`;
    // 3) 지금 보고 있는 창에 맞는 훈수
    const ctx = CONTEXT_TIPS[focusedPaneId()];
    const pool = ctx && Math.random() < 0.7 ? ctx : TIPS;
    let tip;
    do { tip = pool[Math.floor(Math.random() * pool.length)]; } while (tip === lastTip && pool.length > 1);
    lastTip = tip;
    return tip;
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
  function showTip(force, urgent) {
    const tip = document.getElementById("cursor-tip");
    if (!tip || (!force && (!tipsEnabled() || document.hidden))) return scheduleTip();
    // 최근 1분 동안 마우스를 안 움직였으면(자리 비움) 조금 있다가 다시 시도
    if (!force && !urgent && Date.now() - pointer.at > 60 * 1000) { tipTimer = setTimeout(() => showTip(false), 20 * 1000); return; }
    const text = pickTip();
    document.getElementById("cursor-tip-text").textContent = text;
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
    // 숨긴 상단 메뉴의 사용자 정보(프로필 사진·오늘의 학습)를 작업 표시줄로 옮긴다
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

  /* --------------------------------------------------------
     코드깡 끄기 (시작 창의 [⏻ 종료하기]): 윈도우 XP의 '컴퓨터 끄기'처럼
     끄기 → 종료 화면 → 창 닫기 시도 (브라우저가 막으면 "이제 창을 닫아도 돼요" 화면) / 다시 시작 → 새로고침
     -------------------------------------------------------- */
  function openShutdown() {
    document.querySelectorAll(".modal-overlay.open").forEach(m => m.classList.remove("open"));
    let box = document.getElementById("kkang-shutdown");
    if (!box) {
      box = document.createElement("div");
      box.id = "kkang-shutdown";
      box.className = "kkang-shutdown";
      document.body.appendChild(box);
    }
    box.innerHTML = `
      <div class="kkang-off-dialog" role="dialog" aria-modal="true" aria-labelledby="kkang-off-title">
        <div class="kkang-off-head"><span id="kkang-off-title">코드깡 끄기</span><svg data-px="bot" width="34" height="34" aria-hidden="true"></svg></div>
        <div class="kkang-off-body">
          <button type="button" class="kkang-off-btn restart" data-off="restart"><span aria-hidden="true">🔄</span>다시 시작</button>
          <button type="button" class="kkang-off-btn off" data-off="off"><span aria-hidden="true">⏻</span>끄기</button>
        </div>
        <div class="kkang-off-foot"><button type="button" class="btn btn-secondary" data-off="cancel">취소</button></div>
      </div>`;
    box.hidden = false;
    drawAllPixels(box);
    const close = () => { box.hidden = true; document.removeEventListener("keydown", onKey); };
    const onKey = (e) => { if (e.key === "Escape") close(); };
    document.addEventListener("keydown", onKey);
    box.querySelector('[data-off="cancel"]').addEventListener("click", close);
    box.querySelector('[data-off="restart"]').addEventListener("click", () => location.reload());
    box.querySelector('[data-off="off"]').addEventListener("click", () => { document.removeEventListener("keydown", onKey); powerOff(box); });
    box.querySelector('[data-off="off"]').focus();
  }
  function powerOff(box) {
    box.innerHTML = `<div class="kkang-off-screen"><svg data-px="bot_worried" width="96" height="96" aria-hidden="true"></svg><p>코드깡을 종료하는 중...</p></div>`;
    drawAllPixels(box);
    setTimeout(() => {
      try { window.close(); } catch (e) { /* 브라우저가 막으면 아래 화면 */ }
      // 스크립트로 연 창이 아니면 브라우저가 닫지 못하게 막는다 → 꺼진 화면을 보여준다
      setTimeout(() => {
        box.innerHTML = `<div class="kkang-off-screen dark"><p>코드깡이 종료되었어요.<br><small>이제 이 탭을 닫아도 돼요.</small></p>
          <button type="button" class="kkang-power" aria-label="코드깡 다시 켜기"><span aria-hidden="true">⏻</span> 다시 켜기</button></div>`;
        box.querySelector(".kkang-power").addEventListener("click", () => location.reload());
        box.querySelector(".kkang-power").focus();
      }, 300);
    }, reduceMotion() ? 300 : 1600);
  }
  document.addEventListener("click", (e) => { if (e.target.closest("#btn-shutdown")) openShutdown(); });

  // 서버가 채점한 답(정답 여부 correct / passed)이 오면 화면 가운데 임팩트. 화면 코드가 이미 띄웠으면 겹치지 않는다
  window.addEventListener("kkang:api", (e) => {
    const d = e.detail || {};
    const data = d.data;
    if (!data || d.method === "GET" || /placement|level|auth|speech/.test(d.path || "")) return;
    const ok = typeof data.correct === "boolean" ? data.correct : typeof data.passed === "boolean" ? data.passed : null;
    if (ok === null) return;
    setTimeout(() => {
      if (Date.now() - lastImpact < 700) return;
      if (ok) impact("good", "CLEAR!", "정답이에요!");
      else impact("bad", "TRY AGAIN", "다시 생각해 봐요");
    }, 120);
  });

  window.CcleCcleUI = { greetCoach, showCoachBubble, hideCoachBubble, fx, markError, clearError, setEditorTheme, setSiteTheme, drawAllPixels, drawPixels, openWindow: openWin,
                        buddyNames: Object.keys(BUDDY_COLORS).map(n => `buddy_${n}`),
                        refreshDesktop, pushTip };

  document.addEventListener("DOMContentLoaded", () => {
    setupWindows();
    // 예전 앱 모드(탭) 설정이 남아 있으면 지운다
    try { localStorage.removeItem("kkang_ui_mode"); } catch (e) { /* 무시 */ }
    drawAllPixels();
    watchCoachMood();
    setupThemeToggles();
    setupTaskbar();
    setupDesktop();
    setupCursorTips();
  });
})();
