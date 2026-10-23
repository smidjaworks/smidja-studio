"use strict";

// Words for titles: the last word of a path.

// The last segment of a path, either slash style; the path itself if it has none, "" for none.
export function folderName(path) {
  const text = path == null ? "" : String(path);
  return text.split(/[\\/]/).filter(Boolean).pop() || text;
}
