"use strict";

const byId = (id) => document.getElementById(id);
const sections = ["welcome", "registration", "placement", "assignment", "lesson", "studio", "studio-project", "coursework", "words", "dictionary", "review", "recommendation"];
const levels = {beginner: "입문", basic: "기초", intermediate: "중급"};
const nextLevels = {BEGINNER: "초급", INTERMEDIATE: "중급"};
let learner, project, placement, pendingAnswer, pendingPlacement, recommendation;
let explanationAttempt, pendingExplanation;
let coursework;
let levelCheck, pendingLevelCheck;
let busy = false;
let accountSession = 0;

function show(section) {
  for (const id of sections) byId(id).hidden = id !== section;
  byId("logout").hidden = section === "welcome" || section === "registration";
  byId("study-nav").hidden = !learner || byId("logout").hidden;
  for (const id of ["nav-words", "nav-review", "nav-next"]) byId(id).hidden = !learner?.projectSlug;
  const nav = {assignment: "home", lesson: "home", recommendation: "home", placement: "home",
    studio: "studio", "studio-project": "studio", dictionary: "words"}[section] || section;
  for (const link of byId("study-nav").querySelectorAll("button")) {
    if (link.id === "nav-" + nav) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (nav === "coursework" || nav === "studio") history.replaceState(null, "", "#" + nav);
  else if (["#coursework", "#studio"].includes(location.hash)) history.replaceState(null, "", location.pathname + location.search);
  byId("message").textContent = "";
  const heading = byId(section).querySelector("h1");
  heading.tabIndex = -1;
  heading.focus();
}

function clearAccount() {
  accountSession++;
  learner = project = placement = pendingAnswer = pendingPlacement = recommendation = null;
  explanationAttempt = pendingExplanation = null;
  levelCheck = pendingLevelCheck = null;
  byId("level-check-code").value = "";
  byId("level-check-form").hidden = true;
  byId("level-check-status").textContent = "";
  byId("coursework-concept-choice").replaceChildren();
  renderCoursework(null);
  byId("explanation-answer").value = "";
  byId("explanation-result").replaceChildren();
  resetDictionary();
  resetStudio();
  for (const id of ["past-projects", "word-list", "dictionary-list", "review-list", "recommended-reason"]) byId(id).replaceChildren();
  byId("register-form").reset();
  byId("login-form").reset();
  byId("placement-interest").defaultValue = "";
  byId("placement-interest").value = "";
  closeInterestEditor();
}

async function request(path, body, method = "POST") {
  const session = accountSession;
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
      if (learner && session === accountSession) {
        clearAccount();
        show("welcome");
      }
      throw new Error("다시 로그인해 주세요.");
    }
    if (path.endsWith("/register")) {
      if (response.status === 409) throw new Error("이미 사용 중인 아이디입니다.");
      if (response.status === 422) throw new Error("아이디와 비밀번호의 입력 조건, 관심사 키워드의 길이(최대 200자)를 확인해 주세요.");
    }
    if (path.startsWith("/api/coursework/")) {
      if (response.status === 409) throw new Error("과제 상태가 바뀌었습니다. 저장 상태를 확인해 주세요.");
      if (response.status === 422 && path.endsWith("/generate")) {
        throw new Error("현재 선택할 수 없는 개념입니다. 저장 상태를 확인하고 개념을 다시 골라 주세요.");
      }
      if (response.status === 422) throw new Error("제출한 코드를 처리할 수 없습니다. 함수 정의와 코드를 확인해 주세요.");
      if (response.status === 503) throw new Error("과제 서버를 이용할 수 없습니다. 잠시 후 다시 시도해 주세요.");
    }
    if (path.startsWith("/api/studio")) {
      const messages = {
        404: "이 프로젝트를 찾을 수 없습니다. AI 프로젝트 목록을 다시 열어 주세요.",
        409: "진행 상태가 바뀌었거나 생성 중입니다. 잠시 후 목록에서 다시 확인해 주세요.",
        422: path.endsWith("/generate") ? "관심사를 200자 이내로 입력해 주세요." : "파이썬 함수와 제출 단계를 확인해 주세요.",
        503: path.endsWith("/generate") ? "AI가 아이디어를 완성하지 못했습니다. 잠시 후 다시 생성해 주세요." : "프로젝트를 불러올 수 없습니다. 잠시 후 다시 시도해 주세요.",
      };
      if (messages[response.status]) throw new Error(messages[response.status]);
    }
    if (path === "/api/recommendations/level-check" && response.status === 422) {
      throw new Error("함수 이름과 인자, 지원하는 파이썬 문법을 확인해 주세요.");
    }
    if (path === "/api/quiz-attempts" && response.status === 422 && project?.quiz.kind === "function") {
      throw new Error("함수 정의와 파이썬 문법을 확인해 주세요.");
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
  for (const button of document.querySelectorAll("button")) {
    button.disabled = value || button.getAttribute("aria-disabled") === "true";
  }
  for (const select of document.querySelectorAll("#saved-filters select, #word-list select")) select.disabled = value;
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

function metadata(isSample, version, slug) {
  if (slug?.startsWith("interest-")) return "관심사 맞춤 · 자체 학습 템플릿 · 버전 " + version;
  return (isSample ? "임시 샘플 · " : "") + "버전 " + version;
}

function attributionDetails(credit) {
  const details = document.createElement("details");
  details.className = "attribution";
  details.append(element("summary", "출처 · " + credit.provider + " · " + credit.license));
  const links = element("p", "");
  for (const [label, href] of [[credit.title + " 원문", credit.url], ["라이선스", credit.licenseUrl],
                               ["저작권 고지·배포본", credit.noticeUrl]]) {
    const link = element("a", label);
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    if (links.childElementCount) links.append(" · ");
    links.append(link);
  }
  details.append(links, element("p", credit.changes));
  return details;
}

async function showAssignment(user, result) {
  learner = user;
  closeInterestEditor();
  byId("project-preferences").hidden = !user.projectSlug;
  byId("assignment-title").textContent = user.projectSlug ? "내 프로젝트" : "수준 평가";
  byId("learner").textContent = user.username + (user.projectSlug
    ? "님의 학습을 이어가세요." : "님, 수준 평가를 마치면 프로젝트가 배정됩니다.");
  byId("open-project").textContent = user.projectSlug ? "배정된 프로젝트 열기" : "수준 평가 열기";
  byId("placement-result").hidden = !result;
  if (result) {
    byId("placement-result").textContent = "평가 결과 " + result.score + "/" + result.maxScore
      + "점 · " + levels[result.level] + " 수준 · 배정 프로젝트 버전 " + result.projectVersion;
    if (result.level === "intermediate") {
      byId("placement-result").append(" · 첫 프로젝트를 마치면 함수 평가로 다음 배정 수준을 정합니다.");
    }
  }
  show("assignment");
  const past = byId("past-projects");
  past.replaceChildren();
  await loadStudioHome();
  if (user.projectSlug) {
    const previous = await request("/api/my-projects/previous");
    if (previous.length) {
      past.append(element("h2", "이전에 학습한 프로젝트"));
      for (const p of previous) past.append(button(p.title + " · 버전 " + p.version, () => openProject(p.slug, p.version)));
    }
  }
}

function closeInterestEditor() {
  byId("interest-form").hidden = true;
  byId("interest-form").reset();
  byId("edit-interest").setAttribute("aria-expanded", "false");
  byId("interest-status").textContent = "";
}

action("edit-interest", "click", async () => {
  if (!byId("interest-form").hidden) {
    closeInterestEditor();
    return;
  }
  const {interest} = await request("/api/projects/interest");
  byId("interest-status").textContent = "";
  byId("saved-interest").value = interest ?? "";
  byId("interest-form").hidden = false;
  byId("edit-interest").setAttribute("aria-expanded", "true");
  byId("saved-interest").focus();
});

action("interest-form", "submit", async () => {
  const input = byId("saved-interest");
  input.readOnly = true;
  try {
    const {interest} = await request("/api/projects/interest", {interest: input.value.trim() || null}, "PUT");
    input.value = interest ?? "";
    byId("interest-status").textContent = interest
      ? "관심사 ‘" + interest + "’를 저장했습니다." : "다음 프로젝트는 수준별 기본 추천을 받습니다.";
  } finally {
    input.readOnly = false;
  }
});

async function enterAccount(user) {
  if (location.hash === "#studio") {
    learner = user;
    await openStudio();
    return;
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
  const [form, preference] = await Promise.all([request("/api/placement"), request("/api/projects/interest")]);
  placement = form;
  const interest = byId("placement-interest");
  interest.defaultValue = preference.interest ?? "";
  interest.value = interest.defaultValue;
  pendingPlacement = null;
  byId("placement-title").textContent = placement.title;
  byId("placement-meta").textContent = metadata(placement.isSample, placement.version);
  byId("placement-questions").replaceChildren(...placement.questions.map((question, index) => {
    const group = document.createElement("fieldset");
    const prompt = document.createElement("legend");
    prompt.textContent = (index + 1) + ". " + question.prompt;
    group.append(prompt, ...choices(question.id, question.choices));
    if (question.attribution) group.append(attributionDetails(question.attribution));
    return group;
  }));
  show("placement");
}

action("register-toggle", "click", () => {
  accountSession++;
  show("registration");
});
action("login-toggle", "click", () => {
  byId("register-form").reset();
  show("welcome");
});

for (const route of ["login", "register"]) {
  const id = route + "-form";
  action(id, "submit", async () => {
    accountSession++;
    const form = byId(id);
    const user = await request("/api/auth/" + route, Object.fromEntries(new FormData(form)));
    form.reset();
    await enterAccount(user);
  });
}

action("placement-form", "submit", async () => {
  const fields = new FormData(byId("placement-form"));
  const answers = Object.fromEntries(placement.questions.map((q) => [q.id, Number(fields.get(q.id))]));
  const submission = {version: placement.version, answers};
  const interest = byId("placement-interest");
  if (interest.value.trim() !== interest.defaultValue) submission.interest = interest.value.trim() || null;
  pendingPlacement = retryableSubmission(pendingPlacement, submission);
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
  } else if (quiz.kind === "function") {
    const label = element("label", "내 파이썬 함수");
    const editor = document.createElement("textarea");
    editor.name = "answer";
    editor.className = "python-code";
    editor.rows = 7;
    editor.maxLength = 8000;
    editor.required = true;
    editor.spellcheck = false;
    editor.autocapitalize = "off";
    editor.autocomplete = "off";
    editor.value = quiz.starterCode;
    label.append(editor);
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
  const assignedLevel = nextLevels[project.nextLevel];
  byId("project-meta").textContent = (assignedLevel ? assignedLevel + " · " : "") + metadata(project.isSample, project.version, project.slug);
  byId("project-overview").hidden = !project.overview;
  byId("project-overview").textContent = project.overview ?? "";
  byId("project-credit").replaceChildren(...(project.attribution ? [attributionDetails(project.attribution)] : []));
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
  const owner = learner;
  const saved = await request("/api/vocabulary/" + encodeURIComponent(word.id), {}, "PUT");
  if (owner === learner) byId("message").textContent = "단어장에 저장했습니다. " + saved.term;
  return saved;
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

initDictionary();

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
      if (item.attribution) entry.append(attributionDetails(item.attribution));
      if (item.recovered) entry.append(element("p", "이후 정답을 제출한 문항입니다."));
      entry.append(button("이 문항 다시 풀기", () => openProject(item.projectSlug, item.version, item.stepId)));
      card.append(entry);
    }
    list.append(card);
  }
  show("review");
});

function renderLevelCheckResult(result) {
  byId("level-check-status").textContent = result
    ? "테스트 " + result.passed + "/" + result.total + "개 통과 · " + (result.qualified
      ? "다음 배정 수준은 중급입니다."
      : "다음 배정 수준은 초급입니다. 함수를 수정해 다시 제출할 수 있습니다.")
    : "짧은 함수를 작성해 테스트를 모두 통과하면 다음 배정에서 중급 프로젝트를 추천받습니다.";
  if (result?.qualified) byId("level-check-form").hidden = true;
  byId("open-level-check").hidden = !!result?.qualified || !byId("level-check-form").hidden;
}

function renderRecommendation(r) {
  byId("recommendation-levels").textContent = "기존 수준 · " + levels[r.initialLevel]
    + "　/　다음 배정 수준 · " + (nextLevels[r.nextLevel] || "함수 평가 대기");
  const awaiting = r.action === "assess";
  byId("recommended-title").textContent = awaiting ? "함수 평가 후 다음 프로젝트를 배정합니다" : r.projectTitle;
  byId("recommended-meta").hidden = awaiting;
  byId("recommended-meta").textContent = metadata(r.isSample, r.projectVersion, r.projectSlug) + (r.stepTitle ? " · " + r.stepTitle : "");
  byId("recommended-reason").textContent = r.reason;
  const follow = byId("follow-recommendation");
  follow.hidden = awaiting;
  follow.textContent = {start: "추천 프로젝트 시작", continue: "이어서 학습", review: "추천 단계 복습"}[r.action] || "";
  renderLevelCheckResult(r.assessment);
}

async function openRecommendation() {
  recommendation = await request("/api/recommendations/next");
  byId("level-check-form").hidden = true;
  renderRecommendation(recommendation);
  show("recommendation");
}

action("nav-next", "click", openRecommendation);
async function openLevelCheck() {
  const task = await request("/api/recommendations/level-check");
  if (levelCheck?.version !== task.version) {
    byId("level-check-code").value = task.starterCode;
    pendingLevelCheck = null;
  }
  levelCheck = task;
  byId("level-check-title").textContent = task.title;
  byId("level-check-prompt").textContent = task.prompt;
  byId("level-check-credit").replaceChildren(attributionDetails(task.attribution));
  byId("level-check-form").hidden = !!task.result?.qualified;
  renderLevelCheckResult(task.result);
  if (!task.result?.qualified) byId("level-check-code").focus();
  else {
    recommendation = await request("/api/recommendations/next");
    renderRecommendation(recommendation);
  }
}

action("open-level-check", "click", openLevelCheck);
action("level-check-form", "submit", async () => {
  const code = byId("level-check-code").value;
  if (!code.trim()) throw new Error("파이썬 함수를 입력해 주세요.");
  pendingLevelCheck = retryableSubmission(pendingLevelCheck, {version: levelCheck.version, code});
  let result;
  try {
    result = await request("/api/recommendations/level-check", pendingLevelCheck.body);
  } catch (error) {
    if (error.status !== 409) throw error;
    await openRecommendation();
    byId("message").textContent = "평가 상태가 바뀌어 최신 추천을 불러왔습니다.";
    return;
  }
  renderLevelCheckResult(result);
  // A successful assessment may invalidate the previous start key even if this read fails.
  byId("follow-recommendation").hidden = true;
  recommendation = await request("/api/recommendations/next");
  renderRecommendation(recommendation);
});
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
  if (project.quiz.kind === "function") {
    const answer = form.get("answer");
    if (!answer.trim()) throw new Error("파이썬 함수를 입력해 주세요.");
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

async function restoreSession() {
  const session = accountSession;
  try {
    const user = await request("/api/auth/me");
    if (session !== accountSession) return;
    setBusy(true);
    try {
      await enterAccount(user);
    } finally {
      setBusy(false);
    }
  } catch (error) {
    if (session === accountSession && error.message !== "다시 로그인해 주세요.") {
      byId("message").textContent = "연결 상태를 확인한 후 다시 시도해 주세요.";
    }
  }
}

bindStudio();
restoreSession();
