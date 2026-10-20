"use strict";

// What changed between two texts, word by word: the parts of `after` that are new, the parts of
// `before` that are gone, and the rest. Each part is { kind: "same" | "add" | "del", text }.
// Spacing is not compared (a saved prompt has it collapsed), so words are joined by one space.
export function diffWords(before, after) {
  const a = before.split(/\s+/).filter(Boolean);
  const b = after.split(/\s+/).filter(Boolean);
  // Longest common subsequence of words; prompts are a few hundred words at most.
  const rows = a.length + 1;
  const cols = b.length + 1;
  const table = Array.from({ length: rows }, () => new Array(cols).fill(0));
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      table[i][j] = a[i] === b[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
    }
  }
  const parts = [];
  const push = (kind, word) => {
    const last = parts[parts.length - 1];
    if (last && last.kind === kind) last.text += " " + word;
    else parts.push({ kind, text: word });
  };
  let i = 0;
  let j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { push("same", a[i]); i++; j++; }
    else if (j < b.length && (i === a.length || table[i][j + 1] >= table[i + 1][j])) { push("add", b[j]); j++; }
    else { push("del", a[i]); i++; }
  }
  return parts;
}
