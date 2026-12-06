// src/js/onboarding.js - 첫 회원가입 튜토리얼 + 가입 직후 맞춤 설정 흐름
//
//   회원가입 → ① 코드깡 소개·사용법 튜토리얼 → ② 레벨 테스트 → ③ 관심사 고르기 → ④ 가상 프로젝트(관심사 맞춤) 열기
//
// - 튜토리얼은 작업 표시줄의 ❓ 버튼으로 언제든 다시 볼 수 있다 (그때는 ②~④로 이어지지 않음)
// - 관심사를 고르지 않으면 AI가 랜덤 주제로 프로젝트를 만든다 (POST /api/user/interest 에 null)

const TUTORIAL_SLIDES = [
  {
    px: "bot", tag: "코드깡에 오신 걸 환영해요!",
    title: "큰 그림부터 보고 거꾸로 배우는 파이썬",
    text: "코드깡은 <strong>완성된 프로젝트</strong>를 먼저 보고, 그 안에 쓰인 개념을 거꾸로 채워 가는 <strong>탑다운 코딩 학습</strong> 서비스예요.",
    points: [
      ["📖", "빈 화면에서 정답 코드를 짜는 대신, 코드를 <strong>읽고 이해하는 힘</strong>을 길러요"],
      ["⏱️", "한 번에 1~3분, 퀴즈 · 빈칸 채우기로 가볍게"],
      ["🤖", "AI 깡교수님이 내 수준 · 관심사 · 틀린 개념에 맞춰 문제를 만들어요"]
    ]
  },
  {
    px: "folder", tag: "핵심 학습",
    title: "가상 프로젝트",
    text: "내 <strong>관심사</strong>를 주제로 AI가 프로젝트를 만들어 줘요. 6단계로 한 걸음씩 따라가요.",
    steps: ["의뢰서", "설계도", "전체 코드", "핵심 코드", "과제", "완성 실행"],
    points: [
      ["🎯", "관심사가 없으면 깡교수님이 랜덤 주제로 골라요"],
      ["🧩", "핵심 알고리즘 부분에서 바로 퀴즈 · 빈칸 채우기"]
    ]
  },
  {
    px: "cards", tag: "복습",
    title: "개념 단어장",
    text: "퀴즈나 과제에서 <strong>틀린 개념은 단어장에 자동으로 모여요.</strong> 나만의 오답 노트 역할을 해요.",
    points: [
      ["❗", "'틀린 개념' 목록에서 몇 번 틀렸는지, 어디서 틀렸는지 보여줘요"],
      ["🔁", "카드를 넘기며 '알았어요 / 몰라요'로 복습 — 1일 → 3일 → 7일 간격으로 다시 나와요"],
      ["＋", "모르는 단어는 직접 추가하면 AI가 설명을 만들어 줘요"]
    ]
  },
  {
    px: "mic", tag: "매일 조금씩",
    title: "하루 3제 · 말로 설명하기",
    text: "출근길 5분, <strong>하루 3제</strong>로 단어 · 알고리즘 · 설계를 한 문제씩 풀어요.",
    points: [
      ["🎤", "깡교수님 코치의 <strong>말로 설명하기</strong>: 개념을 내 말로 설명하면 AI가 100점 만점으로 채점"],
      ["🔥", "학습하면 출석이 자동으로 인정되고 연속 학습일이 쌓여요"]
    ]
  },
  {
    px: "house", tag: "사용법",
    title: "바탕화면처럼 쓰면 돼요",
    text: "윈도우 XP처럼 생긴 화면이에요.",
    points: [
      ["🖱️", "바탕화면 아이콘을 <strong>두 번 누르면</strong> 창이 열려요. 여러 창을 동시에 띄우고 끌어서 옮길 수 있어요"],
      ["🤖", "왼쪽 아래 <strong>깡교수님</strong>을 누르면 지금 하는 것에 맞는 도움말을 보여줘요"],
      ["💬", "작업 표시줄의 <strong>깡교수님 멘토</strong>로 언제든 질문할 수 있어요"],
      ["❓", "이 설명은 작업 표시줄의 ❓ 버튼으로 다시 볼 수 있어요"]
    ]
  },
  {
    px: "star", tag: "준비 완료!",
    title: "나에게 맞춰 시작해요",
    text: "두 가지만 알려주면 깡교수님이 딱 맞는 프로젝트를 준비해요.",
    flow: [["🎯", "레벨 테스트", "약 3분 · 9문제"], ["❤️", "관심사 고르기", "최대 3개 · 건너뛰면 랜덤"], ["📁", "맞춤 가상 프로젝트", "관심사 주제로 시작"]]
  }
];

const TUTORIAL = { idx: 0, onboarding: false, onDone: null };

function openTutorial({ onboarding = false, onDone = null } = {}) {
  TUTORIAL.idx = 0;
  TUTORIAL.onboarding = onboarding;
  TUTORIAL.onDone = onDone;
  document.getElementById("tutorial-modal").classList.add("open");
  renderTutorial();
  setTimeout(() => { const b = document.querySelector('#tutorial-modal [data-act="next"]'); if (b) b.focus(); }, 50);
}

