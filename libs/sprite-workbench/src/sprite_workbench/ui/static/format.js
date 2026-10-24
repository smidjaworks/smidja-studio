"use strict";

// Words for titles: the last word of a path, and a count with its noun.

// The last segment of a path, either slash style; the path itself if it has none, "" for none.
export function folderName(path) {
  const text = path == null ? "" : String(path);
  return text.split(/[\\/]/).filter(Boolean).pop() || text;
}

// "3 prompts", "1 prompt".
export function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}
