"use strict";

// An item's history, for the viewer and the library drawer: the chain of what it was made
// from, back to the prompt that started it, and a strip of what was made from it. Every
// step opens; one that is no longer held shows from the snapshot taken when it was used.
// Opening goes through `openHistoryItem`, which the App answers (it may switch places).

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { EmptyState } from "../ui/empty.js";
import { IconClock } from "../ui/icons.js";
import * as api from "../lib/api.js";
import { sourceOf } from "./sources.js";
import { Thumb as Picture } from "./thumb.js";
import { agoText, dayText, plural } from "../lib/format.js";
import { errorText } from "../lib/i18n.js";

export const OPEN_ITEM_EVENT = "open-history-item";

// Ask the App to go to an item of a history: a render, a library entry or a frame set.
function openHistoryItem(node) {
  window.dispatchEvent(new CustomEvent(OPEN_ITEM_EVENT, { detail: node }));
}

// Past this many steps back the chain folds, the newest few shown.
const FOLD_AFTER = 4;
const MADE_SHOWN = 12;

// What a node is, in a word or two: a still, a clip, a frame set, a sheet in the library.
function kindWord(node) {
  return sourceOf(node).word(node);
}

const nameOf = (node) => sourceOf(node).name(node);

// How a step was used, as the rail says it: "start frame", "8 frames of", "packed from · picked, cut out".
function roleWords(link) {
  const role = link.role || link.op || "made from";
  const counted = link.count && role === "frames of" ? `${plural(link.count, "frame")} of` : role;
  return link.detail ? `${counted} · ${link.detail}` : counted;
}

// Within a day, how long ago; older, the day.
function when(iso) {
  const at = Date.parse(iso);
  return Number.isNaN(at) || Date.now() - at < 86400000 ? agoText(iso) : dayText(iso);
}

function meta(node) {
  const bits = [];
  if (node.workflow) bits.push(String(node.workflow).replace(/\.json$/, ""));
  if (node.seed != null) bits.push(`seed ${node.seed}`);
  const home = sourceOf(node).home;
  if (home) bits.push(home);
  else if (!node.here && node.project_name) bits.push(`in ${node.project_name}`);
  return bits.join(" · ");
}

const STATE_WORDS = { gone: "gone · from its snapshot", "on disk": "no longer held · file on disk" };

function Thumb({ node, size }) {
  return html`<span class=${"hist-thumb k-" + sourceOf(node).media(node)} style=${`--hist-thumb:${size}px`}>
    <${Picture} item=${node} src=${node.thumb || ""} />
  </span>`;
}

// One step of the chain: the item, how long ago, and a way to it.
function Step({ node, onOpen }) {
  const gone = node.state === "gone";
  return html`<div class=${"hist-card" + (gone ? " gone" : node.state === "on disk" ? " on-disk" : "")}>
    <button type="button" class="hist-card-main" disabled=${gone}
      title=${gone ? "this is no longer anywhere; the snapshot is what was kept" : `open this ${kindWord(node)}`}
      onClick=${() => onOpen(node)}>
      <${Thumb} node=${node} size=${40} />
      <span class="hist-card-text">
        <span class="hist-card-title"><b>${kindWord(node)}</b> <span class="mono">${nameOf(node)}</span></span>
        <span class="hist-card-meta">${STATE_WORDS[node.state] || meta(node)}</span>
      </span>
      <span class="hist-card-when mono">${when(node.at)}</span>
    </button>
    ${node.state === "on disk" && html`<a class="hist-file" target="_blank" rel="noopener"
      href=${api.lineage.fileUrl(node.kind, node.id, node.project)}>open the file</a>`}
  </div>`;
}

// The chain back from `item`: each level is the links to its parents; the walk goes on
// through the first, the others standing beside it.
function chainOf(item) {
  const levels = [];
  let node = item;
  while (node && node.parents && node.parents.length) {
    levels.push(node.parents);
    node = node.parents[0].node;
  }
  return { levels, root: node };
}

// What was made from an item, by how it was used and what it is: "start frame of 8 clips".
function groupsOf(links) {
  const groups = new Map();
  for (const link of links) {
    const key = `${link.role}|${kindWord(link.node)}|${link.node.kind}`;
    if (!groups.has(key)) groups.set(key, { key, role: link.role, links: [] });
    groups.get(key).links.push(link);
  }
  return [...groups.values()];
}

// A link's role read from the parent's side: the still was the "start frame of" a clip,
// the render was "kept as" a library still, the set was "packed into" a sheet.
const FORWARD = {
  "kept from": "kept as",
  "frames of": "frames in",
  "packed from": "packed into",
  "animated from": "animated into",
  "mirrored from": "mirrored into",
  "background removed from": "background removed into",
  "resized from": "resized into",
  "normalised from": "normalised into",
  "more like": "rendered again as",
};

function forward(role) {
  return FORWARD[role] || `${role || "used"} of`;
}

const PLURALS = { "frame set": "frame sets", still: "stills", clip: "clips", track: "tracks", sheet: "sheets", animation: "animations" };

