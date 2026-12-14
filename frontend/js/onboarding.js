// src/js/onboarding.js - 첫 회원가입 튜토리얼 + 가입 직후 맞춤 설정 흐름
//
//   회원가입 → ① 코드깡 소개·사용법 튜토리얼 → ② 레벨 테스트 → ③ 관심사 고르기 → ④ 가상 프로젝트(관심사 맞춤) 열기
//
// - 튜토리얼은 작업 표시줄의 버튼으로 언제든 다시 볼 수 있다 (그때는 ②~④로 이어지지 않음)
// - 관심사는 나중에 프로필 > 정보 변경에서 바꿀 수 있다 (POST /api/user/interest)

const TUTORIAL_SLIDES = [
  {
    px: "bot", tag: "코드깡에 오신 걸 환영해요!",
    title: "큰 그림부터 보고 거꾸로 배우는 파이썬",
    text: "코드깡은 <strong>완성된 프로젝트</strong>를 먼저 보고, 그 안에 쓰인 개념을 거꾸로 채워 가는 <strong>탑다운 코딩 학습</strong> 서비스예요.",
    points: [
      ["", "빈 화면에서 정답 코드를 짜는 대신, 코드를 <strong>읽고 이해하는 힘</strong>을 길러요"],
      ["", "한 번에 1~3분, 퀴즈 · 빈칸 채우기 · 짧은 과제로 가볍게"],
      ["", "AI 깡교수님이 내 <strong>수준</strong> · <strong>관심사</strong> · <strong>틀린 개념</strong>에 맞춰 학습을 준비해요"]
    ]
  },
  {
    px: "folder", tag: "핵심 학습",
    title: "가상 프로젝트",
    text: "가상 프로젝트 창은 <strong>내 학습 · 종합 실습 · 보관함</strong> 탭 3개로 나뉘어 있어요.",
    points: [
      ["", "<strong>내 학습</strong>: 내 수준에 맞는 문제 방식 하나로 매일 공부해요 (다음 장에서 자세히)"],
      ["", "<strong>종합 실습</strong>: 의뢰서 → 설계도 → 전체 코드 → 핵심 코드 → 과제 → 완성 실행, 6단계로 프로젝트 하나를 끝까지 만들어 봐요"],
      ["", "<strong>보관함</strong>: 보관하거나 진행 중인 AI 맞춤 프로젝트가 모여요. 보관은 <strong>최대 10개</strong>, 넘으면 깡교수님이 오래된 것을 지울지 물어봐요. 카드의 <strong>✕</strong>로 직접 삭제도 돼요"]
    ]
  },
  {
    px: "blueprint", tag: "내 학습",
    title: "수준에 맞춰 난이도를 골라요",
    text: "레벨 테스트 결과가 <strong>내 수준</strong>이 되고, <strong>난이도 버튼</strong>으로 다른 수준도 볼 수 있어요. 하던 것은 노란 <strong>이어서 하기</strong>에서 바로 이어요.",
    flow: [
      ["", "초급", "빈칸 맞추기"],
      ["", "중급", "함수 만들기"],
      ["", "고급", "AI 맞춤 프로젝트"]
    ],
    points: [
      ["", "<strong>관심 개념 선택</strong>: 연습하고 싶은 개념을 최대 3개 골라 두면 문제를 만들 때 반영해요"]
    ]
  },
  {
    px: "chart", tag: "개념 익히기",
    title: "알고리즘 · 자료구조 퀴즈 · 설계 시뮬레이터",
    text: "개념 → 흐름도 → 따라가기 → 핵심 코드 → 퀴즈 → 과제 순서로 하나의 개념을 끝까지 익혀요.",
    points: [
      ["", "막히면 힌트 3단계: <strong>방향 잡기</strong> → <strong>개념</strong> → <strong>자세히</strong> (힌트는 문제 아래에 있어요)"],
      ["", "채점하면 항목별 점수 · 고칠 줄 · 더 나은 방법 · 부족한 개념까지 보여줘요"],
      ["", "설계 시뮬레이터는 결정을 고르고, 흐름도 블록을 <strong>끌어서</strong> 순서대로 놓아요"]
    ]
  },
  {
    px: "cards", tag: "복습",
    title: "개념 단어장 · 오답 노트",
    text: "<strong>틀린 개념은 단어장에 자동으로 모이고</strong>, 틀린 문제는 오답 노트에 쌓여요.",
    points: [
      ["", "카드를 넘기며 헷갈리면 <strong>다시보기</strong> → '다시 볼 단어'에 저장, 외웠으면 <strong>외웠어요</strong> → '외운 단어'"],
      ["", "탭: <strong>카드 외우기 · 뜻 보고 고르기 · 내 단어</strong> / 필터: 모아 보기(전체 · 틀린 개념 · 다시 볼 단어 · 외운 단어) · 분류"],
      ["＋", "<strong>＋ 내 단어 추가</strong>로 모르는 단어를 담아요. 문제를 틀렸을 때 나오는 버튼으로도 바로 담을 수 있어요"]
    ]
  },
  {
    px: "star", tag: "매일 조금씩",
    title: "하루 3제 · 오늘의 퀘스트",
    text: "출근길 5분, <strong>하루 3제</strong>로 매일 세 문제를 풀어요. 마이 룸의 <strong>오늘의 퀘스트</strong> 3개를 모두 끝내면 연속 학습일이 1일 늘어요.",
    points: [
      ["", "퀘스트: 출석(첫 문제 풀기) · 하루 3제 완주 · 설계 1번 채점받기 → 보상 상자 +20 EXP"],
      ["", "하루 한 번, 그날 <strong>첫 문제를 맞히면</strong> 출석 방어권을 받아요(최대 2개). 하루를 빠져도 연속 기록을 지켜줘요"],
      ["", "마이 룸에서 출석 달력 · 주간 리그 · 호칭도 볼 수 있어요"]
    ]
  },
  {
    px: "mic", tag: "깡교수님 코치",
    title: "내 수준 · 말로 설명하기",
    text: "깡교수님 코치 창에서 <strong>내 수준과 맞춤 학습법</strong>을 보고, 개념을 <strong>내 말로 설명</strong>해 봐요.",
    points: [
      ["", "수준(초급 · 중급 · 고급)은 직접 바꿀 수 있고, 잘 풀면 깡교수님이 난이도 조정을 제안해요"],
      ["", "말로 설명하기는 AI가 100점 만점으로 채점하고, 지난 답변 기록도 남아요"]
    ]
  },
  {
    px: "house", tag: "사용법",
    title: "바탕화면처럼 쓰면 돼요",
    text: "윈도우 XP처럼 생긴 화면이에요.",
    points: [
      ["", "바탕화면 아이콘을 <strong>두 번 누르면</strong> 창이 열려요. 창은 끌어서 옮기고, 가장자리를 끌어 크기를 바꿔요"],
      ["", "<strong>시작</strong>을 누르면 오늘의 학습 리포트가 열려요. <strong>하다 만 학습</strong>도 여기서 바로 이어서 해요"],
      ["", "왼쪽 아래 <strong>깡교수님</strong>을 누르면 지금 하는 것에 맞는 도움말을 보여줘요"],
      ["", "공부하며 나오는 안내는 <strong>깡교수님 말풍선</strong>으로, 설정 변경 · 보상 알림은 <strong>오른쪽 아래</strong>에 떠요"],
      ["", "작업 표시줄: ❓ 이 설명 다시 보기 · 💬 훈수 말풍선 켜기/끄기 · 낮/밤 테마"]
    ]
  },
  {
    px: "blueprint", tag: "준비 완료!",
    title: "나에게 맞춰 시작해요",
    text: "두 가지만 알려주면 깡교수님이 딱 맞는 프로젝트를 준비해요.",
    flow: [["", "레벨 테스트", "약 3분 · 건너뛰고 수준 직접 고르기도 가능"], ["", "관심사 고르기", "최대 3개 · 프로필 > 정보 변경에서 언제든 바꿔요"], ["", "맞춤 가상 프로젝트", "관심사 주제로 시작"]]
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
    ? `준비 끝! <strong>${escapeHtml(topics.join(", "))}</strong> 주제로 가상 프로젝트를 만들어 볼까요?`
    : "준비 끝! 깡교수님이 랜덤 주제로 가상 프로젝트를 만들어 드려요.", "success", 5000);
  if (typeof openPane === "function") openPane("tab-nav-project");
  if (window.CcleCcleUI && CcleCcleUI.refreshDesktop) CcleCcleUI.refreshDesktop();
  if (window.CcleCcleUI && CcleCcleUI.greetCoach) setTimeout(() => CcleCcleUI.greetCoach(), 600);
}
