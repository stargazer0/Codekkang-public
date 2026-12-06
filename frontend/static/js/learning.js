"use strict";

const byId = (id) => document.getElementById(id);
const sections = ["welcome", "registration", "placement", "assignment", "lesson", "coursework", "words", "review", "recommendation", "email-link"];
const levels = {beginner: "입문", basic: "기초", intermediate: "중급"};
let learner, project, placement, pendingAnswer, pendingPlacement, recommendation;
let explanationAttempt, pendingExplanation;
let coursework;
let busy = false;
let emailToken = takeEmailFragment();
let emailNavigationPending = false;

function takeEmailFragment() {
  if (!location.hash.startsWith("#verify-email=")) return null;
  const value = location.hash.slice("#verify-email=".length);
  history.replaceState(null, "", location.pathname + location.search);
  return /^[A-Za-z0-9_-]{43}$/.test(value) ? value : "";
}

function show(section) {
  for (const id of sections) byId(id).hidden = id !== section;
  if (section !== "email-link") byId("email-form").elements.password.value = "";
  byId("email-login-notice").hidden = emailToken === null;
  byId("email-login-notice").textContent = emailToken
    ? "이메일 인증을 요청한 기존 계정으로 로그인해 주세요."
    : "인증 링크를 다시 확인해 주세요.";
  byId("logout").hidden = section === "welcome" || section === "registration";
  byId("study-nav").hidden = !learner || byId("logout").hidden;
  for (const id of ["nav-words", "nav-review", "nav-next"]) byId(id).hidden = !learner?.projectSlug;
  if (section === "coursework") history.replaceState(null, "", "#coursework");
  else if (location.hash === "#coursework") history.replaceState(null, "", location.pathname + location.search);
  byId("message").textContent = "";
  const heading = byId(section).querySelector("h1");
  heading.tabIndex = -1;
  heading.focus();
}

function clearAccount() {
  learner = project = placement = pendingAnswer = pendingPlacement = recommendation = null;
  explanationAttempt = pendingExplanation = null;
  byId("coursework-concept-choice").replaceChildren();
  renderCoursework(null);
  byId("explanation-answer").value = "";
  byId("explanation-result").replaceChildren();
  for (const id of ["past-projects", "word-list", "dictionary-list", "review-list", "recommended-reason"]) byId(id).replaceChildren();
  byId("register-form").reset();
  byId("login-form").reset();
  byId("email-form").reset();
  byId("email-form").hidden = true;
  byId("email-confirm").hidden = true;
  byId("email-account").textContent = "";
  byId("email-status").textContent = "";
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
    if (path.startsWith("/api/account/email-link")) {
      const messages = {
        400: "링크가 만료되었거나 이 계정의 요청과 일치하지 않습니다. 인증을 요청한 계정을 확인한 뒤 새 링크를 받아 주세요.",
        403: "현재 비밀번호를 확인해 주세요.",
        409: "이 계정 또는 이메일에 연결 정보가 있습니다. 이메일 연결 화면에서 상태를 확인해 주세요.",
        422: "입력한 이메일 주소와 비밀번호를 확인해 주세요.",
        429: "방금 인증 메일을 요청했습니다. 잠시 후 다시 시도해 주세요.",
        503: "지금은 이메일 연결 서비스를 이용할 수 없습니다. 잠시 후 다시 시도해 주세요.",
      };
      const error = new Error(messages[response.status] || "이메일 연결 상태를 확인한 후 다시 시도해 주세요.");
      error.status = response.status;
      throw error;
    }
    if (path.startsWith("/api/coursework/")) {
      if (response.status === 409) throw new Error("과제 상태가 바뀌었습니다. 저장 상태를 확인해 주세요.");
      if (response.status === 422 && path.endsWith("/generate")) {
        throw new Error("현재 선택할 수 없는 개념입니다. 저장 상태를 확인하고 개념을 다시 골라 주세요.");
      }
      if (response.status === 422) throw new Error("제출한 코드를 처리할 수 없습니다. 함수 정의와 코드를 확인해 주세요.");
      if (response.status === 503) throw new Error("과제 서버를 이용할 수 없습니다. 잠시 후 다시 시도해 주세요.");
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
  byId("coursework-concept-choice").disabled = value;
  for (const button of document.querySelectorAll("button")) button.disabled = value;
  if (!value && emailNavigationPending) {
    emailNavigationPending = false;
    if (learner) byId("nav-email").click();
    else show("welcome");
  }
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
  if (emailToken !== null) {
    learner = user;
    return openEmailLink();
  }
  if (location.hash === "#coursework") {
    learner = user;
    await openCoursework();
    return;
  }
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
  emailToken = null;
  clearAccount();
  show("welcome");
});

