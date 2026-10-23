"use strict";

// A song's lyrics read for what they hold (MiniMax Music 3): its sections, from the `[verse]`
// style tags each on a line of their own, and how many lines are sung. A track with none sung
// is instrumental. The prompts step, the gallery's track tiles and the viewer all read them so.

const TAG = /^\s*\[([^\]]+)\]\s*$/;

// The song's sections, in order (`[verse]` -> "verse").
export const sectionsOf = (lyrics) =>
  (lyrics || "").split("\n").map((l) => TAG.exec(l)).filter(Boolean).map((m) => m[1].trim().toLowerCase());

// How many lines are sung: those that are not a tag.
export const sungLines = (lyrics) =>
  (lyrics || "").split("\n").filter((l) => l.trim() && !TAG.test(l)).length;

export const isSung = (lyrics) => sungLines(lyrics) > 0;

// The lyrics as [{tag, lines}] blocks, for reading: the lines before any tag have no tag.
export function blocksOf(lyrics) {
  const blocks = [];
  for (const line of (lyrics || "").split("\n")) {
    const m = TAG.exec(line);
    if (m) blocks.push({ tag: m[1].trim().toLowerCase(), lines: [] });
    else if (line.trim()) {
      if (!blocks.length) blocks.push({ tag: null, lines: [] });
      blocks[blocks.length - 1].lines.push(line.trim());
    }
  }
  return blocks;
}
