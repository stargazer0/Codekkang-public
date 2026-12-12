// js/grade-detail.js - 채점 결과 상세 (보고서 2.1 · 3.3 grade 단계)
// 점수 · 판정(정답 / 오류 / 의도와 다름) · 항목별 점수와 감점 이유 · 틀린 줄 · 더 나은 방법 · 부족한 개념
// 백엔드 채점 응답에 이 항목들이 아직 없어서, 있으면 보여주고 없으면 아무것도 그리지 않는다 (D:\API_명세서.md)

const VERDICT_CLASS = { "정답": "ok", "오류": "bad", "의도와 다름": "intent" };

function gradeDetailHtml(d) {
  if (!d || typeof d !== "object") return "";
  const criteria = Array.isArray(d.criteria) ? d.criteria : [];
  const lines = Array.isArray(d.wrong_lines) ? d.wrong_lines : [];
  const missing = Array.isArray(d.missing_concepts) ? d.missing_concepts : [];
  const reqs = Array.isArray(d.requirements) ? d.requirements : [];
  if (!criteria.length && !lines.length && !missing.length && !d.better_approach && !reqs.length) return "";
  return `
    <div class="grade-detail">
      ${d.verdict || d.score !== undefined ? `<div class="gd-head">
        ${d.verdict ? `<span class="gd-verdict ${VERDICT_CLASS[d.verdict] || ""}">${escapeHtml(d.verdict)}</span>` : ""}
        ${d.score !== undefined && d.score !== null ? `<strong class="gd-score">${Number(d.score)} <small>/ 100점</small></strong>` : ""}
        ${d.verdict === "의도와 다름" ? '<small class="gd-intent-note">테스트는 통과했지만 이번에 연습할 방법을 쓰지 않았어요.</small>' : ""}
      </div>` : ""}
      ${criteria.length ? `<table class="gd-table">
        <thead><tr><th>채점 항목</th><th>점수</th><th>감점 이유</th></tr></thead>
        <tbody>${criteria.map(c => {
          const max = c.max_points ?? c.maxPoints ?? null;
          const lost = max !== null && Number(c.points) < Number(max);
          return `<tr class="${lost ? "lost" : ""}"><td>${escapeHtml(c.item || c.title || "")}</td>
            <td class="gd-pts">${Number(c.points)}${max !== null ? ` / ${Number(max)}` : ""}</td>
            <td>${lost ? escapeHtml(c.reason || "-") : "감점 없음"}</td></tr>`;
        }).join("")}</tbody></table>` : ""}
      ${reqs.length ? `<div class="gd-sec"><strong>요구사항 충족</strong><ul class="gd-reqs">${reqs.map(r =>
        `<li class="${r.met ? "ok" : "bad"}">${r.met ? "✓" : "✗"} ${escapeHtml(r.text || "")}</li>`).join("")}</ul></div>` : ""}
      ${lines.length ? `<div class="gd-sec"><strong>고칠 줄</strong><ul class="gd-lines">${lines.map(l =>
        `<li>${l.line ? `<code>${Number(l.line)}번째 줄</code> ` : ""}${escapeHtml(l.reason || "")}</li>`).join("")}</ul></div>` : ""}
      ${d.better_approach ? `<div class="gd-sec"><strong>더 나은 방법</strong><p>${fmt(d.better_approach)}</p></div>` : ""}
      ${missing.length ? `<div class="gd-sec"><strong>부족한 개념</strong>
        <div class="gd-concepts">${missing.map(m => `<button class="concept-pill gd-concept" type="button" data-gd-word="${escapeHtml(m)}" title="개념 단어장에 담기">＋ ${escapeHtml(m)}</button>`).join("")}</div>
        <small class="text-dim">누르면 개념 단어장 '내 단어'에 담을 수 있어요.</small></div>` : ""}
    </div>`;
}

// 부족한 개념 버튼 → 내 단어 추가 창 (단어 이름을 미리 채운다)
function bindGradeDetail(root) {
  if (!root) return;
  root.querySelectorAll("[data-gd-word]").forEach(b => b.addEventListener("click", () => {
    if (typeof openAddWord === "function") openAddWord({ source: "채점 결과", term: b.dataset.gdWord });
  }));
}
