"use strict";

// Words for titles and captions: the last word of a path, a byte count,
// a date.

// The last folder-ish word of a path.
export function folderName(path) {
  return String(path).split(/[\/]/).filter(Boolean).pop() || String(path);
}

export function formatBytes(n) {
  if (n < 1024) return n + " B";
  if (n < 1024 * 1024) return (n / 1024).toFixed(0) + " KB";
  return (n / 1024 / 1024).toFixed(1) + " MB";
}

export function formatDate(iso, full = false) {
  const date = new Date(iso);
  return full
    ? date.toLocaleString()
    : date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}
