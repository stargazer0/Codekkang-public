"use strict";

const byId = (id) => document.getElementById(id);
const sections = ["welcome", "registration", "placement", "assignment", "lesson", "words", "review", "recommendation"];
const levels = {beginner: "입문", basic: "기초", intermediate: "중급"};
let learner, project, placement, pendingAnswer, pendingPlacement, recommendation;
let busy = false;

function show(section) {
  for (const id of sections) byId(id).hidden = id !== section;
  byId("logout").hidden = section === "welcome" || section === "registration";
  byId("study-nav").hidden = !learner?.projectSlug || byId("logout").hidden;
  byId("message").textContent = "";
  const heading = byId(section).querySelector("h1");
  heading.tabIndex = -1;
  heading.focus();
}

function clearAccount() {
  learner = project = placement = pendingAnswer = pendingPlacement = recommendation = null;
  for (const id of ["past-projects", "word-list", "review-list", "recommended-reason"]) byId(id).replaceChildren();
  byId("register-form").reset();
  byId("login-form").reset();
}

async function request(path, body, method = "POST") {
  const options = {cache: "no-store", credentials: "same-origin"};
  if (body !== undefined) {
    options.method = method;
    options.headers = {"Content-Type": "application/json", "X-Codekkang-Request": "1"};
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  if (!response.ok) {
    if (response.status === 401) {
      if (path.endsWith("/login")) throw new Error("아이디와 비밀번호를 확인해 주세요.");
      clearAccount();
      show("welcome");
      throw new Error("다시 로그인해 주세요.");
    }
    if (path.endsWith("/register")) {
      if (response.status === 409) throw new Error("이미 사용 중인 아이디입니다.");
      if (response.status === 422) throw new Error("아이디와 비밀번호의 입력 조건을 확인해 주세요.");
    }
    if (response.status === 422) throw new Error("답의 형식과 선택한 항목을 확인해 주세요.");
    const error = new Error("요청을 완료하지 못했습니다. 다시 시도해 주세요.");
    error.status = response.status;
    throw error;
  }
  return response.status === 204 ? null : response.json();
}

function setBusy(value) {
  busy = value;
  for (const button of document.querySelectorAll("button")) button.disabled = value;
}

function listen(element, eventName, handler) {
  element.addEventListener(eventName, async (event) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    byId("message").textContent = "";
    try {
      await handler();
    } catch (error) {
      byId("message").textContent = error instanceof TypeError
        ? "서버에 연결할 수 없습니다. 다시 시도해 주세요." : error.message;
    } finally {
      setBusy(false);
    }
  });
}

function action(id, eventName, handler) {
  listen(byId(id), eventName, handler);
}

function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

function button(text, handler) {
  const node = element("button", text);
  node.type = "button";
  node.className = "secondary";
  listen(node, "click", handler);
  return node;
}

