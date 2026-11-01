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

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { IconFilm, IconMinus, IconPlus, IconStepBack, IconStepForward } from "../../ui/icons.js";
import { EmptySlot, EmptyState, Loading } from "../../ui/empty.js";
import * as api from "./api.js";
import { useBanner } from "../../ui/banner.js";
import { remember, remembered, useHistory, useKnobs, usePlayer, useUndoKeys } from "./stage_hooks.js";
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

// `repeats` is {position: times}, positions counted in the frames played.
export function payload(knobs, repeats = {}) {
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

// An animation as the atlas keeps it, opened again as the knobs it was made with.
function opened(item, count) {
  const kept = (item && item.knobs) || {};
  const knobs = {
    ...TIMING,
    frames: kept.frames || (item ? item.frames.filter((f, i, all) => all.indexOf(f) === i) : []),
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
  return { knobs, repeats };
}

// Every frame of the sheet, in or out of the animation. Clicking a frame puts it in or takes it
// out; an included frame's stepper sets how many times it plays where it stands.
function SheetStrip({ count, base, repeats, now, onToggle, onCount, seam, v }) {
  const strip = useRef(null);
  useEffect(() => {
    const tile = strip.current && strip.current.querySelector(".tile.now");
    if (tile) tile.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [now]);
  const countOf = (src) => repeats[src] || 1;
  return html`<div class="strip sheet-strip" ref=${strip} role="group" aria-label="the sheet's frames">
    ${Array.from({ length: count }, (_, src) => {
      const inside = base.includes(src);
      return html`<div key=${src}
        class=${"tile" + (inside ? " in" : " out") + (src === now ? " now" : "")}
        title=${inside ? `frame ${src + 1}: in the animation, plays ${countOf(src)}× (click to take it out)` : `frame ${src + 1}: click to put it in`}
        onClick=${() => onToggle(src)}>
        <img loading="lazy" draggable="false" alt=${"frame " + (src + 1)}
             src=${api.animate.thumbUrl(src, 96, v)} />
        ${inside && countOf(src) > 1 ? html`<span class="times">×${countOf(src)}</span>` : null}
        <div class="bar">
          ${inside
            ? html`<button type="button" class="step-btn" title="play this frame less often" aria-label="less often" disabled=${countOf(src) <= 1}
                  onClick=${(event) => { event.stopPropagation(); onCount(src, countOf(src) - 1); }}><${IconMinus} size="xs" /></button>`
            : null}
          <span class="src">${src + 1}</span>
          ${inside
            ? html`<button type="button" class="step-btn" title="play this frame more often" aria-label="more often"
                  onClick=${(event) => { event.stopPropagation(); onCount(src, countOf(src) + 1); }}><${IconPlus} size="xs" /></button>`
            : null}
        </div>
      </div>`;
    })}
    ${seam && html`<div class="seam-mark" title="the loop jumps here, back to the first frame">
      <span>seam</span><span>${seam.from + 1} → ${seam.to + 1}</span></div>`}
  </div>`;
}

// When the loop jumps where it starts again: the two frames, how far apart they are
// against a typical step, and what would close it.
function SeamCard({ seam, onShow, onBoomerang, onFine, v }) {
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
        animation), or the cycle may need to play there and back.</span>
    </div>
    <button class="btn tonal" onClick=${onShow}>show the seam</button>
    <button class="btn tonal" onClick=${onBoomerang}>play there and back</button>
    <button class="btn text" onClick=${onFine}>it is fine</button>
  </div>`;
}

// One animation: its name, its timing, the player and the sheet strip. `item` is the saved
// animation (null for a new one); `start` what to open with (a draft left unsaved, or a copy).
function AnimationEditor({ sheet, item, start, names, onStored, onDraft, onRemoved }) {
  const showBanner = useBanner();
  const v = sheet.revision;
  const first = start || opened(item, sheet.count);
  const [name, setName] = useState(first.name ?? (item ? item.name : ""));
  const [repeats, setRepeats] = useState(first.repeats);
  const [plan, setPlan] = useState(null);
  const [fine, setFine] = useState(() => new Set());
  const order = plan ? plan.order : [];
  const durations = plan ? plan.effective : [];
  const player = usePlayer(order.length, (p) => durations[p]);
  const { at: position, setAt: setPosition, playing, setPlaying } = player;
  const [dirty, setDirty] = useState(!!start && !!start.dirty);

  const { knobs, set: setKnob, setKnobs, notify } = useKnobs(
    { ...first.knobs, ...remembered(FILE_KEY, FILE) },
    async (next, reps = repeats) => {
      try {
        setPlan(await api.animate.plan(payload(next, byPosition(reps, baseOf(next, sheet.count)))));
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
  live.current = { knobs, repeats, fine, name, dirty };
  useEffect(() => () => {
    const now = live.current;
    if (now.dirty) onDraft({ name: now.name, knobs: now.knobs, repeats: now.repeats, dirty: true });
  }, []);

  // Undo steps through the knobs, the frames, the repeats and the seams waved through.
  const history = useHistory(`${v}:${item ? item.name : "new"}`);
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
    setFine(state.fine);
    setDirty(state.dirty);
    notify(state.knobs, state.repeats);
  };
  useUndoKeys(
    () => { const state = history.undo(before()); if (state) restore(state); },
    () => { const state = history.redo(before()); if (state) restore(state); },
    "animate"
  );

  const base = baseOf(knobs, sheet.count);
  const toggle = (src) => {
    const now = base.includes(src) ? base.filter((f) => f !== src) : [...base, src].sort((a, b) => a - b);
    if (!now.length) { showBanner.error("an animation plays at least one frame"); return; }
    history.record(before());
    changed();
    const next = { ...knobs, frames: now.length === sheet.count ? [] : now };
    setKnobs(next);
    notify(next, repeats);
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
    const body = payload(knobs, byPosition(repeats, base));
    return Object.fromEntries(Object.keys(TIMING).filter((k) => k in body).map((k) => [k, body[k]]));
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
  return html`<div class="anim-edit">
    <div class="anim-head">
      <${TextField} label="name" title="the animation's name, as the game will call it (idle, run, attack)"
        value=${name} placeholder="idle"
        onInput=${(e) => { setName(e.currentTarget.value); changed(); }} />
      <span class="anim-sum">${plan ? `${plan.played} played · ${plan.total_ms} ms · ${loops}` : ""}
        ${dirty ? html`<span class="unsaved"> · not saved</span>` : null}</span>
      <span class="anim-acts">
      <button class="btn tonal" disabled=${order.length < 2} onClick=${() => setPlaying((p) => !p)}>
        ${playing ? "pause" : "play"}</button>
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
      <${NumberField} label="loop" title="times it plays, 0 for forever"
        min="0" value=${knobs.loop}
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
            <button type="button" class="icon-btn" aria-label="a frame back" title="a frame back" disabled=${!order.length} onClick=${() => step(-1)}><${IconStepBack} size="md" /></button>
            <span class="count">${order.length ? position + 1 : 0} / ${order.length}</span>
            <button type="button" class="icon-btn" aria-label="a frame on" title="a frame on" disabled=${!order.length} onClick=${() => step(1)}><${IconStepForward} size="md" /></button>
          </div>
        </div>`
      : html`<${EmptySlot} className="stage-slot" icon=${IconFilm}>set the knobs to see the animation<//>`}
    <${SheetStrip} v=${v} count=${sheet.count} base=${base} repeats=${repeats}
      now=${order.length ? order[Math.min(position, order.length - 1)] : -1}
      onToggle=${toggle} onCount=${setCount} seam=${showSeam ? seam : null} />
    ${showSeam
      ? html`<${SeamCard} v=${v} seam=${seam}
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
        <button class="btn tonal" disabled=${!item || dirty} onClick=${writeFile}
          title=${!item || dirty ? "save it to the sheet first" : "encode this animation as a file, for assets and for sharing"}>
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
        <button class="btn tonal" disabled=${frames.length < 2} onClick=${() => setPlaying((p) => !p)}>${playing ? "pause" : "play"}</button>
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
        <button type="button" class="icon-btn" aria-label="a frame back" title="a frame back" disabled=${!frames.length} onClick=${() => player.step(-1)}><${IconStepBack} size="md" /></button>
        <span class="count">${frames.length ? position + 1 : 0} / ${frames.length}</span>
        <button type="button" class="icon-btn" aria-label="a frame on" title="a frame on" disabled=${!frames.length} onClick=${() => player.step(1)}><${IconStepForward} size="md" /></button>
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

// The sheet's animations: the list, and the one chosen in the editor. `version` changes when
// the sheet is saved again, so its frames and animations are read anew.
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
      setChosen((now) => (now && (now === "+new" || data.animations.some((a) => a.name === now))
        ? now : data.animations.length ? data.animations[0].name : "+new"));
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

  const names = sheet.animations.map((a) => a.name);
  const item = sheet.animations.find((a) => a.name === chosen) || null;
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
    open(animations.length ? animations[0].name : "+new");
  };
  const copy = () => {
    const from = opened(item, sheet.count);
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
    const ms = a.durations.reduce((t, d) => t + d, 0);
    return `${plural(unique.length, "frame")} · ${ms} ms · ${a.loop ? `${a.loop}×` : "loops"}`;
  };

  return html`<div class="anim-split">
    <div class="anim-list" role="listbox" aria-label="animations on this sheet">
      <div class="card-label sub">animations on this sheet</div>
      ${sheet.animations.map((a) => html`<button type="button" key=${a.name} role="option"
        aria-selected=${a.name === chosen} class=${"anim-item" + (a.name === chosen ? " on" : "")}
        onClick=${() => open(a.name)}>
        <span class="anim-name">${a.name}${drafts[a.name] ? html`<span class="unsaved-dot" title="not saved yet" aria-label="not saved yet"></span>` : null}</span>
        <span class="anim-meta">${summary(a)}</span>
      </button>`)}
      <button type="button" role="option" aria-selected=${chosen === "+new"}
        class=${"anim-item new" + (chosen === "+new" ? " on" : "")} onClick=${() => open("+new")}>
        + new animation${drafts["+new"] ? html`<span class="unsaved-dot" title="not saved yet" aria-label="not saved yet"></span>` : null}</button>
      ${chosen === "+flip" && html`<button type="button" role="option" aria-selected="true" class="anim-item new on">
        + flip of "${flipping}"</button>`}
      ${item && !item.flip_of && html`<button type="button" class="btn text" onClick=${copy}>duplicate "${item.name}"</button>
        <button type="button" class="btn text" title="the same frames mirrored, kept in step with it" onClick=${flipOf}>+ flip of "${item.name}"</button>`}
      <p class="anim-hint">Frames are the sheet's (1–${sheet.count}); one frame can play in many animations.</p>
    </div>
    ${chosen === "+flip" || (item && item.flip_of)
      ? html`<${FlipEditor} key=${`${version}:${chosen}:${fresh}`} sheet=${sheet} item=${chosen === "+flip" ? null : item}
          of=${flipping} names=${names} onStored=${storedFlip} onRemoved=${removed} />`
      : html`<${AnimationEditor} key=${`${version}:${draftKey}:${fresh}`} sheet=${sheet} item=${item}
          start=${drafts[draftKey] || null} names=${names}
          onStored=${stored} onRemoved=${removed} onDraft=${keepDraft(draftKey)} />`}
  </div>`;
}
