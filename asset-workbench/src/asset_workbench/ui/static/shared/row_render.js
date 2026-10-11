"use strict";

// Render from the prompt list: one prompt, or the ones that changed, without going
// through Generate. The settings are the last render's (the server keeps them), so
// the only choices here are which prompts and how many images each.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import * as api from "../lib/api.js";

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
  const [coverage, setCoverage] = useState(null);
  const [per, setPer] = useState(2);
  const [rendering, setRendering] = useState(false);

  const load = () => api.generate.coverage().then(setCoverage).catch(() => {});
  useEffect(() => { load(); }, []);

  const states = rowStates(rows, coverage);
  const todo = states.filter((s) => s.state === "edited" || s.state === "never");
  const ready = Boolean(coverage && coverage.recipe);

  const render = (slots) => {
    if (slots.length === 0 || rendering) return Promise.resolve();
    setRendering(true);
    return apply()
      // A render belongs to the generate stage, which draws its progress in full. Filed under
      // "prompts" it would be taken for the prompt writer's job and hide the list while it ran.
      .then(() => {
        const body = { indices: slots, count: per };
        return track("rendering", (id) => api.generate.prompts(body, id),
          { stage: "generate", exclusive: "render", again: { kind: "prompts", body } });
      })
      .then((result) => {
        const made = (result.run_image_ids || []).length;
        const wanted = slots.length * per;
        showBanner(made === wanted ? `rendered ${made} image${made === 1 ? "" : "s"}` : `rendered ${made} of ${wanted} images`);
        onChanged && onChanged();
      })
      .catch((e) => e.cancelled || showBanner(e, true))
      .then(() => load())
      .finally(() => setRendering(false));
  };

  return {
    coverage, states, per, setPer, rendering, ready, todo,
    renderOne: (at) => render([states[at].slot]),
    renderTodo: () => render(todo.map((s) => s.slot)),
  };
}

const STATE_TEXT = { current: "rendered", edited: "edited, not rendered", never: "never rendered" };

// The line at the head of the list: how many prompts are behind their renders, and the
// one button that brings them up to date.
export function StaleNote({ rr }) {
  // Before the first render there is nothing to be behind and no settings to reuse.
  if (!rr.ready) return null;
  const changed = rr.todo.filter((s) => s.state === "edited").length;
  const fresh = rr.todo.length - changed;
  if (rr.todo.length === 0 && !rr.coverage.moved) return null;
  const recipe = rr.coverage.recipe;
  return html`<div class="stale-note" role="status">
    <span class="stale-mark">!</span>
    <span class="stale-text">
      <b>${[changed && `${changed} prompt${changed === 1 ? "" : "s"} changed`, fresh && `${fresh} never rendered`].filter(Boolean).join(", ") || "prompt order changed"}</b>
      <span class="hint">renders use the last run's settings: ${recipe.size || "the preset's size"} · ${recipe.workflow} · ${recipe.images_per_prompt || 1} each</span>
      ${rr.coverage.moved && html`<span class="hint">some prompts moved to another number; a set built from these would be ordered differently.</span>`}
    </span>
    <span class="grow"></span>
    <label class="hint">images each
      <select class="select" aria-label="images for each prompt" value=${rr.per} onChange=${(e) => rr.setPer(Number(e.target.value))}>
        ${COUNTS.map((n) => html`<option key=${n} value=${n} selected=${n === rr.per}>${n}</option>`)}
      </select></label>
    <button type="button" class="btn filled small" disabled=${rr.rendering || rr.todo.length === 0}
      onClick=${rr.renderTodo}>render the ${rr.todo.length}</button>
  </div>`;
}

// On one row: where it stands, and its own render button.
export function RowRender({ rr, at }) {
  const s = rr.states[at];
  if (!rr.ready || !s || s.state === "skipped") return null;
  return html`<span class="row-render">
    <span class=${"render-state " + s.state}>${STATE_TEXT[s.state]}</span>
    <button type="button" class=${"btn small " + (s.state === "current" ? "tonal" : "filled")}
      disabled=${rr.rendering}
      aria-label=${`render prompt ${at + 1}, ${rr.per} image${rr.per === 1 ? "" : "s"}`}
      onClick=${() => rr.renderOne(at)}>render ×${rr.per}</button>
  </span>`;
}

// The newest takes of a row, small, under its text. A take is the image itself, so it
// opens in the gallery's viewer through the stage's `onOpen`.
export function RowTakes({ rr, at, onOpen }) {
  const s = rr.states[at];
  if (!s || (s.takes.length === 0 && s.earlier === 0)) return null;
  return html`<div class="row-takes">
    ${s.takes.map((id) => html`<img key=${id} src=${api.generate.thumbUrl(id, 80)} alt="a render of this prompt" loading="lazy" />`)}
    <button type="button" class="btn text small" onClick=${onOpen}>
      ${s.takes.length ? `${s.takes.length} take${s.takes.length === 1 ? "" : "s"}` : "earlier takes only"}${s.earlier && s.takes.length ? ` · ${s.earlier} before the edit` : ""} · open in the gallery</button>
  </div>`;
}