function submissionKey() {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  // crypto.getRandomValues also works on HTTP classroom installations.
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

function retryableSubmission(previous, fields) {
  const intent = JSON.stringify(fields);
  if (previous && previous.intent === intent) return previous;
  return {intent, body: {...fields, submissionKey: submissionKey()}};
}

function metadata(isSample, version) {
  return (isSample ? "임시 샘플 · " : "") + "버전 " + version;
}

async function showAssignment(user, result) {
  learner = user;
  byId("assignment-title").textContent = user.projectSlug ? "내 프로젝트" : "수준 평가";
  byId("learner").textContent = user.username + (user.projectSlug
    ? "님의 학습을 이어가세요." : "님, 수준 평가를 마치면 프로젝트가 배정됩니다.");
  byId("open-project").textContent = user.projectSlug ? "배정된 프로젝트 열기" : "수준 평가 열기";
  byId("placement-result").hidden = !result;
  if (result) {
    byId("placement-result").textContent = "평가 결과 " + result.score + "/" + result.maxScore
      + "점 · " + levels[result.level] + " 수준 · 배정 프로젝트 버전 " + result.projectVersion;
  }
  show("assignment");
  const past = byId("past-projects");
  past.replaceChildren();
  if (user.projectSlug) {
    const previous = await request("/api/my-projects/previous");
    if (previous.length) {
      past.append(element("h2", "이전에 학습한 프로젝트"));
      for (const p of previous) past.append(button(p.title + " · 버전 " + p.version, () => openProject(p.slug, p.version)));
    }
  }
}

async function enterAccount(user) {
  await showAssignment(user);
  if (!user.projectSlug) await openPlacement();
}

function choices(name, items) {
  return items.map((choice, index) => {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "radio";
    input.name = name;
    input.value = String(index);
    input.required = true;
    label.append(input, " " + choice);
    return label;
  });
}

async function openPlacement() {
  placement = await request("/api/placement");
  pendingPlacement = null;
  byId("placement-title").textContent = placement.title;
  byId("placement-meta").textContent = metadata(placement.isSample, placement.version);
  byId("placement-questions").replaceChildren(...placement.questions.map((question, index) => {
    const group = document.createElement("fieldset");
    const prompt = document.createElement("legend");
    prompt.textContent = (index + 1) + ". " + question.prompt;
    group.append(prompt, ...choices(question.id, question.choices));
    return group;
  }));
  show("placement");
}

action("register-toggle", "click", () => show("registration"));
action("login-toggle", "click", () => {
  byId("register-form").reset();
  show("welcome");
});

for (const route of ["login", "register"]) {
  const id = route + "-form";
  action(id, "submit", async () => {
    const form = byId(id);
    const user = await request("/api/auth/" + route, Object.fromEntries(new FormData(form)));
    form.reset();
    await enterAccount(user);
  });
}

action("placement-form", "submit", async () => {
  const fields = new FormData(byId("placement-form"));
  const answers = Object.fromEntries(placement.questions.map((q) => [q.id, Number(fields.get(q.id))]));
  pendingPlacement = retryableSubmission(pendingPlacement, {version: placement.version, answers});
  let result;
  try {
    result = await request("/api/placement/attempts", pendingPlacement.body);
  } catch (error) {
    if (error.status !== 409) throw error;
    // A different tab may already have enrolled this learner or the form may have changed.
    await enterAccount(await request("/api/auth/me"));
    byId("message").textContent = learner.projectSlug
      ? "저장된 프로젝트 배정을 불러왔습니다." : "현재 수준 평가를 다시 불러왔습니다.";
    return;
  }
  pendingPlacement = null;
  await showAssignment({...learner, projectSlug: result.projectSlug}, result);
});

action("logout", "click", async () => {
  await request("/api/auth/logout", {});
  clearAccount();
  show("welcome");
});

function showProgress(progress) {
  byId("progress").textContent = "점수 " + progress.score + "점 · 진도 " + progress.completed + "/" + progress.total
    + (progress.completed === progress.total ? " · 학습 완료" : "");
}

function renderQuiz(quiz) {
  const inputs = byId("choices");
  inputs.replaceChildren();
  byId("prompt").textContent = quiz.prompt;
  if (quiz.kind === "blank") {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.name = "answer";
    input.required = true;
    input.maxLength = 255;
    input.autocomplete = "off";
    input.spellcheck = false;
    label.append("빈칸에 들어갈 답 (대소문자 구분, 앞뒤 공백 제외)", input);
    inputs.append(label);
  } else if (quiz.kind === "order") {
    const instruction = document.createElement("p");
    instruction.textContent = "각 순서에 들어갈 항목을 한 번씩 선택하세요.";
    inputs.append(instruction);
    quiz.choices.forEach((_, position) => {
      const label = document.createElement("label");
      const select = document.createElement("select");
      select.name = "order";
      select.required = true;
      select.add(new Option("항목 선택", ""));
      quiz.choices.forEach((item, index) => select.add(new Option(item, String(index))));
      label.append((position + 1) + "번째 항목 ", select);
      inputs.append(label);
    });
  } else {
    inputs.append(...choices("answer", quiz.choices));
  }
}

async function openProject(slug = learner.projectSlug, version, stepId) {
  const params = new URLSearchParams();
  if (version != null) params.set("version", version);
  if (stepId) params.set("stepId", stepId);
  project = await request("/api/projects/" + encodeURIComponent(slug) + (params.size ? "?" + params : ""));
  pendingAnswer = null;
  byId("project-title").textContent = project.title;
  byId("project-meta").textContent = metadata(project.isSample, project.version);
  byId("step-number").textContent = project.stepNumber + "단계 / 전체 " + project.progress.total + "단계";
  byId("step-title").textContent = project.step.title;
  byId("step-code").textContent = project.step.code;
  byId("step-concept").textContent = project.step.concept;
  const word = project.step.vocabulary;
  byId("save-word").hidden = !word;
  if (word) byId("save-word").textContent = "단어장에 저장 · " + word.term;
  byId("hint").textContent = project.step.hint;
  byId("lesson").querySelector("details").open = false;
  renderQuiz(project.quiz);
  byId("quiz-form").hidden = false;
  byId("next-step").hidden = true;
  showProgress(project.progress);
  show("lesson");
}

action("open-project", "click", () => learner.projectSlug ? openProject() : openPlacement());
action("next-step", "click", () => openProject(project.slug, project.version));

async function saveWord(word) {
  await request("/api/vocabulary/" + encodeURIComponent(word.id), {}, "PUT");
  byId("message").textContent = "단어장에 저장했습니다. " + word.term;
}

action("save-word", "click", () => saveWord(project.step.vocabulary));
action("nav-home", "click", async () => showAssignment(await request("/api/auth/me")));

action("nav-words", "click", async () => {
  const {items} = await request("/api/vocabulary");
  const list = byId("word-list");
  list.replaceChildren();
  if (!items.length) list.append(element("p", "저장한 개념이 없습니다. 학습 중에 단어장에 저장할 수 있어요."));
  for (const word of items) {
    const card = document.createElement("article");
    card.append(element("h2", word.term), element("p", word.definition));
    list.append(card);
  }
  show("words");
});

action("nav-review", "click", async () => {
  const {groups} = await request("/api/review");
  const list = byId("review-list");
  list.replaceChildren();
  if (!groups.length) list.append(element("p", "아직 복습할 오답이 없습니다."));
  for (const group of groups) {
    const card = document.createElement("article");
    card.append(element("h2", group.concept.term), element("p", group.concept.definition),
      button("단어장에 저장", () => saveWord(group.concept)));
    for (const item of group.items) {
      const entry = document.createElement("div");
      entry.className = "review-entry";
      entry.append(element("h3", item.stepTitle), element("small", item.projectTitle + " · 버전 " + item.version),
        element("p", item.prompt), element("p", "내 답 · " + item.submittedAnswer),
        element("p", "힌트 · " + item.hint));
      if (item.recovered) entry.append(element("p", "이후 정답을 제출한 문항입니다."));
      entry.append(button("이 문항 다시 풀기", () => openProject(item.projectSlug, item.version, item.stepId)));
      card.append(entry);
    }
    list.append(card);
  }
  show("review");
});

async function openRecommendation() {
  recommendation = await request("/api/recommendations/next");
  const r = recommendation;
  byId("recommended-title").textContent = r.projectTitle;
  byId("recommended-meta").textContent = levels[r.targetLevel] + " · " + metadata(r.isSample, r.projectVersion)
    + (r.stepTitle ? " · " + r.stepTitle : "");
  byId("recommended-reason").textContent = r.reason;
  byId("follow-recommendation").textContent = {start: "추천 프로젝트 시작", continue: "이어서 학습", review: "추천 단계 복습"}[r.action];
  show("recommendation");
}

action("nav-next", "click", openRecommendation);
action("follow-recommendation", "click", async () => {
  const r = recommendation;
  if (r.action === "start") {
    try {
      const started = await request("/api/recommendations/start", {decisionKey: r.decisionKey});
      learner = await request("/api/auth/me");
      await openProject(started.projectSlug, started.projectVersion);
    } catch (error) {
      if (error.status !== 409) throw error;
      await openRecommendation();
      byId("message").textContent = "학습 기록이 바뀌어 최신 추천을 불러왔습니다.";
    }
  } else {
    await openProject(r.projectSlug, r.projectVersion, r.stepId);
  }
});

function quizAnswer() {
  const form = new FormData(byId("quiz-form"));
  if (project.quiz.kind === "order") {
    const answer = form.getAll("order").map(Number);
    if (new Set(answer).size !== answer.length) throw new Error("각 항목을 한 번씩 선택해 주세요.");
    return {answer};
  }
  if (project.quiz.kind === "blank") {
    const answer = form.get("answer");
    if (!answer.trim()) throw new Error("빈칸에 들어갈 답을 입력해 주세요.");
    return {answer};
  }
  return {choiceIndex: Number(form.get("answer"))};
}

action("quiz-form", "submit", async () => {
  pendingAnswer = retryableSubmission(pendingAnswer, {
    projectSlug: project.slug, version: project.version, questionId: project.quiz.id, ...quizAnswer(),
  });
  const result = await request("/api/quiz-attempts", pendingAnswer.body);
  pendingAnswer = null;
  showProgress(result.progress);
  if (result.correct && result.progress.completed < result.progress.total) {
    byId("quiz-form").hidden = true;
    byId("next-step").hidden = false;
  }
  byId("message").textContent = result.correct ? "정답입니다. 진도를 저장했습니다." : "오답입니다. 힌트를 보고 다시 풀어 보세요.";
});

setBusy(true);
request("/api/auth/me").then(enterAccount).catch((error) => {
  if (error.message !== "다시 로그인해 주세요.") byId("message").textContent = "연결 상태를 확인한 후 다시 시도해 주세요.";
}).finally(() => setBusy(false));
