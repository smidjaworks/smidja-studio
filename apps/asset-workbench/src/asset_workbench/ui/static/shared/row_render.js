"use strict";

// Render from the prompt list: one prompt, or the ones that changed, without going
// through Generate. The settings are the last render's (the server keeps them), so
// the only choices here are which prompts and how many images each.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { SelectBox } from "../ui/select.js";
import * as api from "../lib/api.js";
import { Thumb, renderRef } from "./thumb.js";
import { plural } from "../lib/format.js";
import { useAnswer } from "../lib/hooks.js";
import { IconPlay } from "../ui/icons.js";

export const COUNTS = [1, 2, 4, 8];

// Where each row stands. Rows are the list as the page shows it; a culled or blank
// row is not rendered, so the numbers a render uses count only the others. A row
// whose words were edited since the server last heard them counts as edited, so the
// state is right before "apply edits" is pressed.
export function rowStates(rows, coverage) {
  const served = coverage ? coverage.prompts : [];
  let slot = -1;
  return rows.map((row) => {
    if (row.culled || !row.prompt.trim()) return { slot: null, state: "skipped", takes: [], earlier: 0 };
    slot += 1;
    const known = served[slot];
    if (!known) return { slot, state: "never", takes: [], earlier: 0 };
    if (known.text === row.prompt) return { slot, state: known.state, takes: known.takes, earlier: known.earlier };
    // Edited here and not yet applied: it has renders only if its number does.
    const had = known.count + known.earlier;
    return { slot, state: had > 0 ? "edited" : "never", takes: [], earlier: had };
  });
}

// What the stage needs to render from its list: the coverage, a shared image count,
// and the two actions. `apply` commits the list first, so what is rendered is what
// is on screen.
export function useRowRender({ rows, apply, onChanged }) {
  const showBanner = useBanner();
  const track = useProgress();
  const [coverage, , load] = useAnswer(() => api.generate.coverage(), []);
  const [per, setPer] = useState(2);
  // The prompts (by slot) whose render is in the line. Only those wait: the line queues the
  // rest behind them, so another row can be sent while one renders.
  const [inLine, setInLine] = useState(() => new Set());

  const states = rowStates(rows, coverage);
  const todo = states.filter((s) => (s.state === "edited" || s.state === "never") && !inLine.has(s.slot));
  const ready = Boolean(coverage && coverage.recipe);

  const render = (asked) => {
    const slots = asked.filter((slot) => !inLine.has(slot));
    if (slots.length === 0) return Promise.resolve();
    const hold = (on) => setInLine((now) => {
      const next = new Set(now);
      for (const slot of slots) on ? next.add(slot) : next.delete(slot);
      return next;
    });
    hold(true);
    return apply()
      // A render belongs to the generate stage, which draws its progress in full. Filed under
      // "prompts" it would be taken for the prompt writer's job and hide the list while it ran.
      .then(() => {
        // Into the project's render line, behind whatever is already in it.
        return track("rendering", null, { stage: "generate", render: { kind: "prompts", body: { indices: slots, count: per } } });
      })
      .then((result) => {
        const made = (result.run_image_ids || []).length;
        const wanted = slots.length * per;
        showBanner.done(made === wanted ? `rendered ${plural(made, "image")}` : `rendered ${made} of ${wanted} images`);
        onChanged && onChanged();
      })
      .catch((e) => e.cancelled || showBanner.error(e))
      .then(() => load())
      .finally(() => hold(false));
  };

  return {
    coverage, states, per, setPer, ready, todo,
    rendering: (at) => inLine.has(states[at]?.slot),
    renderOne: (at) => render([states[at].slot]),
    // Several rows at once (the prompts step's selection); a culled or blank one is left out.
    renderSome: (ats) => render(ats.map((at) => states[at]?.slot).filter((slot) => slot != null)),
    renderTodo: () => render(todo.map((s) => s.slot)),
  };
}

const STATE_TEXT = { current: "rendered", edited: "edited, not rendered", never: "never rendered" };