function closeTutorial(completed) {
  document.getElementById("tutorial-modal").classList.remove("open");
  const cb = TUTORIAL.onDone;
  TUTORIAL.onDone = null;
  if (cb) cb(completed);
}

function renderTutorial() {
  const s = TUTORIAL_SLIDES[TUTORIAL.idx];
  const last = TUTORIAL.idx === TUTORIAL_SLIDES.length - 1;
  const body = document.getElementById("tutorial-body");
  body.innerHTML = `
    <div class="tut-slide">
      <div class="tut-art"><svg data-px="${s.px}" aria-hidden="true"></svg></div>
      <div class="tut-main">
        <span class="tut-tag">${s.tag}</span>
        <h3 class="tut-title" id="tutorial-slide-title">${s.title}</h3>
        <p class="tut-text">${s.text}</p>
        ${s.steps ? `<ol class="tut-steps">${s.steps.map((x, i) => `<li><b>${"①②③④⑤⑥"[i]}</b>${x}</li>`).join("")}</ol>` : ""}
        ${s.points ? `<ul class="tut-points">${s.points.map(([ic, t]) => `<li><span class="tut-ic" aria-hidden="true">${ic}</span><span>${t}</span></li>`).join("")}</ul>` : ""}
        ${s.flow ? `<ol class="tut-flow">${s.flow.map(([ic, t, sub]) => `<li><span class="tut-ic" aria-hidden="true">${ic}</span><strong>${t}</strong><small>${sub}</small></li>`).join("")}</ol>` : ""}
      </div>
    </div>`;
  if (window.CcleCcleUI) CcleCcleUI.drawAllPixels(body);

  document.getElementById("tutorial-dots").innerHTML = TUTORIAL_SLIDES.map((_, i) =>
    `<button type="button" class="tut-dot ${i === TUTORIAL.idx ? "on" : ""}" data-go="${i}" aria-label="${i + 1}번째 설명" ${i === TUTORIAL.idx ? 'aria-current="step"' : ""}></button>`).join("");
  document.querySelectorAll("#tutorial-dots [data-go]").forEach(b => b.addEventListener("click", () => { TUTORIAL.idx = Number(b.dataset.go); renderTutorial(); }));

  document.getElementById("tutorial-count").textContent = `${TUTORIAL.idx + 1} / ${TUTORIAL_SLIDES.length}`;
  const prev = document.querySelector('#tutorial-modal [data-act="prev"]');
  const next = document.querySelector('#tutorial-modal [data-act="next"]');
  const skip = document.querySelector('#tutorial-modal [data-act="skip"]');
  prev.disabled = TUTORIAL.idx === 0;
  next.textContent = last ? (TUTORIAL.onboarding ? "레벨 테스트 시작 ▶" : "시작하기 ▶") : "다음 ▶";
  skip.textContent = TUTORIAL.onboarding ? "설명 건너뛰기" : "닫기";
  skip.hidden = last && !TUTORIAL.onboarding;
}

function setupTutorialUI() {
  const modal = document.getElementById("tutorial-modal");
  if (!modal) return;
  modal.querySelector('[data-act="prev"]').addEventListener("click", () => { if (TUTORIAL.idx > 0) { TUTORIAL.idx -= 1; renderTutorial(); } });
  modal.querySelector('[data-act="next"]').addEventListener("click", () => {
    if (TUTORIAL.idx < TUTORIAL_SLIDES.length - 1) { TUTORIAL.idx += 1; renderTutorial(); }
    else closeTutorial(true);
  });
  modal.querySelector('[data-act="skip"]').addEventListener("click", () => closeTutorial(false));
  document.getElementById("btn-close-tutorial").addEventListener("click", () => closeTutorial(false));
  document.addEventListener("keydown", (e) => {
    if (!modal.classList.contains("open")) return;
    if (e.key === "ArrowRight") modal.querySelector('[data-act="next"]').click();
    else if (e.key === "ArrowLeft") modal.querySelector('[data-act="prev"]').click();
    else if (e.key === "Escape") closeTutorial(false);
  });
  const trayBtn = document.getElementById("btn-tutorial");
  if (trayBtn) trayBtn.addEventListener("click", () => openTutorial());
}

// 회원가입 직후: 튜토리얼 → 레벨 테스트 → 관심사 → 맞춤 가상 프로젝트
function startOnboarding() {
  openTutorial({
    onboarding: true,
    onDone: () => openPlacement(true, {
      onboarding: true,
      onDone: () => openInterestPicker({
        onboarding: true,
        onDone: () => finishOnboarding()
      })
    })
  });
}

function finishOnboarding() {
  const topics = userInterests(STATE.user);
  showToast(topics.length
    ? `🎯 준비 끝! <strong>${escapeHtml(topics.join(", "))}</strong> 주제로 가상 프로젝트를 만들어 볼까요?`
    : "🎲 준비 끝! 깡교수님이 랜덤 주제로 가상 프로젝트를 만들어 드려요.", "success", 5000);
  if (typeof openPane === "function") openPane("tab-nav-project");
  if (window.CcleCcleUI && CcleCcleUI.refreshDesktop) CcleCcleUI.refreshDesktop();
  if (window.CcleCcleUI && CcleCcleUI.greetCoach) setTimeout(() => CcleCcleUI.greetCoach(), 600);
}
