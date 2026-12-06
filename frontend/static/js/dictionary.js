"use strict";

const dictionarySections = {
  python: "파이썬 문법",
  structures: "자료구조",
  algorithms: "알고리즘",
  techniques: "문제 풀이 기법",
  other: "기타 개념",
};
const dictionaryPageSize = 8;
const dictionaryOrder = new Intl.Collator("ko", {numeric: true});
const savedStatuses = {REVIEW: "다시 보기", MEMORIZED: "외웠어요"};
// Search names used in textbooks alongside the original six dictionary entries.
const dictionaryAliases = new Map([
  ["리스트", "list"],
  ["스택", "stack 후입선출"],
  ["큐", "queue 선입선출"],
  ["원형 큐", "circular queue"],
  ["BFS", "너비 우선 탐색 폭 우선 탐색 breadth first search breadth-first search"],
  ["이진 탐색", "binary search 이분 탐색"],
]);
let dictionaryEntries = [];
let dictionarySection = "all";
let dictionaryPage = 1;
let dictionaryReturnId = "dictionary-open";
let savedWords = new Map();

function resetDictionary() {
  dictionaryEntries = [];
  savedWords = new Map();
  dictionarySection = "all";
  dictionaryPage = 1;
  byId("dictionary-search").value = "";
  byId("saved-filters").hidden = true;
  byId("saved-section").replaceChildren(new Option("모든 분야", "all"));
  byId("saved-status").value = "all";
  for (const id of ["dictionary-filters", "dictionary-count", "dictionary-results", "dictionary-pages",
                    "saved-count", "saved-notice"]) {
    byId(id).replaceChildren();
  }
}

function localButton(label, callback) {
  const control = element("button", label);
  control.type = "button";
  control.addEventListener("click", callback);
  return control;
}

function savedWordCard(word) {
  const card = document.createElement("article");
  const title = element("h4", word.term);
  const status = document.createElement("select");
  status.setAttribute("aria-label", word.term + " 학습 상태");
  for (const [value, label] of Object.entries(savedStatuses)) status.add(new Option(label, value));
  status.value = word.status;
  const errorMessage = element("p", "");
  errorMessage.className = "saved-error";
  errorMessage.setAttribute("role", "alert");
  listen(status, "change", async () => {
    const owner = learner;
    byId("saved-notice").textContent = "";
    errorMessage.textContent = "";
    try {
      const updated = await request("/api/vocabulary/" + encodeURIComponent(word.id), {status: status.value}, "PATCH");
      if (owner !== learner) return;
      word.status = updated.status;
      status.value = updated.status;
      const filter = byId("saved-status").value;
      if (filter !== "all" && filter !== word.status) renderSavedWords();
      byId("saved-notice").textContent = word.term + " · " + savedStatuses[word.status] + " 상태로 저장했습니다.";
    } catch (error) {
      if (owner !== learner) throw error;
      status.value = word.status;
      errorMessage.textContent = "상태를 저장하지 못했습니다. 다시 선택해 주세요.";
    }
    requestAnimationFrame(() => {
      if (document.activeElement === document.body && owner === learner && !byId("words").hidden) {
        (status.isConnected ? status : byId("saved-count")).focus({preventScroll: true});
      }
    });
  });
  card.append(title, status, element("p", word.definition), errorMessage);
  return card;
}

function renderSavedWords() {
  const sectionSelect = byId("saved-section");
  const selectedStatus = byId("saved-status").value;
  const all = Array.from(savedWords.values()).sort((a, b) => dictionaryOrder.compare(a.term, b.term));
  const selectedSection = all.some(word => word.section === sectionSelect.value) ? sectionSelect.value : "all";
  const list = byId("word-list");
  list.replaceChildren();
  byId("saved-filters").hidden = !all.length;
  if (!all.length) {
    byId("saved-count").textContent = "";
    list.append(element("p", "아직 저장한 개념이 없습니다. 공용 사전이나 학습 중에 단어장에 저장할 수 있어요."));
    return;
  }
  sectionSelect.replaceChildren(new Option("모든 분야", "all"));
  let count = 0;
  for (const [section, title] of Object.entries(dictionarySections)) {
    const group = all.filter(word => word.section === section);
    if (!group.length) continue;
    sectionSelect.add(new Option(title + " (" + group.length + ")", section));
    if (selectedSection !== "all" && selectedSection !== section) continue;
    const matching = group.filter(word => selectedStatus === "all" || selectedStatus === word.status);
    if (!matching.length) continue;
    count += matching.length;
    list.append(element("h3", title), ...matching.map(savedWordCard));
  }
  sectionSelect.value = selectedSection;
  byId("saved-count").textContent = "저장한 개념 " + all.length + "개 중 " + count + "개 표시";
  if (!count) {
    list.append(element("p", "선택한 분야와 상태에 해당하는 개념이 없습니다."), localButton("필터 초기화", () => {
      sectionSelect.value = "all";
      byId("saved-status").value = "all";
      byId("saved-notice").textContent = "";
      renderSavedWords();
      sectionSelect.focus();
    }));
  }
}

