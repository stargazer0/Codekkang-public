"use strict";

const byId = (id) => document.getElementById(id);
let learner;
let project;
let pendingAnswer;

function show(section) {
  for (const id of ["welcome", "assignment", "lesson"]) byId(id).hidden = id !== section;
  byId("logout").hidden = section === "welcome";
  byId("message").textContent = "";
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
      learner = project = pendingAnswer = null;
      show("welcome");
      throw new Error(path.endsWith("/login") ? "아이디와 비밀번호를 확인해 주세요." : "다시 로그인해 주세요.");
    }
    throw new Error("요청을 완료하지 못했습니다. 잠시 후 다시 시도해 주세요.");
  }
  return response.status === 204 ? null : response.json();
}

function action(element, eventName, handler) {
  element.addEventListener(eventName, async (event) => {
    event.preventDefault();
    const button = element.matches("button") ? element : element.querySelector("button");
    if (button.disabled) return;
    button.disabled = true;
    byId("message").textContent = "";
    try {
      await handler();
    } catch (error) {
      byId("message").textContent = error instanceof TypeError ? "서버에 연결할 수 없습니다. 다시 시도해 주세요." : error.message;
    } finally {
      button.disabled = false;
    }
  });
}

function showAssignment(user) {
  learner = user;
  byId("learner").textContent = user.username + "님의 학습을 이어가세요.";
  show("assignment");
}

function showProgress(progress) {
  byId("progress").textContent = "점수 " + progress.score + "점 · 진도 " + progress.completed + "/" + progress.total;
}

action(byId("login-form"), "submit", async () => {
  const form = byId("login-form");
  const user = await request("/api/auth/login", Object.fromEntries(new FormData(form)));
  form.reset();
  showAssignment(user);
});

action(byId("logout"), "click", async () => {
  await request("/api/auth/logout", {});
  learner = project = pendingAnswer = null;
  show("welcome");
});

action(byId("open-project"), "click", async () => {
  project = await request("/api/projects/" + encodeURIComponent(learner.projectSlug));
  pendingAnswer = null;
  byId("project-title").textContent = project.title;
  byId("step-title").textContent = project.step.title;
  byId("step-code").textContent = project.step.code;
  byId("step-concept").textContent = project.step.concept;
  byId("hint").textContent = project.step.hint;
  byId("prompt").textContent = project.quiz.prompt;
  byId("choices").replaceChildren(...project.quiz.choices.map((choice, index) => {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "radio";
    input.name = "answer";
    input.value = String(index);
    input.required = true;
    label.append(input, " " + choice);
    return label;
  }));
  byId("lesson").querySelector("details").open = false;
  showProgress(project.progress);
  show("lesson");
});

action(byId("quiz-form"), "submit", async () => {
  const choiceIndex = Number(new FormData(byId("quiz-form")).get("answer"));
  if (!pendingAnswer || pendingAnswer.choiceIndex !== choiceIndex) {
    pendingAnswer = {projectSlug: project.slug, version: project.version,
      questionId: project.quiz.id, choiceIndex, submissionKey: crypto.randomUUID()};
  }
  const result = await request("/api/quiz-attempts", pendingAnswer);
  pendingAnswer = null;
  showProgress(result.progress);
  byId("message").textContent = result.correct ? "정답입니다. 진도를 저장했습니다." : "오답입니다. 힌트를 보고 다시 풀어 보세요.";
});

// Restore the account from its server session after reloading the page.
const loginButton = byId("login-form").querySelector("button");
loginButton.disabled = true;
request("/api/auth/me").then(showAssignment).catch((error) => {
  if (error.message !== "다시 로그인해 주세요.") byId("message").textContent = "연결 상태를 확인해 주세요.";
}).finally(() => { loginButton.disabled = false; });
