"use strict";

// A song on the prompts step, for a music pipeline (MiniMax Music 3): its prompt is the caption
// (style, voice, arrangement) and its lyrics travel beside it, section tags such as `[verse]`
// each on a line of their own. The row shows the caption on one line and the song's sections
// as chips; editing it opens caption and lyrics as two tabs, with a strip that inserts a tag.

import { html } from "../lib/html.js";
import { useRef, useState } from "../vendor/hooks.module.js";
import { Segmented } from "../ui/components.js";

// The section tags Music 3 knows, in the order a song usually runs.
export const SONG_TAGS = ["intro", "verse", "pre-chorus", "chorus", "bridge", "hook", "inst", "solo", "outro"];

// What the writer is given for a music target: an idea, the person's own lyrics, or nothing to sing.
export const SONG_MODES = [
  ["idea", "an idea", "the writer makes up the words"],
  ["lyrics", "my lyrics", "the anchor is your lyrics: kept word for word, only their tags repaired"],
  ["instrumental", "instrumental", "no singing: lyrics of section tags only"],
];

const TAG = /^\s*\[([^\]]+)\]\s*$/;

// The song's sections, in order (`[verse]` -> "verse").
export const sectionsOf = (lyrics) =>
  (lyrics || "").split("\n").map((l) => TAG.exec(l)).filter(Boolean).map((m) => m[1].trim().toLowerCase());

// How many lines are sung: those that are not a tag.
export const sungLines = (lyrics) =>
  (lyrics || "").split("\n").filter((l) => l.trim() && !TAG.test(l)).length;

// The line under a song's caption: its sections as chips, and whether anything is sung.
export function SongLine({ lyrics }) {
  const sections = sectionsOf(lyrics);
  const sung = sungLines(lyrics);
  if (!sections.length && !sung) return null;
  return html`<div class="song-line">
    ${sections.map((s, i) => html`<span class="song-sec" key=${i}>${s}</span>`)}
    <span class="hint">${sung ? `${sung} ${sung === 1 ? "line" : "lines"} sung` : "instrumental"}</span>
  </div>`;
}

// Caption and lyrics as two tabs. A tag from the strip goes in on a line of its own, at the cursor.
export function SongEditor({ caption, lyrics, onCaption, onLyrics }) {
  const [tab, setTab] = useState("caption");
  const area = useRef(null);
  const insert = (tag) => {
    const text = lyrics || "";
    const el = area.current;
    const at = el ? el.selectionStart : text.length;
    const before = text.slice(0, at);
    const after = text.slice(at);
    const line = `${before && !before.endsWith("\n") ? "\n" : ""}[${tag}]\n`;
    onLyrics(before + line + after.replace(/^\n/, ""));
    requestAnimationFrame(() => {
      if (!area.current) return;
      const end = (before + line).length;
      area.current.focus();
      area.current.setSelectionRange(end, end);
    });
  };
  return html`<div class="song-editor">
    <${Segmented} label="caption or lyrics" value=${tab} onChange=${setTab}
      options=${[["caption", "caption"], ["lyrics", "lyrics"]]} />
    ${tab === "caption"
      ? html`<textarea aria-label="caption" value=${caption} onInput=${(e) => onCaption(e.target.value)}
          placeholder="genre and mood, then the voice, then the instruments and how it builds"></textarea>`
      : html`<div class="song-tags" role="group" aria-label="insert a section">
          ${SONG_TAGS.map((t) => html`<button type="button" class="btn text small" key=${t} onClick=${() => insert(t)}>[${t}]</button>`)}
        </div>
        <textarea ref=${area} aria-label="lyrics" class="song-lyrics" value=${lyrics || ""} onInput=${(e) => onLyrics(e.target.value)}
          placeholder=${"[verse]\nthe words, a line each\n[chorus]\n…"}></textarea>`}
  </div>`;
}