function renderEmailLink({email, deliveryAvailable}) {
  const canConfirm = !!emailToken && !email;
  byId("email-confirm").hidden = !canConfirm;
  byId("email-form").hidden = !!email || canConfirm;
  byId("email-fields").disabled = !deliveryAvailable;
  let status;
  if (email) {
    status = "연결된 이메일 · " + email;
    if (emailToken !== null) status += " · 이 계정에는 이미 이메일이 연결되어 있습니다.";
    emailToken = null;
  } else if (canConfirm) {
    status = "인증 메일을 요청한 계정이 맞으면 아래 버튼을 눌러 연결을 완료하세요.";
  } else {
    status = deliveryAvailable
      ? "인증 메일에 있는 링크를 열면 이 계정에 이메일을 연결할 수 있습니다."
      : "메일 발송 설정을 준비 중입니다. 기존 아이디로 계속 학습할 수 있습니다.";
    if (emailToken === "") status = "인증 링크가 올바르지 않습니다. " + status;
    emailToken = null;
  }
  byId("email-status").textContent = status;
}

async function openEmailLink() {
  show("email-link");
  byId("email-account").textContent = "현재 로그인한 아이디 · " + learner.username;
  byId("email-form").hidden = true;
  byId("email-confirm").hidden = true;
  byId("email-status").textContent = "연결 상태를 확인하고 있습니다.";
  try {
    renderEmailLink(await request("/api/account/email-link"));
  } catch (error) {
    byId("email-status").textContent = "";
    throw error;
  }
}