function nounOf(node, n) {
  const word = kindWord(node);
  const noun = n === 1 ? word : PLURALS[word] || word + "s";
  const home = sourceOf(node).home;
  return home ? `${noun} in the ${home}` : noun;
}

function countMade(item) {
  return (item.children || []).length;
}

// `part`: "both" (the chain back and what was made from it) or "back" (the viewer's *made from*
// tab: the chain alone).
export function History({ kind, id, project = null, onOpen = openHistoryItem, empty, part = "both" }) {
  const name = part === "back" ? "made from" : "history";
  const [state, setState] = useState({ loading: true });
  const [unfolded, setUnfolded] = useState(false);
  useEffect(() => {
    let alive = true;
    setState({ loading: true });
    setUnfolded(false);
    api.lineage
      .history(kind, id, project)
      .then((d) => alive && setState({ data: d }))
      .catch((e) => alive && setState({ error: errorText(e) }));
    return () => { alive = false; };
  }, [kind, id, project]);

  const head = (summary) => html`<div class="lbx-block-head">
    <span class="lbx-label">${name}</span><span class="grow"></span>
    ${summary && html`<span class="hint hist-summary">${summary}</span>`}
  </div>`;

  if (state.loading)
    return html`<section class="lbx-block hist" aria-label=${name} aria-busy="true">${head("")}
      <div class="hist-skeleton"><span></span><span></span></div></section>`;
  if (state.error)
    return html`<section class="lbx-block hist" aria-label=${name}>${head("")}<p class="hint">${state.error}</p></section>`;

  const item = state.data.recorded ? state.data.item : null;
  const { levels, root } = item ? chainOf(item) : { levels: [], root: null };
  const made = item && part !== "back" ? item.children || [] : [];
  if (!levels.length && !made.length)
    return html`<section class="lbx-block hist" aria-label=${name}>${head("")}
      <${EmptyState} inline className="hist-empty" icon=${IconClock} title="no history yet">${empty
        || "Nothing went into this but its prompt, and nothing has been made from it yet."}<//>
    </section>`;

  const folded = !unfolded && levels.length > FOLD_AFTER;
  const shownLevels = folded ? levels.slice(0, FOLD_AFTER - 1) : levels;
  const summary = [
    levels.length ? `${plural(levels.length, "step")} back` : "",
    made.length ? `${made.length} made from it` : "",
  ].filter(Boolean).join(" · ");
  const prompt = !folded && root && root !== item && root.kind === "render" && root.prompt;

  return html`<section class="lbx-block hist" aria-label=${name}>
    ${head(summary)}
    ${levels.length > 0 && html`<ol class="hist-chain" aria-label="made from">
      ${shownLevels.map((links, depth) => html`<li key=${depth} class="hist-level">
        <span class="hist-role">${roleWords(links[0])}</span>
        ${links.map((link) => html`<${Step} key=${link.node.key} node=${link.node} onOpen=${onOpen} />`)}
        ${links.length > 1 && depth < shownLevels.length - 1 && html`<span class="hist-branch hint">
          the chain goes on from the first; open another to see its own</span>`}
      </li>`)}
      ${folded && html`<li class="hist-level hist-fold">
        <button type="button" class="btn text small" onClick=${() => setUnfolded(true)}>
          ${levels.length - shownLevels.length} earlier steps</button></li>`}
      ${prompt && html`<li class="hist-level hist-root">
        <span class="hist-role">from the prompt</span>
        <p class="hist-prompt" title=${prompt}>${prompt}</p></li>`}
    </ol>`}
    ${made.length > 0 && html`<div class="hist-made">
      <div class="lbx-label">made from this</div>
      ${groupsOf(made).map((group) => html`<div class="hist-group" key=${group.key}>
        <span class="hist-group-label"><span class="hist-role">${forward(group.role)}</span>
          <b>${group.links.length} ${nounOf(group.links[0].node, group.links.length)}</b></span>
        <ul class="hist-strip">
          ${group.links.slice(0, MADE_SHOWN).map((link) => html`<li key=${link.node.key}>
            <button type="button" class=${"hist-tile" + (link.node.state === "gone" ? " gone" : "")}
              disabled=${link.node.state === "gone"} onClick=${() => onOpen(link.node)}
              title=${`${kindWord(link.node)} ${nameOf(link.node)}${link.node.state === "gone" ? " (gone)" : ""}`}>
              <${Thumb} node=${link.node} size=${64} />
              ${countMade(link.node) > 0 && html`<span class="hist-tile-more" title="made from it in turn">+${countMade(link.node)}</span>`}
              <span class="hist-tile-name mono">${nameOf(link.node)}</span>
              <span class="hist-tile-when">${when(link.node.at)}</span>
            </button>
          </li>`)}
          ${group.links.length > MADE_SHOWN && html`<li class="hist-tile-rest hint">and ${group.links.length - MADE_SHOWN} more</li>`}
        </ul>
      </div>`)}
    </div>`}
  </section>`;
}
