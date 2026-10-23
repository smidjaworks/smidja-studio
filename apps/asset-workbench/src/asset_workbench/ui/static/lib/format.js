"use strict";

// Small text and number helpers the pages share.

// The last segment of a path, either slash style; the path itself if it has none, "" for none.
export function folderName(path) {
  const text = path == null ? "" : String(path);
  return text.split(/[\\/]/).filter(Boolean).pop() || text;
}

// "3 prompts", "1 prompt".
export function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

// "340 KB", "18 MB": a size on disk.
export function bytesText(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / 1024 / 1024).toFixed(bytes < 1e7 ? 1 : 0)} MB`;
}

export function clamp(value, lo, hi) {
  return Math.max(lo, Math.min(hi, value));
}

// A zero-padded counter, "01".
export function pad(n, width = 2) {
  return String(n).padStart(width, "0");
}