function renderDictionaryPreview() {
  const preview = byId("dictionary-list");
  const filters = byId("dictionary-filters");
  preview.replaceChildren();
  filters.replaceChildren();
  for (const [key, title] of Object.entries({all: "전체", ...dictionarySections})) {
    const entries = key === "all" ? dictionaryEntries : dictionaryEntries.filter(item => item.section === key);
    if (!entries.length && key !== "all") continue;
    const filter = localButton(title + " " + entries.length, () => {
      dictionarySection = key;
      dictionaryPage = 1;
      renderDictionaryResults();
    });
    filter.dataset.section = key;
    filters.append(filter);
    if (key === "all") continue;
    const shortcut = localButton("", () => openDictionary(key, shortcut.id));
    shortcut.id = "dictionary-preview-" + key;
    shortcut.append(element("strong", title), element("span", entries.length + "개"));
    preview.append(shortcut);
  }
  if (!dictionaryEntries.length) preview.append(element("p", "아직 등록된 개념이 없습니다."));
}

function openDictionary(section = "all", returnId = "dictionary-open") {
  dictionaryReturnId = returnId;
  dictionarySection = section;
  dictionaryPage = 1;
  byId("dictionary-search").value = "";
  renderDictionaryResults();
  show("dictionary");
}

function dictionaryCard(entry) {
  const card = document.createElement("article");
  const copy = document.createElement("div");
  copy.append(element("h3", entry.name), element("p", entry.summary || entry.description));
  if (entry.summary && entry.description && entry.description !== entry.summary) {
    const details = document.createElement("details");
    details.append(element("summary", "자세한 설명"), element("p", entry.description));
    copy.append(details);
  }
  card.append(copy);
  if (entry.id) {
    const markSaved = () => {
      save.textContent = "저장됨";
      save.setAttribute("aria-label", entry.name + " 저장됨");
      save.setAttribute("aria-disabled", "true");
      save.disabled = true;
    };
    const save = button("단어장에 저장", async () => {
      const owner = learner;
      const word = await saveWord(entry);
      if (owner !== learner) return;
      savedWords.set(word.id, {section: entry.section, status: "REVIEW", ...word});
      if (save.isConnected) markSaved();
      else renderDictionaryResults();
    });
    save.className = "dictionary-save";
    save.setAttribute("aria-label", entry.name + " 단어장에 저장");
    if (savedWords.has(entry.id)) markSaved();
    card.append(save);
  }
  return card;
}

function goToDictionaryPage(page) {
  dictionaryPage = page;
  renderDictionaryResults();
  const position = byId("dictionary-count");
  position.focus({preventScroll: true});
  position.scrollIntoView({block: "start"});
}

function renderDictionaryPages(count) {
  const pages = byId("dictionary-pages");
  pages.replaceChildren();
  pages.hidden = count <= 1;
  if (pages.hidden) return;
  function pageButton(label, page, ariaLabel, disabled = false) {
    const control = localButton(label, () => goToDictionaryPage(page));
    control.setAttribute("aria-label", ariaLabel);
    if (disabled) {
      control.disabled = true;
      control.setAttribute("aria-disabled", "true");
    }
    return control;
  }
  pages.append(pageButton("이전", dictionaryPage - 1, "이전 페이지", dictionaryPage === 1));
  const numbers = [];
  for (let page = 1; page <= count; page++) {
    if (page === 1 || page === count || Math.abs(page - dictionaryPage) <= 1
        || (dictionaryPage <= 2 && page <= 3) || (dictionaryPage >= count - 1 && page >= count - 2)) {
      numbers.push(page);
    }
  }
  numbers.forEach((page, index) => {
    if (index && page > numbers[index - 1] + 1) {
      const gap = element("span", "…");
      gap.setAttribute("aria-hidden", "true");
      pages.append(gap);
    }
    const control = pageButton(String(page), page, page + "페이지");
    if (page === dictionaryPage) control.setAttribute("aria-current", "page");
    pages.append(control);
  });
  pages.append(pageButton("다음", dictionaryPage + 1, "다음 페이지", dictionaryPage === count));
}