// The line at the head of the list: how many prompts are behind their renders, and the
// one button that brings them up to date.
// `primary` false draws its button tonal, on a view whose one filled button is another (the
// prompts step's write button).
export function StaleNote({ rr, primary = true }) {
  // Before the first render there is nothing to be behind and no settings to reuse.
  if (!rr.ready) return null;
  const changed = rr.todo.filter((s) => s.state === "edited").length;
  const fresh = rr.todo.length - changed;
  if (rr.todo.length === 0 && !rr.coverage.moved) return null;
  const recipe = rr.coverage.recipe;
  return html`<div class="stale-note" role="status">
    <span class="stale-mark">!</span>
    <span class="stale-text">
      <b>${[changed && `${plural(changed, "prompt")} changed`, fresh && `${fresh} never rendered`].filter(Boolean).join(", ") || "prompt order changed"}</b>
      <span class="hint">renders use the last run's settings: ${recipe.size || "the preset's size"} · ${recipe.workflow} · ${recipe.images_per_prompt || 1} each</span>
      ${rr.coverage.moved && html`<span class="hint">some prompts moved to another number; a set built from these would be ordered differently.</span>`}
    </span>
    <span class="grow"></span>
    <span class="hint rr-per">images each
      <${SelectBox} label="images for each prompt" value=${String(rr.per)} options=${COUNTS.map(String)}
        onChange=${(e) => rr.setPer(Number(e.currentTarget.value))} /></span>
    <button type="button" class=${"btn small " + (primary ? "filled" : "tonal")} disabled=${rr.todo.length === 0}
      onClick=${rr.renderTodo}>render the ${rr.todo.length}</button>
  </div>`;
}

// What a row's state is called (rendered, edited since, never rendered), as `state` names it;
// null for none (skipped, or nothing rendered in this project yet).
export const renderStateOf = (rr, at) => {
  const s = rr.states[at];
  return rr.ready && s && STATE_TEXT[s.state] ? s.state : null;
};

// On one row: where it stands, and its own render button. `compact` (the prompts step's table)
// is the button alone, an icon with its count, the state being the table's own column.
export function RowRender({ rr, at, compact = false }) {
  const s = rr.states[at];
  if (!rr.ready || !s || s.state === "skipped") return null;
  if (compact) {
    return html`<button type="button" class="icon-btn rr-icon" disabled=${rr.rendering(at)}
      aria-label=${`render prompt ${at + 1}, ${plural(rr.per, "image")}`} title=${`render ×${rr.per}`}
      onClick=${() => rr.renderOne(at)}><${IconPlay} size="sm" /><span class="mono">×${rr.per}</span></button>`;
  }
  return html`<span class="row-render">
    <span class=${"render-state " + s.state}>${STATE_TEXT[s.state]}</span>
    <button type="button" class=${"btn small " + (s.state === "current" ? "tonal" : "filled")}
      disabled=${rr.rendering(at)}
      aria-label=${`render prompt ${at + 1}, ${plural(rr.per, "image")}`}
      onClick=${() => rr.renderOne(at)}>render ×${rr.per}</button>
  </span>`;
}

// The newest takes of a row, small, under its text. A take is the image itself, so it
// opens in the gallery's viewer through the stage's `onOpen`.
// `compact` (the prompts step's table) is up to three small thumbs, the whole a button to assets.
export function RowTakes({ rr, at, onOpen, compact = false }) {
  const s = rr.states[at];
  if (!s || (s.takes.length === 0 && s.earlier === 0)) return null;
  if (compact) {
    const said = s.takes.length ? plural(s.takes.length, "take") : "earlier takes only";
    return html`<button type="button" class="row-takes compact" onClick=${onOpen}
      title=${`${said} · open in assets`} aria-label=${`${said} of prompt ${at + 1}, open in assets`}>
      ${s.takes.slice(0, 3).map((id) => html`<${Thumb} key=${id} item=${renderRef(id)} w=${64} />`)}
      ${s.takes.length === 0 && html`<span class="hint">${s.earlier}</span>`}
    </button>`;
  }
  return html`<div class="row-takes">
    ${s.takes.map((id) => html`<${Thumb} key=${id} item=${renderRef(id)} w=${80} alt="a render of this prompt" />`)}
    <button type="button" class="btn text small" onClick=${onOpen}>
      ${s.takes.length ? `${plural(s.takes.length, "take")}` : "earlier takes only"}${s.earlier && s.takes.length ? ` · ${s.earlier} before the edit` : ""} · open in assets</button>
  </div>`;
}