action("nav-email", "click", openEmailLink);
window.addEventListener("hashchange", () => {
  const token = takeEmailFragment();
  if (token === null) return;
  emailToken = token;
  emailNavigationPending = true;
  if (!busy) setBusy(false);
});
action("email-form", "submit", async () => {
  const form = byId("email-form");
  const fields = Object.fromEntries(new FormData(form));
  form.elements.password.value = "";
  await request("/api/account/email-link/request", fields);
  byId("email-status").textContent = "인증 메일을 요청했습니다. 받은편지함에서 링크를 열어 주세요.";
});
action("email-confirm", "click", async () => {
  if (!emailToken) return;
  try {
    const linked = await request("/api/account/email-link/confirm", {token: emailToken});
    emailToken = null;
    renderEmailLink(linked);
  } catch (error) {
    if (error.status === 400 || error.status === 409) {
      emailToken = null;
      await openEmailLink();
    }
    throw error;
  }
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
  byId("ai-hint-result").textContent = "";
  renderQuiz(project.quiz);
  byId("quiz-form").hidden = false;
  byId("next-step").hidden = true;
  showProgress(project.progress);
  await loadExplanation();
  show("lesson");
}

action("open-project", "click", () => learner.projectSlug ? openProject() : openPlacement());
action("next-step", "click", () => openProject(project.slug, project.version));

function questionRef(questionId) {
  return {projectSlug: project.slug, version: project.version, questionId};
}

action("ai-hint", "click", async () => {
  byId("ai-hint-result").textContent = "힌트를 준비하고 있습니다.";
  try {
    const result = await request("/api/hints", questionRef(project.explanation?.id ?? project.quiz.id));
    byId("ai-hint-result").textContent = (result.source === "ai" ? "AI 힌트 · " : "기본 힌트 · ") + result.hint;
  } catch (error) {
    byId("ai-hint-result").textContent = "기본 힌트 · " + project.step.hint;
    throw error;
  }
});

function showExplanation(attempt) {
  explanationAttempt = attempt;
  const status = byId("explanation-status");
  const output = byId("explanation-result");
  output.replaceChildren();
  byId("explanation-answer").value = attempt?.answer ?? "";
  byId("explanation-answer").readOnly = Boolean(attempt);
  byId("explanation-form").querySelector("button").hidden = Boolean(attempt);
  byId("explanation-retry").hidden = !["received", "retryable"].includes(attempt?.status);
  byId("explanation-refresh").hidden = attempt?.status !== "grading";
  if (!attempt) {
    status.textContent = "";
    return;
  }
  status.textContent = {
    received: "답안을 저장했습니다. 채점을 다시 요청할 수 있습니다.",
    grading: "답안을 저장했고 채점 중입니다. 잠시 후 상태를 확인해 주세요.",
    retryable: attempt.errorCode === "unconfigured"
      ? "답안을 저장했습니다. AI 서버가 연결되면 다시 채점할 수 있습니다."
      : "답안을 저장했습니다. 채점을 완료하지 못해 다시 요청할 수 있습니다.",
    completed: "채점 결과를 저장했습니다.",
  }[attempt.status];
  if (attempt.result) {
    const criteria = document.createElement("ul");
    for (const item of attempt.result.criteria) {
      criteria.append(element("li", item.title + " · " + item.points + "/" + item.maxPoints + "점"));
    }
    output.append(element("p", "서술형 점수 " + attempt.score + "/" + attempt.maxScore + "점"),
      criteria, element("p", attempt.result.feedback));
  }
}

async function loadExplanation() {
  const task = project.explanation;
  byId("explanation").hidden = !task;
  pendingExplanation = null;
  if (task) {
    byId("explanation-prompt").textContent = task.prompt;
    showExplanation(await request("/api/explanation-attempts?" + new URLSearchParams(questionRef(task.id))));
  } else {
    showExplanation(null);
  }
}

action("explanation-form", "submit", async () => {
  const answer = byId("explanation-answer").value.trim();
  if (!answer) throw new Error("서술형 답안을 입력해 주세요.");
  pendingExplanation = retryableSubmission(pendingExplanation, {...questionRef(project.explanation.id), answer});
  byId("explanation-status").textContent = "답안을 제출하고 채점을 요청하고 있습니다.";
  try {
    showExplanation(await request("/api/explanation-attempts", pendingExplanation.body));
    pendingExplanation = null;
  } catch (error) {
    byId("explanation-status").textContent = "같은 답안으로 다시 제출하면 저장 여부를 확인할 수 있습니다.";
    throw error;
  }
});

action("explanation-retry", "click", async () => {
  byId("explanation-status").textContent = "저장한 답안으로 채점을 다시 요청하고 있습니다.";
  showExplanation(await request("/api/explanation-attempts/" + explanationAttempt.id + "/retry", {}));
});
action("explanation-refresh", "click", async () => {
  showExplanation(await request("/api/explanation-attempts/" + explanationAttempt.id));
});

async function saveWord(word) {
  await request("/api/vocabulary/" + encodeURIComponent(word.id), {}, "PUT");
  byId("message").textContent = "단어장에 저장했습니다. " + word.term;
}

action("save-word", "click", () => saveWord(project.step.vocabulary));
action("nav-home", "click", async () => showAssignment(await request("/api/auth/me")));

function showCourseworkGeneration() {
  byId("coursework-generation").hidden = !byId("coursework-concept-choice").options.length
    || Boolean(coursework && coursework.status !== "graded");
}

function renderCoursework(assignment, preserveDraft = false) {
  const editor = byId("coursework-code");
  const keepCode = preserveDraft && assignment && assignment.id === coursework?.id
    && editor.value !== (coursework.submission_code ?? coursework.starter_code);
  coursework = assignment;
  byId("coursework-empty").hidden = Boolean(assignment);
  byId("coursework-task").hidden = !assignment;
  byId("coursework-title").textContent = assignment?.title ?? "";
  byId("coursework-concept").textContent = assignment ? "학습 개념 · " + assignment.concept : "";
  byId("coursework-story").textContent = assignment?.story ?? "";
  byId("coursework-intent").textContent = assignment?.intent ?? "";
  byId("coursework-signature").textContent = assignment?.signature ?? "";
  if (!keepCode) editor.value = assignment?.submission_code ?? assignment?.starter_code ?? "";
  const grading = assignment?.status === "grading";
  editor.readOnly = grading;
  byId("coursework-submit").hidden = grading;
  byId("coursework-submit").textContent = assignment?.status === "retryable" ? "채점 다시 요청" : "코드 제출 및 채점";
  byId("coursework-refresh").hidden = !grading;
  showCourseworkGeneration();
  byId("coursework-generate").textContent = assignment ? "다음 과제 생성" : "과제 생성";
  const grade = assignment?.grade;
  byId("coursework-result").hidden = !grade;
  byId("coursework-score").textContent = grade ? "최근 채점 " + grade.score + "/100점 · " + grade.verdict : "";
  byId("coursework-feedback").textContent = grade?.feedback ?? "";
  const status = {
    grading: "코드를 저장하고 채점 중입니다. 잠시 후 저장 상태를 확인해 주세요.",
    retryable: "코드는 저장했습니다. 같은 코드를 다시 채점하거나 수정해서 제출할 수 있습니다.",
  };
  byId("coursework-status").textContent = status[assignment?.status] ?? "";
}

async function updateCoursework(path, body, message) {
  byId("coursework-status").textContent = message;
  byId("coursework-code").readOnly = true;
  try {
    const {assignment} = await request("/api/coursework/" + path, body);
    renderCoursework(assignment, body === undefined);
  } catch (error) {
    if (learner) {
      byId("coursework-status").textContent = "";
      byId("coursework-refresh").hidden = false;
      byId("coursework-code").readOnly = coursework?.status === "grading";
    }
    throw error;
  }
}

async function refreshCoursework() {
  const select = byId("coursework-concept-choice");
  const previous = select.value;
  select.replaceChildren();
  showCourseworkGeneration();
  await updateCoursework("current", undefined, "저장한 과제를 불러오는 중입니다.");
  try {
    const {concepts} = await request("/api/coursework/concepts");
    select.replaceChildren(new Option("AI 자동 선택", "auto"), ...concepts.map(name => new Option(name, name)));
    if (concepts.includes(previous)) select.value = previous;
    showCourseworkGeneration();
  } catch (error) {
    if (learner) byId("coursework-refresh").hidden = false;
    throw error;
  }
}

async function openCoursework() {
  show("coursework");
  await refreshCoursework();
}

action("nav-coursework", "click", openCoursework);
action("coursework-refresh", "click", refreshCoursework);
action("coursework-generate", "click", async () => {
  const concept = byId("coursework-concept-choice").value;
  await updateCoursework("generate", {concept}, "과제를 생성하고 있습니다. 잠시 기다려 주세요.");
  byId("coursework-code").focus();
});
action("coursework-form", "submit", async () => {
  const code = byId("coursework-code").value;
  if (!code.trim()) throw new Error("채점할 코드를 입력해 주세요.");
  await updateCoursework(encodeURIComponent(coursework.id) + "/submit", {code}, "제출한 코드를 채점하고 있습니다.");
  if (coursework.grade) byId("coursework-score").focus();
});

function savedWordCard(word) {
  const card = document.createElement("article");
  card.append(element("h2", word.term), element("p", word.definition));
  return card;
}

function dictionaryCard({name, summary, description}) {
  const card = document.createElement("article");
  card.append(element("h3", name), element("p", summary || description));
  if (summary && description && description !== summary) {
    const details = document.createElement("details");
    details.append(element("summary", "자세한 설명"), element("p", description));
    card.append(details);
  }
  return card;
}

async function loadWordList(id, path, card, emptyText, errorText) {
  const list = byId(id);
  list.replaceChildren(element("p", "불러오는 중입니다."));
  try {
    const {items} = await request(path);
    if (learner) list.replaceChildren(...(items.length ? items.map(card) : [element("p", emptyText)]));
  } catch (error) {
    if (!learner) {
      byId("message").textContent = "다시 로그인해 주세요.";
      return;
    }
    list.replaceChildren(element("p", errorText),
      button("다시 불러오기", () => loadWordList(id, path, card, emptyText, errorText)));
  }
}

action("nav-words", "click", async () => {
  show("words");
  await Promise.all([
    loadWordList("word-list", "/api/vocabulary", savedWordCard,
      "저장한 개념이 없습니다. 학습 중에 단어장에 저장할 수 있어요.", "내 단어장을 불러오지 못했습니다."),
    loadWordList("dictionary-list", "/api/concept-dictionary", dictionaryCard,
      "등록된 개념이 없습니다.", "공용 개념 사전을 불러오지 못했습니다."),
  ]);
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
