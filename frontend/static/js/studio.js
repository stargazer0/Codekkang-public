"use strict";

let studioProjects = [];
let studioProject, studioStepNumber, studioGeneration;
let studioRead = 0;
let studioChanges = 0;

function resetStudio() {
  studioRead++;
  studioProjects = [];
  studioProject = studioStepNumber = studioGeneration = null;
  byId("studio-generation").reset();
  byId("studio-code").value = "";
  byId("studio-status").textContent = "";
  setStudioGenerating(false);
  for (const id of ["studio-home", "studio-ideas", "studio-saved", "studio-started", "studio-title",
    "studio-summary", "studio-preview", "studio-roadmap", "studio-examples", "studio-instruction",
    "studio-step-title", "studio-feedback", "studio-final-output", "studio-progress"]) byId(id).replaceChildren();
  byId("studio-home-section").hidden = true;
}

function setStudioGenerating(pending) {
  const trigger = byId("studio-generate");
  trigger.setAttribute("aria-disabled", String(pending));
  trigger.disabled = pending || busy;
  trigger.textContent = pending ? "생성 중…" : "아이디어 생성";
}

async function refreshStudio() {
  const read = ++studioRead;
  let changes, data;
  do {
    changes = studioChanges;
    data = await request("/api/studio");
    if (studioRead !== read) return;
    // A save or submission may have committed while this snapshot was on its way.
  } while (studioChanges !== changes);
  studioProjects = data.projects;
  if (!byId("studio-interest").value) byId("studio-interest").value = data.interest || "";
  renderStudioLists();
}

async function loadStudioHome() {
  try {
    await refreshStudio();
  } catch (error) {
    if (learner) {
      byId("studio-home-section").hidden = false;
      byId("studio-home").replaceChildren(element("p", "AI 프로젝트를 불러오지 못했습니다."),
        button("다시 불러오기", loadStudioHome));
    }
  }
}

async function openStudio() {
  show("studio");
  await refreshStudio();
}

function rememberStudioProject(project) {
  studioChanges++;
  studioProjects = [project, ...studioProjects.filter(item => item.id !== project.id)];
  renderStudioLists();
}

function studioExample(input, output) {
  const sample = document.createElement("dl");
  sample.className = "studio-sample";
  for (const [name, value] of [["입력", input], ["출력", output]]) {
    const data = document.createElement("dd");
    data.append(element("code", value));
    sample.append(element("dt", name), data);
  }
  return sample;
}

function studioPreview(project) {
  const preview = document.createElement("details");
  preview.append(element("summary", "완성 예시 보기"), studioExample(project.previewInput, project.previewOutput));
  return preview;
}

function studioCard(project) {
  const card = document.createElement("article");
  card.className = "studio-card";
  card.append(element("h3", project.title));
  const started = project.status === "active" || project.status === "completed";
  if (started) {
    const status = project.status === "completed" ? "완료" : "진행 중";
    card.append(element("p", status + " · " + project.completedSteps + "/" + project.steps.length + "단계"),
      button(project.status === "completed" ? "완성 결과 보기" : "이어서 풀기", () => openStudioProject(project)));
    return card;
  }
  const meta = element("p", project.interest + " · " + project.steps.length + "단계");
  meta.className = "metadata";
  card.append(meta, element("p", project.summary));
  const reason = element("p", "");
  reason.className = "studio-reason";
  reason.append(element("strong", "추천 이유 "), project.reason);
  card.append(reason, studioPreview(project));

  const actions = document.createElement("div");
  actions.className = "studio-actions";
  if (project.status === "candidate") {
    actions.append(button("후보 저장", async () => {
      const saved = await request("/api/studio/" + project.id + "/save", {});
      rememberStudioProject(saved);
      byId("studio-status").textContent = "‘" + saved.title + "’을 저장했습니다. 저장한 후보에서 나중에 시작할 수 있습니다.";
      const savedCard = [...byId("studio-saved").children].find(item => item.dataset.projectId === saved.id);
      savedCard?.querySelector("button")?.focus();
    }));
  }
  const start = button("이 프로젝트 시작하기", async () => {
    const active = await request("/api/studio/" + project.id + "/start", {});
    rememberStudioProject(active);
    openStudioProject(active);
  });
  start.className = "";
  actions.append(start);
  card.append(actions);
  card.dataset.projectId = project.id;
  return card;
}

