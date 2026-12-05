"use strict";

const byId = (id) => document.getElementById(id);
const sections = ["welcome", "registration", "placement", "assignment", "lesson"];
const levels = {beginner: "입문", basic: "기초", intermediate: "중급"};
let learner, project, placement, pendingAnswer, pendingPlacement;
let busy = false;

function show(section) {
  for (const id of sections) byId(id).hidden = id !== section;
  byId("logout").hidden = section === "welcome" || section === "registration";
  byId("message").textContent = "";
  const heading = byId(section).querySelector("h1");
  heading.tabIndex = -1;
  heading.focus();
}

function clearAccount() {
  learner = project = placement = pendingAnswer = pendingPlacement = null;
  byId("register-form").reset();
  byId("login-form").reset();
}

async function request(path, body) {
  const options = {cache: "no-store", credentials: "same-origin"};
  if (body !== undefined) {
    options.method = "POST";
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

function action(id, eventName, handler) {
  byId(id).addEventListener(eventName, async (event) => {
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

function showAssignment(user, result) {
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
}

async function enterAccount(user) {
  showAssignment(user);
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
  showAssignment({...learner, projectSlug: result.projectSlug}, result);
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

async function openProject() {
  project = await request("/api/projects/" + encodeURIComponent(learner.projectSlug));
  pendingAnswer = null;
  byId("project-title").textContent = project.title;
  byId("project-meta").textContent = metadata(project.isSample, project.version);
  byId("step-number").textContent = project.stepNumber + "단계 / 전체 " + project.progress.total + "단계";
  byId("step-title").textContent = project.step.title;
  byId("step-code").textContent = project.step.code;
  byId("step-concept").textContent = project.step.concept;
  byId("hint").textContent = project.step.hint;
  byId("lesson").querySelector("details").open = false;
  renderQuiz(project.quiz);
  byId("quiz-form").hidden = false;
  byId("next-step").hidden = true;
  showProgress(project.progress);
  show("lesson");
}

action("open-project", "click", () => learner.projectSlug ? openProject() : openPlacement());
action("next-step", "click", openProject);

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