function dictionarySearchText(text) {
  return text.normalize("NFKC").toLowerCase().replace(/\s+/g, "");
}

function renderDictionaryResults() {
  for (const filter of byId("dictionary-filters").children) {
    filter.setAttribute("aria-pressed", String(filter.dataset.section === dictionarySection));
  }
  const query = dictionarySearchText(byId("dictionary-search").value);
  const results = dictionaryEntries.filter(entry =>
    (dictionarySection === "all" || dictionarySection === entry.section)
    && (!query || [entry.name, entry.summary, entry.description, dictionaryAliases.get(entry.name) || ""]
      .some(field => dictionarySearchText(field).includes(query))));
  const start = (dictionaryPage - 1) * dictionaryPageSize;
  const shown = results.slice(start, start + dictionaryPageSize);
  byId("dictionary-count").textContent = results.length
    ? "총 " + results.length + "개 중 " + (start + 1) + "–" + (start + shown.length) + "번째 개념"
    : "검색 결과 0개";
  const list = byId("dictionary-results");
  list.replaceChildren();
  let lastSection;
  for (const entry of shown) {
    if (lastSection !== entry.section) {
      list.append(element("h2", dictionarySections[entry.section]));
      lastSection = entry.section;
    }
    list.append(dictionaryCard(entry));
  }
  if (!shown.length) {
    if (query || dictionarySection !== "all") {
      list.append(element("p", "조건에 맞는 개념이 없습니다."),
        localButton("전체 개념 보기", () => {
          dictionarySection = "all";
          dictionaryPage = 1;
          byId("dictionary-search").value = "";
          renderDictionaryResults();
          byId("dictionary-search").focus();
        }));
    } else {
      list.append(element("p", "아직 등록된 개념이 없습니다."));
    }
  }
  renderDictionaryPages(Math.ceil(results.length / dictionaryPageSize));
}

async function refreshSavedWords() {
  const owner = learner;
  byId("saved-filters").hidden = true;
  byId("saved-count").textContent = "";
  byId("saved-notice").textContent = "";
  byId("word-list").replaceChildren(element("p", "불러오는 중입니다."));
  try {
    const {items} = await request("/api/vocabulary");
    if (owner !== learner) return;
    savedWords = new Map(items.map(word => [word.id, {section: "other", status: "REVIEW", ...word}]));
    renderSavedWords();
  } catch (error) {
    if (owner !== learner) return;
    byId("word-list").replaceChildren(element("p", "내 단어장을 불러오지 못했습니다."),
      button("다시 불러오기", refreshSavedWords));
  }
}

async function openWords() {
  const owner = learner;
  resetDictionary();
  show("words");
  byId("dictionary-open").hidden = true;
  byId("dictionary-list").replaceChildren(element("p", "불러오는 중입니다."));
  const [, dictionary] = await Promise.allSettled([refreshSavedWords(), request("/api/concept-dictionary")]);
  if (owner !== learner) return;
  if (dictionary.status === "fulfilled") {
    const sectionKeys = Object.keys(dictionarySections);
    dictionaryEntries = dictionary.value.items.map(entry => ({
      ...entry, section: sectionKeys.includes(entry.section) ? entry.section : "other",
    })).sort((a, b) => sectionKeys.indexOf(a.section) - sectionKeys.indexOf(b.section)
      || dictionaryOrder.compare(a.name, b.name));
    byId("dictionary-open").hidden = false;
    renderDictionaryPreview();
  } else {
    byId("dictionary-list").replaceChildren(element("p", "공용 개념 사전을 불러오지 못했습니다."),
      button("다시 불러오기", openWords));
  }
}

function initDictionary() {
  action("nav-words", "click", openWords);
  for (const id of ["saved-section", "saved-status"]) {
    byId(id).addEventListener("change", () => {
      byId("saved-notice").textContent = "";
      renderSavedWords();
    });
  }
  byId("dictionary-open").addEventListener("click", () => openDictionary());
  action("dictionary-back", "click", async () => {
    show("words");
    await refreshSavedWords();
    requestAnimationFrame(() => {
      if (!byId("words").hidden) byId(dictionaryReturnId).focus();
    });
  });
  byId("dictionary-search").addEventListener("input", () => {
    dictionaryPage = 1;
    renderDictionaryResults();
  });
}
