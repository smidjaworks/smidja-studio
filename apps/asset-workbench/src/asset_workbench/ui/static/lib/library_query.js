"use strict";

// The library's search box and its collections: `tag:fox -tag:old project:"fox girl" kind:sheet
// starred:yes missing:yes walk`. The same words-and-terms shape as the prompt library's search
// (catalog/prompt_query.py), read here because the library filters the list in the page. A
// collection is one such string kept under a name. A term the box does not know, `http://x`,
// is an ordinary word, so a prompt with a colon in it can still be found.

const TERM = /(-?)(?:([A-Za-z]+):)?(?:"([^"]*)"|(\S+))/g;
const YES = new Set(["yes", "true", "1", "on"]);
const KINDS = new Set(["still", "clip", "track", "sheet", "animation"]);

export function parseLibraryQuery(text) {
  const query = { words: [], tags: [], notTags: [], projects: [], notProjects: [], kinds: [], starred: false, missing: false };
  for (const match of String(text || "").matchAll(TERM)) {
    const [whole, minus, rawKey, quoted, bare] = match;
    const value = (quoted !== undefined ? quoted : bare || "").trim();
    const key = (rawKey || "").toLowerCase();
    const word = value.toLowerCase();
    if (key === "tag" && value) (minus ? query.notTags : query.tags).push(word);
    else if (key === "project" && value) (minus ? query.notProjects : query.projects).push(word);
    else if (key === "kind" && !minus && KINDS.has(word)) query.kinds.push(word);
    else if (key === "starred" && !minus && value) query.starred = YES.has(word);
    else if (key === "missing" && !minus && value) query.missing = YES.has(word);
    else {
      // Not a term: the whole thing, key and dash included, is a word to find.
      const plain = (quoted !== undefined && !key && !minus ? quoted : whole).replace(/^"|"$/g, "").trim();
      if (plain) query.words.push(plain.split(/\s+/).join(" ").toLowerCase());
    }
  }
  return query;
}

export function isEmptyQuery(query) {
  return !(
    query.words.length || query.tags.length || query.notTags.length || query.projects.length ||
    query.notProjects.length || query.kinds.length || query.starred || query.missing
  );
}

// Whether a library entry answers the query: words in the prompt, label, project or a tag; every
// tag; any listed project or kind; none of the left-out ones.
export function matchesLibraryQuery(entry, query) {
  const tags = (Array.isArray(entry.tags) ? entry.tags : []).map((t) => String(t).toLowerCase());
  const project = String(entry.project || "").toLowerCase();
  const kind = entry.kind || "still";
  const hay = `${entry.prompt || ""} ${entry.label || ""} ${project} ${tags.join(" ")}`.toLowerCase();
  return (
    query.words.every((w) => hay.includes(w)) &&
    query.tags.every((t) => tags.includes(t)) &&
    !query.notTags.some((t) => tags.includes(t)) &&
    (!query.projects.length || query.projects.includes(project)) &&
    !query.notProjects.includes(project) &&
    (!query.kinds.length || query.kinds.includes(kind)) &&
    (!query.starred || !!entry.starred) &&
    (!query.missing || entry.exists === false)
  );
}

export function filterLibrary(entries, text) {
  const query = parseLibraryQuery(text);
  return isEmptyQuery(query) ? entries : entries.filter((e) => matchesLibraryQuery(e, query));
}