function renderStudioLists() {
  const ideas = studioProjects.filter(p => p.status === "candidate");
  const saved = studioProjects.filter(p => p.status === "saved");
  const started = studioProjects.filter(p => p.status === "active" || p.status === "completed");
  byId("studio-ideas-section").hidden = !ideas.length;
  byId("studio-ideas").replaceChildren(...ideas.map(studioCard));
  byId("studio-saved").replaceChildren(...saved.map(studioCard));
  if (!saved.length) byId("studio-saved").append(element("p", "아직 저장한 후보가 없습니다."));
  byId("studio-started-section").hidden = byId("studio-home-section").hidden = !started.length;
  for (const id of ["studio-started", "studio-home"]) byId(id).replaceChildren(...started.map(studioCard));
}

function openStudioProject(project) {
  studioProject = project;
  show("studio-project");
  const next = project.steps.find(step => !step.passed) || project.steps.at(-1);
  showStudioStep(next.number);
  if (project.status === "completed") byId("studio-finish-heading").focus();
}

function showStudioStep(number) {
  const project = studioProject;
  const step = project.steps.find(item => item.number === number);
  studioStepNumber = step.number;
  byId("studio-title").textContent = project.title;
  byId("studio-summary").textContent = project.summary;
  byId("studio-preview").replaceChildren(studioPreview(project));
  byId("studio-progress").textContent = project.completedSteps + "/" + project.steps.length + "단계 완료";
  const next = project.steps.find(item => !item.passed);
  byId("studio-roadmap").replaceChildren(...project.steps.map(item => {
    const li = document.createElement("li");
    const label = item.number + ". " + item.title;
    if (item.number === step.number) {
      const current = element("strong", label + (item.passed ? " · 통과" : " · 풀이 중"));
      current.setAttribute("aria-current", "step");
      li.append(current);
    } else if (item.passed || item.number === next?.number) {
      li.append(button(label + (item.passed ? " · 통과" : " · 풀이 열기"), () => {
        showStudioStep(item.number);
        byId("studio-step-title").focus();
      }));
    } else {
      li.append(element("span", label + " · 대기"));
    }
    return li;
  }));
  byId("studio-step-title").textContent = step.number + "단계 · " + step.title;
  byId("studio-instruction").textContent = step.instruction;
  byId("studio-examples").replaceChildren(...(step.examples || []).map(example => studioExample(example.input, example.output)));
  byId("studio-code").value = step.code ?? step.starterCode;
  byId("studio-code").readOnly = step.passed;
  byId("studio-submit").hidden = step.passed;
  byId("studio-feedback").textContent = step.feedback || "";
  byId("studio-next").hidden = !step.passed || step.number === project.steps.at(-1).number;
  byId("studio-final").hidden = project.status !== "completed";
  byId("studio-final-output").textContent = project.finalOutput ?? "";
}

function bindStudio() {
  action("nav-studio", "click", openStudio);
  action("studio-back", "click", openStudio);
  byId("studio-generation").addEventListener("submit", async event => {
    event.preventDefault();
    if (busy || studioGeneration?.pending) return;
    const interest = byId("studio-interest").value.trim();
    if (!interest) {
      byId("studio-status").textContent = "만들고 싶은 주제를 입력해 주세요.";
      byId("studio-interest").focus();
      return;
    }
    const session = accountSession;
    if (studioGeneration?.interest !== interest) studioGeneration = {interest, requestId: submissionKey()};
    studioGeneration.pending = true;
    setStudioGenerating(true);
    byId("studio-status").textContent = "AI가 아이디어를 만드는 중입니다. 기다리는 동안 다른 학습을 계속할 수 있습니다.";
    try {
      await request("/api/studio/generate", {interest, requestId: studioGeneration.requestId});
      if (session !== accountSession) return;
      studioGeneration = null;
      if (!byId("studio").hidden) await refreshStudio();
      if (session === accountSession) byId("studio-status").textContent = "새 아이디어를 생성했습니다.";
    } catch (error) {
      if (session !== accountSession) return;
      if (studioGeneration) studioGeneration.pending = false;
      byId("studio-status").textContent = error instanceof TypeError
        ? "응답을 받지 못했습니다. 같은 주제로 다시 시도해 주세요." : error.message;
    } finally {
      if (session === accountSession) setStudioGenerating(false);
    }
  });
  action("studio-step-form", "submit", async () => {
    const code = byId("studio-code").value;
    if (!code.trim()) throw new Error("파이썬 함수를 입력해 주세요.");
    const graded = await request("/api/studio/" + studioProject.id + "/steps/" + studioStepNumber + "/submit", {code});
    studioProject = graded;
    rememberStudioProject(graded);
    showStudioStep(studioStepNumber);
    if (graded.status === "completed") byId("studio-finish-heading").focus();
    else if (!byId("studio-next").hidden) byId("studio-next").focus();
  });
  action("studio-next", "click", () => {
    const index = studioProject.steps.findIndex(step => step.number === studioStepNumber);
    showStudioStep(studioProject.steps[index + 1].number);
    byId("studio-step-title").focus();
  });
}
