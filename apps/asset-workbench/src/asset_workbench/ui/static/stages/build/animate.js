"use strict";

// A saved sheet's named animations: the list the atlas carries on the left, and the one chosen
// played on the right, at build-animation's timing knobs. Nothing is encoded to show it -- the
// page plays the sheet's frames (cut out at their boxes) at the durations the atlas will store.
// "save to sheet" stores the animation in the atlas by name, where the engine exports read it;
// a gif, apng or webp of it is a separate, optional preview file. The strip under the player is
// the whole sheet: a frame is in the animation or not, and an included frame's repeat count is
// set on its tile, the same knob --repeat spells on the command line. An animation may be a
// flip of another (run_left of run): it keeps its source's frames and timing, mirrored, and the
// server puts the mirrored copies on the sheet when it is saved (see animate.py).
// A run (sheet grid + section loops canvas, L3) plays a stretch of frames several times over;
// one run may play until the game says, and the save then keeps the animation in three parts
// (name_start, name_loop, name_end), which the list shows as one row.
// Under the player, "what plays" (sheet canvas S7, animate_seq.tsx) draws the plan as a timeline
// or as the pictures grouped by pass.

import { useEffect, useLayoutEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { IconFilm, IconMinus, IconPlus, IconRepeat } from "../../ui/icons.js";
import { ContextMenu } from "../../ui/menus.js";
import { EmptySlot, EmptyState, Loading } from "../../ui/empty.js";
import * as api from "./api.js";
import { useBanner } from "../../ui/banner.js";
import { remember, remembered, useHistory, useKnobs, useUndoKeys } from "./stage_hooks.js";
import { usePlayer } from "../../lib/player.js";
import { useKeymap } from "../../lib/keymap.js";
import { moved } from "../../lib/collections.js";
import { Transport } from "../../shared/anim_play.js";
import { ReorderList, useReorder } from "../../ui/reorder.js";
import { PlayedSequence } from "./animate_seq.js";
import "./stage_keys.js";
import { folderName, plural } from "../../lib/format.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { Select } from "../../ui/select.js";

// What an animation is: kept with it in the atlas.
const TIMING = {
  frames: [],
  fps: 12,
  duration: "",
  durations: "",
  holds: "",
  loop: 0,
  reverse: false,
  boomerang: false,
};

// What only shapes a preview file of it, remembered between visits.
const FILE = {
  format: "gif",
  scale: "",
  resize: "",
  resample: "nearest",
  background: "none",
  colors: 256,
  dither: true,
  lossless: true,
  quality: 80,
};
const FILE_KEY = "animate.file";

// Compose times its drawn frames with the same knobs.
export const DEFAULTS = (({ frames, ...timing }) => ({ ...timing, ...FILE }))(TIMING);

// Frames are counted from 1 on the page and from 0 by the builder (canvas 2026-10-23 audit, 4A):
// a typed hold ("5-8=200") is shifted down on its way out and up on its way back. A 0 typed
// becomes "-1", which the builder turns down, rather than quietly meaning the first frame.
const shiftHold = (text, by) =>
  text.replace(/^(\d+)(?:-(\d+))?(?==)/, (_, a, b) => [a, b].filter((n) => n != null).map((n) => Number(n) + by).join("-"));
export const holdsOut = (text) => (text ? text.split(",").map((part) => part.trim()).filter(Boolean).map((part) => shiftHold(part, -1)) : []);
export const holdsIn = (list) => (list || []).map((part) => shiftHold(part, 1)).join(", ");

// `repeats` is {position: times}, positions counted in the frames played; `runs` are
// {start, end, times} in positions too (see runsAt).
export function payload(knobs, repeats = {}, runs = []) {
  return {
    ...(knobs.frames && knobs.frames.length ? { frames: knobs.frames } : {}),
    format: knobs.format,
    fps: knobs.fps === "" ? null : Number(knobs.fps),
    duration: knobs.duration === "" ? null : Number(knobs.duration),
    durations: knobs.durations || null,
    holds: holdsOut(knobs.holds),
    repeats: Object.entries(repeats)
      .filter(([, times]) => times > 1)
      .map(([index, times]) => `${index}=${times}`),
    loop: Number(knobs.loop),
    reverse: knobs.reverse,
    boomerang: knobs.boomerang,
    scale: knobs.scale === "" ? null : Number(knobs.scale),
    resize: knobs.resize || null,
    resample: knobs.resample,
    background: knobs.background,
    colors: Number(knobs.colors),
    dither: knobs.dither,
    lossless: knobs.lossless,
    quality: Number(knobs.quality),
    ...(runs.length ? { runs } : {}),
  };
}

export function playerStyle(plan, resample) {
  return (
    `width: ${plan.size[0]}px; max-width: 100%; image-rendering: ` +
    (resample === "nearest" ? "pixelated" : "auto")
  );
}

// The frames an animation is made of: its own list, or the whole sheet.
const baseOf = (knobs, count) =>
  knobs.frames && knobs.frames.length ? knobs.frames : Array.from({ length: count }, (_, i) => i);

// The page's repeats are by sheet frame; the server counts positions in the frames played.
function byPosition(repeats, base) {
  const out = {};
  for (const [src, times] of Object.entries(repeats)) {
    const at = base.indexOf(Number(src));
    if (at >= 0) out[at] = times;
  }
  return out;
}

// Runs are kept by sheet frame ({from, to, times}; `times` 0 plays until the game says), as
// repeats are, in the order they play; the server counts positions in the frames played.
function runsAt(runs, base) {
  const at = (src) => base.indexOf(src);
  return runs
    .map((r) => ({ start: Math.min(at(r.from), at(r.to)), end: Math.max(at(r.from), at(r.to)), times: r.times }))
    .filter((r) => r.start >= 0)
    .sort((a, b) => a.start - b.start);
}
const inOrder = (runs, base) => [...runs].sort((a, b) => base.indexOf(a.from) - base.indexOf(b.from));

// The runs as typed: frames as the strip numbers them, "3-6x3"; "x0" until the game says.
export const runsText = (runs) =>
  runs.map((r) => `${r.from === r.to ? r.from + 1 : `${r.from + 1}-${r.to + 1}`}x${r.times}`).join(", ");
export function parseRuns(text, base) {
  const out = [];
  for (const part of text.split(",").map((p) => p.trim()).filter(Boolean)) {
    const m = /^(\d+)(?:\s*-\s*(\d+))?\s*[x×*]\s*(\d+)$/i.exec(part);
    if (!m) return null;
    const a = Number(m[1]) - 1;
    const b = Number(m[2] ?? m[1]) - 1;
    const times = Number(m[3]);
    if (!base.includes(a) || !base.includes(b) || times > 99 || times === 1) return null;
    const [from, to] = base.indexOf(a) <= base.indexOf(b) ? [a, b] : [b, a];
    out.push({ from, to, times });
  }
  return inOrder(out, base);
}
const runLabel = (from, to) => (from === to ? `${from + 1}` : `${from + 1} – ${to + 1}`);

// An animation kept in parts (a run until the game says) is one row; its loop part holds the knobs.
function grouped(animations) {
  const rows = [];
  for (const a of animations) {
    if (!a.part_of) { rows.push(a); continue; }
    let row = rows.find((r) => r.parts && r.name === a.part_of);
    if (!row) { row = { name: a.part_of, parts: [], frames: [], durations: [], loop: 0 }; rows.push(row); }
    row.parts.push(a);
    row.frames = [...row.frames, ...a.frames];
    row.durations = [...row.durations, ...a.durations];
    if (a.knobs) row.knobs = a.knobs;
  }
  return rows;
}

// The frames a new animation starts on: the whole sheet, or, when other sets joined it, the open
// set's own (the sets' frames may not be the same size, and then do not play as one).
function startFrames(sets) {
  if (!sets || sets.length < 2) return [];
  const own = sets.find((s) => s.own) || sets[0];
  return Array.from({ length: own.count }, (_, i) => own.first + i);
}

// The animation's frames are all of the sheet's, in its order: it keeps no list of its own.
const isWhole = (frames, count) => frames.length === count && frames.every((f, i) => f === i);

// The strip's tiles, left to right: the sheet's frames, with the animation's own in the order it
// plays them in the places they take (sheet canvas, O1). A frame left out keeps its place; when
// the animation plays one frame twice in its list (stored by another tool) the sheet's order shows.
export function stripOrder(base, count) {
  const inside = new Set(base);
  if (inside.size !== base.length) return Array.from({ length: count }, (_, i) => i);
  let k = 0;
  return Array.from({ length: count }, (_, src) => (inside.has(src) ? base[k++] : src));
}

// An animation as the atlas keeps it, opened again as the knobs it was made with; a new one
// (`item` null) on the sheet's `sets`.
function opened(item, count, sets = []) {
  const kept = (item && item.knobs) || {};
  const knobs = {
    ...TIMING,
    frames: kept.frames || (item ? item.frames.filter((f, i, all) => all.indexOf(f) === i) : startFrames(sets)),
    fps: kept.fps ?? (item ? "" : TIMING.fps),
    duration: kept.duration ?? "",
    durations: kept.durations ?? "",
    holds: holdsIn(kept.holds),
    loop: kept.loop ?? (item ? item.loop : 0),
    reverse: !!kept.reverse,
    boomerang: !!kept.boomerang,
  };
  // Stored without the knobs that made it (by another tool): play it as it is, frame by frame.
  if (item && !item.knobs) {
    knobs.frames = item.frames;
    knobs.durations = item.durations.join(",");
  }
  const base = baseOf(knobs, count);
  const repeats = {};
  for (const text of kept.repeats || []) {
    const [at, times] = String(text).split("=").map(Number);
    if (base[at] !== undefined) repeats[base[at]] = times;
  }
  const runs = (kept.runs || [])
    .filter((r) => base[r.start] !== undefined && base[r.end] !== undefined)
    .map((r) => ({ from: base[r.start], to: base[r.end], times: r.times }));
  return { knobs, repeats, runs };
}

// Every frame of the sheet, in or out of the animation, its own in the order it plays them. What a
// click means is the `mode` over the strip (sheet canvas, R2). "frames": clicking a frame puts it
// in or takes it out, an included frame's stepper sets how many times it plays where it stands, and
// an included frame drags to play elsewhere (`reorder`, positions in `base`). "runs": the steppers
// hide, a click starts a run and a second one ends it (`onPick`), and a click on a run's outline
// selects it. Either way shift-click picks a stretch (a dashed outline) and right-click offers to
// make it a run; a run is an outline round its tiles with the tile's ×N badge, and the selected one
// has the clip player's drag ends.
function SheetStrip({ count, base, repeats, now, mode, onToggle, onPick, onCount, seam, seamAfter, runs, picking, selected,
  onShiftPick, onMenu, onSelectRun, onDragEnd, reorder, v }) {
  const picksRuns = mode === "runs";
  const strip = useRef(null);
  const [boxes, setBoxes] = useState(/** @type {{key: string, run: number, left: number, width: number}[]} */ ([]));
  const [dragging, setDragging] = useState(/** @type {{run: number, end: string} | null} */ (null));
  // The tile playing now is scrolled to, along the strip only: the page itself stays put, and a
  // menu open over it (which closes on a scroll) stays open.
  useEffect(() => {
    const el = strip.current;
    const tile = el && el.querySelector(".tile.now");
    if (!tile) return;
    const left = tile.offsetLeft - 8;
    const right = tile.offsetLeft + tile.offsetWidth + 8;
    if (left < el.scrollLeft) el.scrollLeft = left;
    else if (right > el.scrollLeft + el.clientWidth) el.scrollLeft = right - el.clientWidth;
  }, [now]);
  // Where each run (and the frames being picked) sits over the tiles, measured once they are laid out.
  useLayoutEffect(() => {
    const el = strip.current;
    if (!el) return;
    const spans = runs.map((r, i) => ({ key: `run-${r.from}`, run: i, from: r.from, to: r.to }));
    if (picking) spans.push({ key: "picking", run: -1, from: picking.from, to: picking.to });
    const next = [];
    for (const span of spans) {
      const a = el.querySelector(`.tile[data-src="${span.from}"]`);
      const b = el.querySelector(`.tile[data-src="${span.to}"]`);
      if (!a || !b) continue;
      const left = Math.min(a.offsetLeft, b.offsetLeft);
      const right = Math.max(a.offsetLeft + a.offsetWidth, b.offsetLeft + b.offsetWidth);
      next.push({ key: span.key, run: span.run, left, width: right - left });
    }
    setBoxes((old) => (JSON.stringify(old) === JSON.stringify(next) ? old : next));
  });
  const countOf = (src) => repeats[src] || 1;
  // The included frame nearest the pointer, for a run's end being dragged.
  const nearest = (x) => {
    let best = null;
    for (const tile of strip.current.querySelectorAll(".tile.in")) {
      const r = tile.getBoundingClientRect();
      const d = Math.abs(r.left + r.width / 2 - x);
      if (!best || d < best.d) best = { d, src: Number(tile.dataset.src) };
    }
    return best && best.src;
  };
  const badge = (run, on) => {
    const label = runLabel(run.from, run.to);
    if (run.times === 0) return html`<${IconRepeat} size="xs" />${on ? ` ${label}` : ""} until the game says`;
    return on ? `${label} ×${run.times}` : `×${run.times}`;
  };
  const order = stripOrder(base, count);
  const titleOf = (src, inside) => {
    if (!inside) return picksRuns ? `frame ${src + 1}: not in the animation` : `frame ${src + 1}: click to put it in`;
    if (picksRuns) {
      return picking ? `frame ${src + 1}: click to end the run here` : `frame ${src + 1}: click to start a run here`;
    }
    return `frame ${src + 1}: in the animation, plays ${countOf(src)}× (click to take it out, drag to play it elsewhere, shift-click to pick a run)`;
  };
  return html`<div class=${"strip sheet-strip" + (runs.length || picking ? " has-runs" : "") + (picksRuns ? " picks-runs" : "")} ref=${strip}
      role="group" aria-label="the sheet's frames"
      onPointerMove=${(e) => {
        if (!dragging || !(e.buttons & 1)) return;
        const src = nearest(e.clientX);
        if (src !== null) onDragEnd(dragging.run, dragging.end, src);
      }}
      onPointerUp=${() => setDragging(null)}>
    ${order.map((src) => {
      const inside = base.includes(src);
      const it = inside && reorder ? reorder.item(base.indexOf(src)) : { className: "", props: {} };
      return html`<div key=${src} data-src=${src} tabindex=${inside && reorder ? "0" : undefined}
        class=${"tile" + (inside ? " in" : " out") + (src === now ? " now" : "") + it.className}
        title=${titleOf(src, inside)}
        ...${it.props}
        onClick=${(e) => (e.shiftKey ? onShiftPick(src) : picksRuns ? onPick(src) : onToggle(src))}
        onContextMenu=${(e) => { if (!inside) return; e.preventDefault(); onMenu(src, { x: e.clientX, y: e.clientY }); }}>
        <img loading="lazy" draggable="false" alt=${"frame " + (src + 1)}
             src=${api.animate.thumbUrl(src, 96, v)} />
        ${inside && countOf(src) > 1 ? html`<span class="times">×${countOf(src)}</span>` : null}
        <div class="bar">
          ${inside && !picksRuns
            ? html`<button type="button" class="step-btn" title="play this frame less often" aria-label="less often" disabled=${countOf(src) <= 1}
                  onClick=${(event) => { event.stopPropagation(); onCount(src, countOf(src) - 1); }}><${IconMinus} size="xs" /></button>`
            : null}
          <span class="src">${src + 1}</span>
          ${inside && !picksRuns
            ? html`<button type="button" class="step-btn" title="play this frame more often" aria-label="more often"
                  onClick=${(event) => { event.stopPropagation(); onCount(src, countOf(src) + 1); }}><${IconPlus} size="xs" /></button>`
            : null}
        </div>
      </div>
      ${seam && seamAfter === src && html`<div class="seam-mark" title="the loop jumps here, back to its first frame">
        <span>seam</span><span>${seam.from + 1} → ${seam.to + 1}</span></div>`}`;
    })}
    ${seam && seamAfter == null && html`<div class="seam-mark" title="the loop jumps here, back to the first frame">
      <span>seam</span><span>${seam.from + 1} → ${seam.to + 1}</span></div>`}
    ${boxes.map((box) => {
      const run = box.run >= 0 ? runs[box.run] : null;
      const on = !!run && run.from === selected;
      // Picking runs, a run's outline takes the click: it selects the run, or lets go of the one selected.
      return html`<div key=${box.key} class=${"strip-run" + (!run ? " picking" : on ? " on" : "")}
          style=${`left: ${box.left - 4}px; width: ${box.width + 8}px`}
          onClick=${run && picksRuns ? (e) => { if (e.target === e.currentTarget) onSelectRun(run.from); } : undefined}
          onContextMenu=${run && picksRuns ? (e) => { e.preventDefault(); onMenu(run.from, { x: e.clientX, y: e.clientY }); } : undefined}
          title=${run && picksRuns ? (on ? "the run chosen: click to let go" : "click to choose this run") : undefined}>
        ${run && html`<button type="button" class="times" aria-pressed=${on}
          title=${run.times === 0 ? "plays until the game says: click to set it" : `plays ${run.times} times: click to set it`}
          onClick=${() => onSelectRun(run.from)}>${badge(run, on)}</button>`}
      </div>
      ${on && ["from", "to"].map((end) => html`<span key=${`${box.key}-${end}`} class="strip-run-end"
        style=${`left: ${end === "from" ? box.left - 4 : box.left + box.width + 4}px`}
        title=${end === "from" ? "drag: where the run starts" : "drag: where the run ends"}
        onPointerDown=${(e) => { e.preventDefault(); e.currentTarget.parentElement.setPointerCapture(e.pointerId); setDragging({ run: box.run, end }); }}></span>`)}`;
    })}
  </div>`;
}

// When the loop jumps where it starts again: the two frames, how far apart they are
// against a typical step, and what would close it. `inLoop` when it is a run's loop until the game
// says that jumps: there and back is not offered then (that loop plays forwards).
function SeamCard({ seam, onShow, onBoomerang, onFine, inLoop, v }) {
  return html`<div class="seam-card" role="group" aria-label="loop seam">
    <div class="seam-pair">
      <img src=${api.animate.thumbUrl(seam.from, 96, v)} alt=${"frame " + (seam.from + 1)} />
      <span aria-hidden="true">→</span>
      <img src=${api.animate.thumbUrl(seam.to, 96, v)} alt=${"frame " + (seam.to + 1)} />
    </div>
    <div class="seam-text">
      <b>the loop jumps where it starts again</b>
      <span>frame ${seam.from + 1} to ${seam.to + 1} differs by ${seam.difference.toFixed(2)}; a typical step
        is ${seam.typical.toFixed(2)}. Frame ${seam.from + 1} may be a frame too many (take it out of the
        ${inLoop ? "loop" : "animation"})${inLoop ? "." : ", or the cycle may need to play there and back."}</span>
    </div>
    <button class="btn tonal" onClick=${onShow}>show the seam</button>
    ${!inLoop && html`<button class="btn tonal" onClick=${onBoomerang}>play there and back</button>`}
    <button class="btn text" onClick=${onFine}>it is fine</button>
  </div>`;
}

// Counts the editors made, so each new draft keeps an undo history of its own.
let drafted = 0;

// One animation: its name, its timing, the player and the sheet strip. `item` is the saved
// animation (null for a new one); `start` what to open with (a draft left unsaved, or a copy).
function AnimationEditor({ sheet, item, start, names, onStored, onDraft, onRemoved }) {
  const showBanner = useBanner();
  const v = sheet.revision;
  const first = start || opened(item, sheet.count, sheet.sets);
  const [name, setName] = useState(first.name ?? (item ? item.name : ""));
  const [repeats, setRepeats] = useState(first.repeats);
  const [runs, setRuns] = useState(first.runs || []);
  const [picking, setPicking] = useState(/** @type {{anchor: number, from: number, to: number} | null} */ (null));
  const [selected, setSelected] = useState(/** @type {number | null} */ (null)); // the selected run's first frame
  const [menu, setMenu] = useState(/** @type {any} */ (null));
  const [runsDraft, setRunsDraft] = useState(/** @type {string | null} */ (null));
  const [plan, setPlan] = useState(null);
  const [fine, setFine] = useState(() => new Set());
  const order = plan ? plan.order : [];
  const durations = plan ? plan.effective : [];
  const parts = plan && plan.parts;
  // A loop until the game says goes round until "play the end", as the game will when it moves on.
  const ending = useRef(false);
  const pass = useRef(1);
  const next = (i) => {
    if (parts && !ending.current && i === parts.start + parts.loop - 1) {
      pass.current += 1;
      return parts.start;
    }
    if (i + 1 >= order.length) {
      ending.current = false;
      pass.current = 1;
      return 0;
    }
    return i + 1;
  };
  const player = usePlayer(order.length, (p) => durations[p], { next });
  const { at: position, setAt: setPosition, playing, setPlaying } = player;
  const [dirty, setDirty] = useState(!!start && !!start.dirty);

  const { knobs, set: setKnob, setKnobs, notify } = useKnobs(
    { ...first.knobs, ...remembered(FILE_KEY, FILE) },
    async (next, reps = repeats, rs = runs) => {
      try {
        const base = baseOf(next, sheet.count);
        setPlan(await api.animate.plan(payload(next, byPosition(reps, base), runsAt(rs, base))));
        ending.current = false;
        pass.current = 1;
        setPosition(0);
      } catch (error) {
        setPlan(null);
        showBanner.error(error);
      }
    },
    { initial: true }
  );

  // What is not saved goes back to the list when another animation is opened.
  const live = useRef(null);
  live.current = { knobs, repeats, runs, fine, name, dirty };
  useEffect(() => () => {
    const now = live.current;
    if (now.dirty) onDraft({ name: now.name, knobs: now.knobs, repeats: now.repeats, runs: now.runs, dirty: true });
  }, []);

  // Undo steps through the knobs, the frames, the repeats and the seams waved through: this
  // editor's own, never another new draft's.
  const [mount] = useState(() => (drafted += 1));
  const history = useHistory(`${v}:${item ? item.name : `new ${mount}`}`);
  const before = () => ({ ...live.current });
  const changed = () => setDirty(true);
  const set = (key, value) => {
    if (live.current.knobs[key] === value) return;
    history.record(before(), key);
    if (key in FILE) remember(FILE_KEY, { ...pickFile(knobs), [key]: value });
    else changed();
    setKnob(key, value);
  };
  const restore = (state) => {
    setKnobs(state.knobs);
    setRepeats(state.repeats);
    setRuns(state.runs);
    setRunsDraft(null);
    setFine(state.fine);
    setDirty(state.dirty);
    notify(state.knobs, state.repeats, state.runs);
  };
  useUndoKeys(
    () => { const state = history.undo(before()); if (state) restore(state); },
    () => { const state = history.redo(before()); if (state) restore(state); },
    "animate"
  );

  const base = baseOf(knobs, sheet.count);
  // The animation made of `now` (sheet frames, in the order they play); a run whose ends left goes
  // with them, and one the new order turned round or ran into another is kept the right way round
  // or let go.
  const reframe = (now) => {
    if (!now.length) { showBanner.error("an animation plays at least one frame"); return; }
    history.record(before());
    changed();
    const next = { ...knobs, frames: isWhole(now, sheet.count) ? [] : now };
    const pos = (f) => now.indexOf(f);
    const kept = [];
    for (const r of runs.filter((r) => now.includes(r.from) && now.includes(r.to))) {
      const run = pos(r.from) <= pos(r.to) ? r : { ...r, from: r.to, to: r.from };
      if (!kept.some((o) => pos(o.from) <= pos(run.to) && pos(run.from) <= pos(o.to))) kept.push(run);
    }
    const sorted = inOrder(kept, now);
    setKnobs(next);
    setRuns(sorted);
    setPicking(null);
    if (!sorted.some((r) => r.from === selected)) setSelected(null);
    notify(next, repeats, sorted);
  };
  // A frame put in takes its place on the strip: after the animation's frames shown before it.
  const toggle = (src) => {
    if (base.includes(src)) { reframe(base.filter((f) => f !== src)); return; }
    const strip = stripOrder(base, sheet.count);
    const before = strip.slice(0, strip.indexOf(src)).filter((f) => base.includes(f));
    const at = before.length ? base.indexOf(before[before.length - 1]) + 1 : 0;
    reframe([...base.slice(0, at), src, ...base.slice(at)]);
  };
  // A frame dragged to play elsewhere (sheet canvas, O1): the sheet itself does not change.
  const unique = new Set(base).size === base.length;
  const reorder = useReorder((from, to) => reframe(moved(base, from, to)), { count: base.length, axis: "x", disabled: !unique });
  // What a click on the strip means (sheet canvas, R2): frames in or out, or picking runs.
  const [mode, setModeState] = useState("frames");
  const setMode = (to) => { setModeState(to); setPicking(null); };

  // ---- runs
  const at = (src) => base.indexOf(src);
  const hasUntil = runs.some((r) => r.times === 0);
  const clashes = (from, to, except = null) =>
    runs.some((r) => r.from !== except && at(r.from) <= at(to) && at(from) <= at(r.to));
  const changeRuns = (list, { group = null, keepDraft = false } = {}) => {
    const sorted = inOrder(list, base);
    history.record(before(), group);
    changed();
    setRuns(sorted);
    if (!keepDraft) setRunsDraft(null);
    notify(knobs, repeats, sorted);
  };
  const makeRun = (from, to, times) => {
    changeRuns([...runs, { from, to, times }]);
    setSelected(from);
    setPicking(null);
  };
  const shiftPick = (src) => {
    if (!base.includes(src)) return;
    setSelected(null);
    setPicking((p) => {
      const anchor = p ? p.anchor : src;
      const [from, to] = at(anchor) <= at(src) ? [anchor, src] : [src, anchor];
      return { anchor, from, to };
    });
  };
  // Picking runs: a click starts a run, a second one ends it there (the run is made, ×2, and
  // chosen to be set); the first frame clicked again lets go.
  const pickRun = (src) => {
    if (!base.includes(src)) return;
    if (!picking) {
      setSelected(null);
      setPicking({ anchor: src, from: src, to: src });
      return;
    }
    if (src === picking.anchor) { setPicking(null); return; }
    const [from, to] = at(picking.anchor) <= at(src) ? [picking.anchor, src] : [src, picking.anchor];
    if (clashes(from, to)) { showBanner.error(`frames ${runLabel(from, to)} share some with another run`); return; }
    makeRun(from, to, 2);
  };
  // Escape lets go of the frames picked, then of the run chosen; space plays and pauses.
  useKeymap("animate", {
    letGo: () => {
      if (picking) { setPicking(null); return true; }
      if (selected !== null) { setSelected(null); return true; }
      return false;
    },
    play: (event) => (order.length > 1 ? (event.preventDefault(), setPlaying((p) => !p), true) : false),
  });
  // The menu closes when the strip scrolls, as it does while playing, so a right-click pauses.
  const openMenu = (src, where) => {
    setPlaying(false);
    const run = runs.find((r) => at(r.from) <= at(src) && at(src) <= at(r.to));
    if (picking && at(picking.from) <= at(src) && at(src) <= at(picking.to)) {
      setMenu({ at: where, from: picking.from, to: picking.to });
    } else if (run) {
      setPicking(null);
      setSelected(run.from);
      setMenu({ at: where, run });
    } else {
      setPicking({ anchor: src, from: src, to: src });
      setMenu({ at: where, from: src, to: src });
    }
  };
  const menuItems = (m) => {
    if (m.run) return [{ id: "off", label: "take the run off" }];
    const label = runLabel(m.from, m.to);
    const busy = clashes(m.from, m.to);
    const turned = knobs.reverse || knobs.boomerang;
    return [
      { id: "times", label: `play ${label} more than once`, icon: html`<${IconRepeat} size="sm" />`,
        desc: busy ? "it shares frames with another run" : "a run: ×2, ×3… where it stands", disabled: busy },
      { id: "until", label: `loop ${label} until the game says`,
        desc: busy ? "it shares frames with another run" : hasUntil ? "another run already loops until the game says"
          : turned ? "turn reverse and boomerang off first" : "start, loop, end: three animations in Godot",
        disabled: busy || hasUntil || turned },
      "divider",
      { id: "out", label: `take ${label} out` },
    ];
  };
  const pickMenu = (id) => {
    const m = menu;
    if (id === "off") { changeRuns(runs.filter((r) => r !== m.run)); setSelected(null); return; }
    if (id === "times") { makeRun(m.from, m.to, 2); return; }
    if (id === "until") { makeRun(m.from, m.to, 0); return; }
    if (id === "out") reframe(base.filter((f) => at(f) < at(m.from) || at(f) > at(m.to)));
  };
  const dragEnd = (index, end, src) => {
    const run = runs[index];
    if (!run || run[end] === src) return;
    const moved = { ...run, [end]: src };
    const [from, to] = at(moved.from) <= at(moved.to) ? [moved.from, moved.to] : [moved.to, moved.from];
    if (clashes(from, to, run.from)) return;
    changeRuns(runs.map((r) => (r === run ? { ...r, from, to } : r)), { group: "drag-run" });
    setSelected(from);
  };
  const typeRuns = (text) => {
    setRunsDraft(text);
    const parsed = parseRuns(text, base);
    if (parsed && runsText(parsed) !== runsText(runs)) changeRuns(parsed, { group: "runs", keepDraft: true });
  };
  const chosen = runs.find((r) => r.from === selected) || null;
  const setTimes = (times) => {
    changeRuns(runs.map((r) => (r === chosen ? { ...r, times } : r)), { group: "run-times" });
  };
  const passText = () => {
    if (!plan || !order.length) return "";
    const p = Math.min(position, order.length - 1);
    if (parts && p >= parts.start && p < parts.start + parts.loop) {
      return `in the loop · pass ${pass.current}${ending.current ? " · the end next" : ""}`;
    }
    const where = plan.passes && plan.passes[p];
    const run = where && runs[where[0]];
    return run ? `frame ${order[p] + 1} · pass ${where[1]} of ${run.times}` : "";
  };
  const setCount = (src, times) => {
    const next = { ...repeats };
    if (times > 1) next[src] = times;
    else delete next[src];
    history.record(before());
    changed();
    setRepeats(next);
    notify(knobs, next);
  };

  const step = player.step;

  const seam = plan && plan.seam && plan.seam.jumps ? plan.seam : null;
  const seamKey = seam ? `${seam.from}-${seam.to}-${seam.difference}` : null;
  const showSeam = seam && !fine.has(seamKey);

  const timing = () => {
    const body = payload(knobs, byPosition(repeats, base), runsAt(runs, base));
    return Object.fromEntries([...Object.keys(TIMING), "runs"].filter((k) => k in body).map((k) => [k, body[k]]));
  };
  const store = async () => {
    try {
      const data = await api.animate.save({ name: name.trim(), previous: item ? item.name : null, knobs: timing() });
      setDirty(false);
      live.current.dirty = false;
      showBanner(`"${data.name}" saved on ${folderName(data.sheet)}`);
      onStored(data.animations, data.name);
    } catch (error) {
      showBanner.error(error);
    }
  };
  const writeFile = async () => {
    try {
      // The timing comes from the atlas; the defaults only fill the fields the server reads.
      const data = await api.animate.export({ name: item.name, knobs: payload({ ...TIMING, ...pickFile(knobs) }) });
      showBanner.done(`written to ${data.output}` + (data.note ? ` (${data.note})` : ""));
    } catch (error) {
      showBanner.error(error);
    }
  };
  const remove = async () => {
    const yes = await api.askFirst({ title: `remove “${item.name}” from the sheet?`,
      body: "The animation's frames and timing are taken out of the sheet; the frames themselves stay.", action: "remove" });
    if (!yes) return;
    try {
      const data = await api.animate.remove({ name: item.name });
      live.current.dirty = false;
      onRemoved(data.animations);
    } catch (error) {
      showBanner.error(error);
    }
  };

  const taken = name.trim() && name.trim() !== (item && item.name) && names.includes(name.trim());
  const loops = Number(knobs.loop) === 0 ? "loops forever" : `plays ${knobs.loop}×`;
  const summary = !plan ? ""
    : parts ? `${plan.played} played · start ${parts.start} · loop ${parts.loop} · end ${parts.end}`
    : `${plan.played} played · ${plan.total_ms} ms · ${loops}`;
  const stem = name.trim() || "name";
  const hint = passText();
  const loopRun = runs.find((r) => r.times === 0);
  const timesOptions = chosen ? [
    ...[2, 3, 4, ...(chosen.times > 4 ? [chosen.times] : [])].map((n) => [n, `×${n}`]),
    { value: 0, label: html`<span class="strip-run-until"><${IconRepeat} size="xs" /> until the game says</span>`,
      title: hasUntil && chosen.times !== 0 ? "another run already loops until the game says"
        : knobs.reverse || knobs.boomerang ? "turn reverse and boomerang off first" : "until the game says",
      disabled: chosen.times !== 0 && (hasUntil || knobs.reverse || knobs.boomerang) },
  ] : [];
  return html`<div class="anim-edit">
    <div class="anim-head">
      <${TextField} label="name" title="the animation's name, as the game will call it (idle, run, attack)"
        value=${name} placeholder="idle"
        onInput=${(e) => { setName(e.currentTarget.value); changed(); }} />
      <span class="anim-sum">${summary}
        ${dirty ? html`<span class="unsaved"> · not saved</span>` : null}</span>
      <span class="anim-acts">
      <button class="btn filled" disabled=${!plan || !name.trim() || taken} onClick=${store}
        title=${taken ? "another animation on this sheet has that name" : "keep it in the sheet's atlas, where the engine exports read it"}>
        save to sheet</button>
      </span>
    </div>
    <div class="knobs">
      <${NumberField} label="fps" title="frames per second; clear this to set a duration instead"
        min="0.1" step="0.5" value=${knobs.fps}
        onInput=${(e) => set("fps", e.currentTarget.value)} />
      <${NumberField} label="duration" title="milliseconds per frame, every frame"
        min="1" value=${knobs.duration} placeholder="ms"
        onInput=${(e) => set("duration", e.currentTarget.value)} />
      <${TextField} label="durations" title="milliseconds per frame, spelled out: 100x3,500,100x2"
        value=${knobs.durations} placeholder="100x3,500"
        onInput=${(e) => set("durations", e.currentTarget.value)} />
      <${TextField} label="holds" title="hold some frames longer: last=400, 5-8=200 (positions in the animation, from 1)"
        value=${knobs.holds} placeholder="last=400"
        onInput=${(e) => set("holds", e.currentTarget.value)} />
      <${TextField} label="runs" title="frames played more than once, one pass after another, numbered as on the strip: 3-6x3; x0 loops until the game says"
        value=${runsDraft ?? runsText(runs)} placeholder="3-6x3"
        onInput=${(e) => typeRuns(e.currentTarget.value)}
        onBlur=${() => {
          if (runsDraft !== null && !parseRuns(runsDraft, base)) {
            showBanner.error("runs are typed as frames and times, as the strip numbers them: 3-6x3, 8x2, or 4-6x0 to loop until the game says");
          }
          setRunsDraft(null);
        }} />
      <${NumberField} label="loop" title=${loopRun ? "the loop part loops until the game says; the start and the end play once" : "times it plays, 0 for forever"}
        min="0" value=${knobs.loop} disabled=${!!loopRun}
        onInput=${(e) => set("loop", e.currentTarget.value)} />
      <${Switch} label="reverse" title="play the frames backwards"
        checked=${knobs.reverse}
        onChange=${(e) => set("reverse", e.currentTarget.checked)} />
      <${Switch} label="boomerang" title="append the return leg for a ping-pong loop"
        checked=${knobs.boomerang}
        onChange=${(e) => set("boomerang", e.currentTarget.checked)} />
    </div>
    ${plan
      ? html`<div class="player">
          <div class="checker frame">
            ${order.length
              ? html`<img src=${api.animate.frameUrl(order[Math.min(position, order.length - 1)], v)}
                    style=${playerStyle(plan, knobs.resample)} alt="frame" />`
              : null}
          </div>
          <div class="controls">
            <${Transport} playing=${playing} onToggle=${() => setPlaying((p) => !p)} onStep=${step} disabled=${order.length < 2} keys="space">
              ${order.length ? position + 1 : 0} / ${order.length}<//>
            ${hint && html`<span class="hint mono">${hint}</span>`}
          </div>
        </div>`
      : html`<${EmptySlot} className="stage-slot" icon=${IconFilm}>set the knobs to see the animation<//>`}
    ${plan && order.length > 0 && html`<${PlayedSequence} plan=${plan} runs=${runs} selected=${selected} picking=${picking}
      base=${base} mode=${mode} position=${position} v=${v}
      onSeek=${(p) => { setPlaying(false); setPosition(p); }}
      onChooseRun=${(from) => { setPicking(null); setSelected(from); }} />`}
    <div class="strip-mode">
      <${Segmented} label="what a click on the strip does" value=${mode} onChange=${setMode}
        options=${[["frames", "frames"], ["runs", "runs"]]} />
      <span class="hint">${mode === "frames"
        ? "click a frame to put it in or take it out · − / + plays it less or more often · drag one to play it elsewhere"
        : picking
        ? `frame ${picking.anchor + 1} starts the run: click where it ends · click it again or press esc to let go`
        : "click a frame, then another: the run between · click a run to set it"}</span>
    </div>
    <${SheetStrip} v=${v} count=${sheet.count} base=${base} repeats=${repeats} mode=${mode}
      now=${order.length ? order[Math.min(position, order.length - 1)] : -1}
      onToggle=${(src) => { setPicking(null); toggle(src); }} onPick=${pickRun} onCount=${setCount}
      seam=${showSeam ? seam : null} seamAfter=${parts && loopRun ? loopRun.to : null}
      runs=${runs} picking=${picking} selected=${selected}
      onShiftPick=${shiftPick} onMenu=${openMenu} onSelectRun=${(from) => { setPicking(null); setSelected(from === selected ? null : from); }}
      onDragEnd=${dragEnd} reorder=${mode === "frames" && unique ? reorder : null} />
    ${mode === "frames" && unique && (reorder.held !== null || base.some((f, i) => i > 0 && f < base[i - 1])) && html`<p class="hint strip-order">
      drag a frame to play it elsewhere: ${(reorder.held !== null && reorder.over !== null ? moved(base, reorder.held, reorder.over) : base).map((f, i) => html`${i ? " " : ""}${
        reorder.held !== null && f === base[reorder.held] ? html`<b>${f + 1}</b>` : f + 1}`)} · the sheet does not change</p>`}
    ${chosen && html`<div class="strip-run-row" role="group" aria-label="the run">
      <span class="hint">${chosen.times === 0 ? "loop" : "run"} <b class="mono">${runLabel(chosen.from, chosen.to)}</b>
        · ${plural(at(chosen.to) - at(chosen.from) + 1, "frame")}</span>
      <${Segmented} label="how often the run plays" value=${chosen.times} options=${timesOptions} onChange=${setTimes} />
      ${chosen.times === 0 && html`<button type="button" class="btn tonal small" disabled=${!playing}
        title="leave the loop and play the end, as the game does when it moves on"
        onClick=${() => { ending.current = true; }}>play the end</button>`}
      <button type="button" class="btn text small" onClick=${() => { changeRuns(runs.filter((r) => r !== chosen)); setSelected(null); }}>
        take the run off</button>
      <span class="grow"></span>
      <span class="hint">${chosen.times === 0
        ? html`splits on save: <span class="mono">${stem}_start</span> · <span class="mono">${stem}_loop</span> · <span class="mono">${stem}_end</span>`
        : `the engines get ${runLabel(chosen.from, chosen.to)} written out ${chosen.times} times · the sheet does not grow`}</span>
    </div>`}
    ${menu && html`<${ContextMenu} at=${menu.at} label="the frames picked"
      head=${html`<span>${menu.run ? "run" : "frames"} <b class="mono">${menu.run ? runLabel(menu.run.from, menu.run.to) : runLabel(menu.from, menu.to)}</b></span>`}
      items=${menuItems(menu)} onPick=${pickMenu} onClose=${() => setMenu(null)} />`}
    ${showSeam
      ? html`<${SeamCard} v=${v} seam=${seam} inLoop=${!!parts}
          onShow=${() => { setPlaying(false); setPosition(order.length - 1); }}
          onBoomerang=${() => set("boomerang", true)}
          onFine=${() => { history.record(before()); setFine((now) => new Set([...now, seamKey])); }} />`
      : null}
    ${plan && plan.notes.length
      ? html`<div class="notes">${plan.notes.map((note) => html`<p class="note">${note}</p>`)}</div>`
      : null}
    <details class="anim-file">
      <summary>preview file${item ? ` · ${item.name}` : ""}</summary>
      <div class="knobs">
        <${Select} label="format" title="gif, apng or webp" value=${knobs.format}
          options=${["gif", "apng", "webp"]}
          onChange=${(e) => set("format", e.currentTarget.value)} />
        <${NumberField} label="scale" title="resize by a factor, e.g. 0.5" step="0.1"
          value=${knobs.scale} placeholder="1"
          onInput=${(e) => set("scale", e.currentTarget.value)} />
        <${TextField} label="resize" title="resize to an exact size, as WxH"
          value=${knobs.resize} placeholder="WxH"
          onInput=${(e) => set("resize", e.currentTarget.value)} />
        <${Select} label="resample" title="nearest keeps pixel art crisp" value=${knobs.resample}
          options=${["nearest", "bilinear", "bicubic", "lanczos"]}
          onChange=${(e) => set("resample", e.currentTarget.value)} />
        <${TextField} label="background" title="fill colour: none, #rrggbb[aa], a colour name, or r,g,b[,a]"
          value=${knobs.background}
          onInput=${(e) => set("background", e.currentTarget.value)} />
        ${knobs.format === "gif"
          ? html`<${NumberField} label="colors" title="gif palette size" min="2" max="256" value=${knobs.colors}
                onInput=${(e) => set("colors", e.currentTarget.value)} />
              <${Switch} label="dither" title="dither the gif palette" checked=${knobs.dither}
                onChange=${(e) => set("dither", e.currentTarget.checked)} />`
          : null}
        ${knobs.format === "webp"
          ? html`<${Switch} label="lossless" title="webp: compress losslessly" checked=${knobs.lossless}
                onChange=${(e) => set("lossless", e.currentTarget.checked)} />
              <${NumberField} label="quality" title="webp quality when not lossless" min="0" max="100"
                value=${knobs.quality} onInput=${(e) => set("quality", e.currentTarget.value)} />`
          : null}
        <button class="btn tonal" disabled=${!item || dirty || !!item.parts} onClick=${writeFile}
          title=${item && item.parts ? "it is kept in parts (start, loop, end): its loop has no single file"
            : !item || dirty ? "save it to the sheet first" : "encode this animation as a file, for assets and for sharing"}>
          write ${knobs.format} file</button>
      </div>
    </details>
    ${item && html`<div class="anim-foot">
      <button class="btn text danger" onClick=${remove}>remove "${item.name}" from the sheet…</button>
    </div>`}
  </div>`;
}

const FLIPS = [["h", "left – right"], ["v", "up – down"]];

// A name for a flip of `of` that no animation has: run -> run_left, then run_left_2.
function flipName(of, names, flip = "h") {
  const stem = `${of}_${flip === "h" ? "left" : "up"}`;
  let name = stem;
  for (let n = 2; names.includes(name); n++) name = `${stem}_${n}`;
  return name;
}

// A flip of another animation: its name and which way it mirrors; the order, timing and loop are
// its source's. It plays the source's frames mirrored, as the copies the save puts on the sheet will.
function FlipEditor({ sheet, item, of, names, onStored, onRemoved }) {
  const showBanner = useBanner();
  const v = sheet.revision;
  const source = sheet.animations.find((a) => a.name === (item ? item.flip_of : of));
  const [name, setName] = useState(item ? item.name : flipName(of, names));
  const [flip, setFlip] = useState(item ? item.flip : "h");
  const frames = source ? source.frames : [];
  const player = usePlayer(frames.length, (p) => source.durations[p]);
  const { at: position, playing, setPlaying } = player;
  useKeymap("animate", {
    play: (event) => (frames.length > 1 ? (event.preventDefault(), setPlaying((p) => !p), true) : false),
  });

  const store = async () => {
    try {
      const data = await api.animate.save({ name: name.trim(), previous: item ? item.name : null, flip_of: source.name, flip });
      showBanner(`"${data.name}" saved on ${folderName(data.sheet)}, mirrored from "${source.name}"`);
      onStored(data.animations, data.name);
    } catch (error) {
      showBanner.error(error);
    }
  };
  const remove = async () => {
    const yes = await api.askFirst({ title: `remove “${item.name}” from the sheet?`,
      body: `Its mirrored frames are taken off the sheet; "${source ? source.name : item.flip_of}" stays.`, action: "remove" });
    if (!yes) return;
    try {
      onRemoved((await api.animate.remove({ name: item.name })).animations);
    } catch (error) {
      showBanner.error(error);
    }
  };

  if (!source) return html`<${EmptySlot} className="stage-slot" icon=${IconFilm}>the animation it mirrors is gone<//>`;
  const trimmed = name.trim();
  const taken = trimmed && trimmed !== (item && item.name) && names.includes(trimmed);
  const same = item && trimmed === item.name && flip === item.flip;
  const ms = source.durations.reduce((t, d) => t + d, 0);
  const mirror = flip === "h" ? "transform: scaleX(-1);" : "transform: scaleY(-1);";
  return html`<div class="anim-edit">
    <div class="anim-head">
      <${TextField} label="name" title="the animation's name, as the game will call it (run_left)"
        value=${name} onInput=${(e) => setName(e.currentTarget.value)} />
      <span class="anim-sum">${frames.length} played · ${ms} ms · flip of "${source.name}"</span>
      <span class="anim-acts">
        <button class="btn filled" disabled=${!trimmed || taken || same} onClick=${store}
          title=${taken ? "another animation on this sheet has that name" : "keep it in the sheet's atlas; its mirrored frames go on the sheet"}>
          save to sheet</button>
      </span>
    </div>
    <div class="knobs">
      <${Segmented} label="mirror" value=${flip} options=${FLIPS} onChange=${setFlip} />
      <span class="anim-hint">timing, holds and loop follow "${source.name}", and change when it does</span>
    </div>
    <div class="player">
      <div class="checker frame">
        ${frames.length ? html`<img src=${api.animate.frameUrl(frames[Math.min(position, frames.length - 1)], v)} alt="frame"
          style=${`max-width: 100%; image-rendering: pixelated; ${mirror}`} />` : null}
      </div>
      <div class="controls">
        <${Transport} playing=${playing} onToggle=${() => setPlaying((p) => !p)} onStep=${player.step} disabled=${frames.length < 2} keys="space">
          ${frames.length ? position + 1 : 0} / ${frames.length}<//>
      </div>
    </div>
    <p class="anim-hint">Godot, Aseprite and Unity get it as a plain animation: the mirrored frames are packed onto the sheet. The atlas also says
      <code>flip_of</code> and <code>flip</code>, for an engine that would rather flip at play.</p>
    ${item && html`<div class="anim-foot">
      <button class="btn text danger" onClick=${remove}>remove "${item.name}" from the sheet…</button>
    </div>`}
  </div>`;
}

const pickFile = (knobs) => Object.fromEntries(Object.keys(FILE).map((k) => [k, knobs[k]]));

// The sheet's animations: the list, and the one chosen in the editor. `version` is the sheet's
// revision as the host last read it: it changes when the sheet's picture is written again, so
// its frames and animations are read anew.
export function SheetAnimations({ version, onSaved, onPack }) {
  const [sheet, setSheet] = useState(null);
  const [chosen, setChosen] = useState(null); // a name, "+new", or "+flip" (of `flipping`)
  const [flipping, setFlipping] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [fresh, setFresh] = useState(0);
  const showBanner = useBanner();

  useEffect(() => {
    let live = true;
    api.animate.state().then((data) => {
      if (!live) return;
      setSheet(data);
      const rows = grouped(data.animations);
      setChosen((now) => (now && (now === "+new" || rows.some((a) => a.name === now))
        ? now : rows.length ? rows[0].name : "+new"));
    }).catch((error) => showBanner.error(error));
    return () => { live = false; };
  }, [version]);

  if (!sheet) return html`<${Loading} slot className="stage-slot">reading the sheet…<//>`;
  if (!sheet.sheet) {
    return html`<${EmptyState} needs title="animations are made on a sheet"
      action=${onPack && html`<button type="button" class="btn filled" onClick=${onPack}>back to the sheet</button>`}>This set has
      no saved sheet yet. Save the sheet first; every animation then plays the sheet's own frames, trimmed and snapped the way
      the game gets them.<//>`;
  }

  const rows = grouped(sheet.animations);
  const names = [...new Set([...rows.map((a) => a.name), ...sheet.animations.map((a) => a.name)])];
  const item = rows.find((a) => a.name === chosen) || null;
  const open = (key) => { setChosen(key); setFresh((n) => n + 1); };
  const draftKey = item ? item.name : "+new";
  const keepDraft = (key) => (draft) => setDrafts((now) => ({ ...now, [key]: draft }));
  const stored = (animations, name) => {
    setSheet({ ...sheet, animations });
    setDrafts((now) => { const next = { ...now }; delete next[draftKey]; delete next[name]; return next; });
    setChosen(name);
    if (onSaved) onSaved();
  };
  const removed = (animations) => {
    setSheet({ ...sheet, animations });
    setDrafts((now) => { const next = { ...now }; delete next[draftKey]; return next; });
    open(animations.length ? grouped(animations)[0].name : "+new");
  };
  const copy = () => {
    const from = opened(item, sheet.count, sheet.sets);
    let n = 2;
    while (names.includes(`${item.name}-${n}`)) n += 1;
    setDrafts((now) => ({ ...now, "+new": { ...from, name: `${item.name}-${n}`, dirty: true } }));
    open("+new");
  };

  const flipOf = () => { setFlipping(item.name); open("+flip"); };
  // A flip keeps no draft: it has nothing to lose but its name and which way it mirrors.
  const storedFlip = (animations, name) => {
    setSheet({ ...sheet, animations });
    setChosen(name);
    if (onSaved) onSaved();
  };

  const summary = (a) => {
    if (a.flip_of) return `flip of ${a.flip_of} · ${a.flip === "v" ? "up – down" : "left – right"}`;
    const unique = [...new Set(a.frames)];
    if (a.parts) return `${plural(unique.length, "frame")} · ${a.parts.map((p) => p.part).join(", ")}`;
    const ms = a.durations.reduce((t, d) => t + d, 0);
    return `${plural(unique.length, "frame")} · ${ms} ms · ${a.loop ? `${a.loop}×` : "loops"}`;
  };

  // The list dragged into another order (sheet canvas, O1): the atlas keeps it, the engine files follow.
  const reorderRows = async (from, to) => {
    const names = moved(rows.map((a) => a.name), from, to);
    const place = new Map(names.map((n, i) => [n, i]));
    const before = sheet.animations;
    setSheet({ ...sheet, animations: [...before].sort((a, b) => place.get(a.part_of || a.name) - place.get(b.part_of || b.name)) });
    try {
      const data = await api.animate.order(names);
      setSheet((now) => ({ ...now, animations: data.animations }));
      if (onSaved) onSaved();
    } catch (error) {
      setSheet((now) => ({ ...now, animations: before }));
      showBanner.error(error);
    }
  };

  return html`<div class="anim-split">
    <div class="anim-list">
      <div class="card-label sub">animations on this sheet</div>
      <${ReorderList} items=${rows} keyOf=${(a) => a.name} onMove=${reorderRows} label="animations on this sheet"
        role="listbox" itemRole="none" renderItem=${(a) => html`<button type="button" role="option"
          aria-selected=${a.name === chosen} class=${"anim-item" + (a.name === chosen ? " on" : "")}
          onClick=${() => open(a.name)}>
          <span class="anim-name">${a.name}${drafts[a.name] ? html`<span class="unsaved-dot" title="not saved yet" aria-label="not saved yet"></span>` : null}</span>
          <span class="anim-meta">${summary(a)}</span>
        </button>`}>
        <button type="button" role="option" aria-selected=${chosen === "+new"}
          class=${"anim-item new" + (chosen === "+new" ? " on" : "")} onClick=${() => open("+new")}>
          + new animation${drafts["+new"] ? html`<span class="unsaved-dot" title="not saved yet" aria-label="not saved yet"></span>` : null}</button>
        ${chosen === "+flip" && html`<button type="button" role="option" aria-selected="true" class="anim-item new on">
          + flip of "${flipping}"</button>`}
      <//>
      ${item && !item.flip_of && html`<button type="button" class="btn text" onClick=${copy}>duplicate "${item.name}"</button>
        ${!item.parts && html`<button type="button" class="btn text" title="the same frames mirrored, kept in step with it" onClick=${flipOf}>+ flip of "${item.name}"</button>`}`}
      <p class="anim-hint">Frames are the sheet's (1–${sheet.count}); one frame can play in many animations.</p>
      ${sheet.behind && html`<p class="note-warn" role="note">The frames changed after this sheet was saved. The
        animations play the saved sheet; save the sheet again to play the new frames.</p>`}
    </div>
    ${chosen === "+flip" || (item && item.flip_of)
      ? html`<${FlipEditor} key=${`${version}:${chosen}:${fresh}`} sheet=${sheet} item=${chosen === "+flip" ? null : item}
          of=${flipping} names=${names} onStored=${storedFlip} onRemoved=${removed} />`
      : html`<${AnimationEditor} key=${`${version}:${draftKey}:${fresh}`} sheet=${sheet} item=${item}
          start=${drafts[draftKey] || null} names=${names}
          onStored=${stored} onRemoved=${removed} onDraft=${keepDraft(draftKey)} />`}
  </div>`;
}
