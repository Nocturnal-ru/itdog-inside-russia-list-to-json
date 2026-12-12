// Pure helpers shared by the browser and Node tests.
export const GROUPS = [
  ["own", "Nocturnal repo — категории"],
  ["custom", "Nocturnal repo — custom-rules.json"],
  ["upstream", "itdoginfo — Categories / Services"],
  ["inside", "itdoginfo — Russia/inside-raw.lst"],
  ["outside", "itdoginfo — Russia/outside-raw.lst"],
  ["ukraine", "itdoginfo — Ukraine/inside-raw.lst"],
  ["sources", "itdoginfo — src"],
];

export function normalizeQuery(value) {
  const raw = value.trim();
  if (!raw) throw new Error("Пустой запрос");
  const url = new URL(/^[a-z][a-z0-9+.-]*:\/\//i.test(raw) ? raw : "https://" + raw);
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password)
    throw new Error("Укажи домен или HTTP(S) URL");
  const host = url.hostname.toLowerCase().replace(/\.$/, "");
  if (!host || host.length > 253 || /^\d+(?:\.\d+){3}$/.test(host) ||
      !host.split(".").every(label => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label)))
    throw new Error("Некорректный домен (IP-адреса не поддерживаются)");
  return host;
}

export function matchKind(domain, entry) {
  const rule = entry.domain;
  if (entry.kind === "exact") {
    if (domain === rule) return "exact";
    return rule.endsWith("." + domain) ? "child" : null;
  }
  if (domain === rule) return "exact";
  const bare = rule.startsWith(".") ? rule.slice(1) : rule;
  if (domain.endsWith("." + bare)) return "parent";
  if (bare.endsWith("." + domain) || (rule.startsWith(".") && domain === bare))
    return "child";
  return null;
}

export function findMatches(domain, entries) {
  const rank = {exact: 0, parent: 1, child: 2};
  return entries.flatMap(entry => {
    const match = matchKind(domain, entry);
    return match ? [{...entry, match}] : [];
  }).sort((a, b) => rank[a.match] - rank[b.match] ||
    a.domain.localeCompare(b.domain) || a.path.localeCompare(b.path) ||
    (a.line || 0) - (b.line || 0));
}

export function sourceURL(entry, revisions) {
  const revision = revisions[entry.repo];
  if (!["Nocturnal-ru/itdog-inside-russia-list-to-json", "itdoginfo/allow-domains"].includes(entry.repo)
      || !/^[a-f0-9]{40}$/i.test(revision || "")) return null;
  const path = entry.path.split("/").map(encodeURIComponent).join("/");
  return "https://github.com/" + entry.repo + "/blob/" + revision + "/" + path +
    (Number.isInteger(entry.line) && entry.line > 0 ? "#L" + entry.line : "");
}
