"use strict";

// Words for titles: the last word of a path.

// The last folder-ish word of a path.
export function folderName(path) {
  return String(path).split(/[\/]/).filter(Boolean).pop() || String(path);
}
