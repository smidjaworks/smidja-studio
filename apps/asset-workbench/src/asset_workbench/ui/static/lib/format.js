"use strict";

// Small text and number helpers the pages share.

// The last segment of a path, either slash style; the path itself if it has none.
export function folderName(path) {
  return String(path).split(/[\\/]/).filter(Boolean).pop() || String(path);
}

// "3 prompts", "1 prompt".
export function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

export function clamp(value, lo, hi) {
  return Math.max(lo, Math.min(hi, value));
}

// A zero-padded counter, "01".
export function pad(n, width = 2) {
  return String(n).padStart(width, "0");
}
