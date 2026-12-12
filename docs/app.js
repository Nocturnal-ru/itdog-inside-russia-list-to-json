import {GROUPS, normalizeQuery, findMatches, sourceURL} from "./matcher.mjs";

const $ = id => document.getElementById(id);
const form = $("search-form"), query = $("query"), results = $("results");
let index = null;
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const labels = {exact: "Exact", parent: "Parent", child: "Child"};
const MAX_ROWS = 100;

function renderGroup(key, title, matches) {
  const section = el("section", undefined, "group");
  const covered = matches.filter(x => x.match !== "child").length;
  const children = matches.length - covered;
  const head = el("div", undefined, "group-head");
  head.append(el("h3", title));
  head.append(el("span", covered ? "Есть покрытие" : children ? "Только дочерние" : "Нет совпадений",
    "state " + (covered ? "covered" : children ? "partial" : "absent")));
  section.append(head);
  const visible = $("show-child").checked ? matches : matches.filter(x => x.match !== "child");
  if (matches.length) section.append(el("p", "Точных/родительских: " + covered +
    " · Дочерних: " + children, "muted counts"));
  if (visible.length) {
    const list = el("ul", undefined, "matches");
    for (const match of visible.slice(0, MAX_ROWS)) {
      const row = el("li");
      const line = el("div", undefined, "match-line");
      line.append(el("code", match.domain), el("span", labels[match.match], "match-type " + match.match));
      if (match.kind === "exact") line.append(el("span", "full:", "muted"));
      row.append(line);
      const url = sourceURL(match, index.revisions);
      const name = match.path + (match.line ? ":" + match.line : "");
      if (url) {
        const link = el("a", name);
        link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer";
        row.append(link);
      } else row.append(el("span", name, "muted"));
      if (match.comment) row.append(el("p", match.comment, "comment"));
      list.append(row);
    }
    section.append(list);
    if (visible.length > MAX_ROWS) section.append(el("p", "Показано " + MAX_ROWS + " из " +
      visible.length + " совпадений. Уточни домен.", "muted"));
  }
  return section;
}

function search() {
  if (!index) return;
  results.replaceChildren();
  const inputs = query.value.trim().split(/[\s,;]+/).filter(Boolean);
  if (inputs.length > 50) {
    results.append(el("p", "За один запрос можно проверить не более 50 адресов.", "error"));
    return;
  }
  const seen = new Set();
  for (const input of inputs) {
    let domain;
    try { domain = normalizeQuery(input); }
    catch {
      results.append(el("p", "Не удалось распознать адрес: " + input, "error"));
      continue;
    }
    if (seen.has(domain)) continue;
    seen.add(domain);
    const card = el("article", undefined, "result");
    const hits = findMatches(domain, index.entries);
    card.append(el("h2", domain), el("p", hits.length + " записей во всех списках", "muted"));
    for (const [key, title] of GROUPS)
      card.append(renderGroup(key, title, hits.filter(x => x.group === key)));
    results.append(card);
  }
  if (!inputs.length) results.append(el("p", "Введи домен или URL.", "muted"));
}

form.addEventListener("submit", event => {event.preventDefault(); search();});
$("show-child").addEventListener("change", () => {if (results.childElementCount) search();});
$("clear").addEventListener("click", () => {query.value = ""; results.replaceChildren(); query.focus();});

async function load() {
  try {
    const response = await fetch("./domain-index.json", {cache: "no-cache", credentials: "omit"});
    if (!response.ok) throw new Error("HTTP " + response.status);
    const data = await response.json();
    if (data.version !== 1 || !Array.isArray(data.entries) || !Array.isArray(data.files) ||
        !data.revisions || !data.entries.length) throw new Error("Неверный формат индекса");
    index = data;
    const date = new Date(index.generated_at);
    $("status").textContent = "Обновлено: " + date.toLocaleString("ru-RU") +
      " · " + index.files.length + " файлов · " + index.entries.length + " записей";
    const meta = $("metadata-body");
    for (const [repo, sha] of Object.entries(index.revisions))
      meta.append(el("p", repo + ": " + sha, "revision"));
    meta.append(el("p", "Пропущено IP/CIDR: " + index.skipped.ip +
      " · неподдерживаемых правил: " + index.skipped.unsupported, "muted"));
    if (index.skipped.unsupported) meta.append(el("p",
      "Keyword, regexp и include не проверяются; отсутствие совпадений не гарантирует отсутствие таких правил.",
      "error"));
    $("metadata").hidden = false;
    $("submit").disabled = false;
  } catch (error) {
    $("status").textContent = "Не удалось загрузить индекс. Обнови страницу. " + error.message;
    $("status").className = "error";
  }
}
load();
