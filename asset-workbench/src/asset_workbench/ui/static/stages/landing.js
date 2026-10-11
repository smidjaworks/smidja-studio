"use strict";

// The landing page: what shows with no project open. Saved projects come first,
// newest opened on top, since most visits are a return; each card previews its
// latest renders and says what it holds and where it stands. The dashed card
// beside them is the way in for something new, by idea or by footage.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { IconFilm, IconText } from "../ui/icons.js";

const PREVIEW_SLOTS = 4;

function folderName(path) {
  return String(path).split(/[\\/]/).filter(Boolean).pop() || String(path);
}

// "opened 3 days ago"; a project never opened since it was added says so.
function ago(stamp) {
  const then = Date.parse(stamp);
  if (!Number.isFinite(then)) return "not opened yet";
  const seconds = Math.max(0, (Date.now() - then) / 1000);
  const units = [["day", 86400], ["hour", 3600], ["minute", 60]];
  for (const [name, size] of units) {
    const n = Math.floor(seconds / size);
    if (n >= 1) return `opened ${n} ${name}${n === 1 ? "" : "s"} ago`;
  }
  return "opened just now";
}

function Previews({ entry, summary }) {
  const have = summary ? Math.min(summary.previews, PREVIEW_SLOTS) : 0;
  return html`<span class="proj-tiles">
    ${Array.from({ length: PREVIEW_SLOTS }, (_, i) =>
      html`<span class="proj-tile" key=${i}>
        ${i < have && html`<img alt="" loading="lazy"
          src=${api.projects.previewUrl(entry.id, i, 160, summary.renders)} />`}
      </span>`
    )}
  </span>`;
}

function Counts({ summary }) {
  const cells = [
    ["prompts", summary.prompts],
    ["renders", summary.renders],
    ["frames", summary.frames],
  ];
  return html`<span class="proj-counts">
    ${cells.map(([label, n]) => html`<span key=${label} class=${n === 0 ? "none" : ""}>
      <b>${n}</b><span>${label}</span>
    </span>`)}
  </span>`;
}

function Milestones({ summary }) {
  return html`<span class="proj-miles">
    ${summary.milestones.map((m) => html`<span key=${m.name} class=${m.state}>
      <i></i>${m.name}
    </span>`)}
  </span>`;
}

export function Landing({ entries, onOpen, onNew }) {
  const [summaries, setSummaries] = useState({});
  // A failed read just leaves the cards bare; opening a project never needs it.
  useEffect(() => {
    api.projects.summaries().then(setSummaries).catch(() => {});
  }, [entries.length]);

  const recent = [...entries].sort(
    (a, b) => (Date.parse(b.last_opened) || 0) - (Date.parse(a.last_opened) || 0)
  );
  return html`<div class="landing">
    <div class="hero">
      <img class="hero-mark" src="./logo.svg" alt="" />
      <h1>${recent.length ? "pick up where you left off" : "make something worth animating"}</h1>
      <p>write prompts, render them, then turn the keepers into sprite sheets and animations.</p>
    </div>

    ${recent.length > 0 && html`<div class="landing-label">recent projects</div>`}
    <div class="proj-grid">
      ${recent.map((entry, i) => {
        const summary = summaries[entry.id];
        return html`<button class=${"proj-card" + (i === 0 ? " first" : "")} key=${entry.id}
          title=${entry.path} onClick=${() => onOpen(entry.id)}>
          <${Previews} entry=${entry} summary=${summary} />
          <span class="proj-name">${entry.label || folderName(entry.path)}</span>
          <span class="proj-path">${entry.path}</span>
          ${summary && html`<${Counts} summary=${summary} />`}
          ${summary && html`<${Milestones} summary=${summary} />`}
          <span class="proj-foot">
            <span class="proj-when">${ago(entry.last_opened)}</span>
            <span class="proj-go">${i === 0 ? "continue" : "open"} →</span>
          </span>
        </button>`;
      })}
      <div class="proj-card new">
        <span class="proj-name">start something new</span>
        <button class="door" onClick=${() => onNew("idea")}>
          <span class="proj-icon"><${IconText} size=${16} /></span>
          <span class="door-text"><b>from an idea</b><span>prompts, then renders</span></span>
        </button>
        <button class="door" onClick=${() => onNew("frames")}>
          <span class="proj-icon"><${IconFilm} size=${16} /></span>
          <span class="door-text"><b>from footage</b><span>a video or a folder of frames</span></span>
        </button>
      </div>
    </div>
  </div>`;
}
