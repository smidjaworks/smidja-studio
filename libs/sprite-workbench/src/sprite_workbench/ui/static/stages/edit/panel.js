"use strict";

// The properties panel at the right of the edit workspace: background
// removal as an explicit action with its knobs, the size the whole set is
// resized to, or saved at when the host keeps no sets (with what the server's
// preview says it will do), how tall the character is in each frame, the batch of checked
// frames, the active frame's history, and the reset / save foot. Each section
// folds to a line that says what it is set to, and one is open at a time, so
// the panel fits without scrolling. Props only; the arithmetic behind every
// button lives in index.js and store.js.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../html.js";
import { Check, HeightBars, NumberField, Select, TextField } from "../../components.js";
import { IconContrast, IconGrid } from "../../icons.js";
import { Pills } from "./pills.js";
import { boundsOf, countOf, entryOf, marked, shapeOf, summary as markSummary, withShape } from "./anchors.js";

// background-remover's methods, and what each is for, in one line.
const METHODS = {
  smooth: "anti-aliased art and video frames: fades and defringes the edge",
  pixel: "pixel art: the same key with hard edges, nothing faded",
  checker: "a painted transparency checkerboard: both squares go",
  outline: "a sprite with a closed dark outline, on any background",
  halo: "pixel art with a pale rim: hard key, rim repainted in sprite colours",
};

// A section: its head is the button that opens it, and says what it is set to
// while it is folded.
function Section({ title, summary, open, onToggle, className = "", children }) {
  return html`<section class=${"panel-section fold" + (open ? " open" : "") + (className ? " " + className : "")}>
    <button type="button" class="panel-head fold-head" aria-expanded=${open} onClick=${onToggle}>
      <span class="fold-chev" aria-hidden="true">▸</span>
      <span class="fold-title">${title}</span>
      <span class="panel-meta fold-sum" title=${summary}>${summary}</span>
    </button>
    ${open && html`<div class="panel-body">${children}</div>`}
  </section>`;
}

// One labelled slider on one row: the label, the track, the value.
function Range({ label, unit = "", title, min, max, value, onInput }) {
  return html`<label class="knob-row" title=${title}>
    <span class="row-label">${label}</span>
    <input type="range" min=${min} max=${max} value=${value}
           onInput=${(e) => onInput(Number(e.currentTarget.value))} />
    <b class="row-value">${value}${unit}</b>
  </label>`;
}

// What the background knobs are set to, in the few words the folded head has room for.
function bgSummary(bg) {
  const keyed = bg.method !== "checker" && bg.method !== "outline";
  const grid = bg.method !== "smooth" && bg.grid !== "off" ? `grid ${bg.grid === "size" ? bg.cell + "px" : "auto"}` : "";
  const mode = keyed ? (bg.mode === "colour" ? "colour key" : "auto") : "";
  return [bg.method, mode, grid].filter(Boolean).join(" · ");
}

function BackgroundSection({
  bg, setBg, busy, hasFrame, target, previewMask, onTogglePreview, comparing, onToggleCompare, onRemove,
  open, onToggle, more, onToggleMore, derives,
}) {
  const method = bg.method;
  const smooth = method === "smooth";
  // checker samples its two colours and outline keys none, so neither has a colour to pick.
  const keyed = method !== "checker" && method !== "outline";
  const colourKey = keyed && bg.mode === "colour";
  // The knobs seldom touched, behind "more": named on its button so nothing is out of sight unsaid.
  const extra = [
    !colourKey && method !== "outline" && "sample depth",
    smooth && "despill",
    method !== "outline" && "everywhere",
  ].filter(Boolean);
  // The mask and compare buttons are icons named by their titles: an aria-label
  // of "compare methods" would answer to the label "method" as well.
  return html`<${Section} title="background" summary=${bgSummary(bg)} open=${open} onToggle=${onToggle}>
    <${Select} label="method" title=${METHODS[method]} value=${method}
      options=${Object.keys(METHODS)}
      onChange=${(e) => setBg({ method: e.currentTarget.value })} />
    <p class="panel-hint one-line" title=${METHODS[method]}>${METHODS[method]}</p>
    ${keyed && html`<${Pills} label="mode" value=${bg.mode}
        options=${[["auto", "auto"], ["colour", "colour key"]]}
        onPick=${(mode) => setBg({ mode })} />`}
    ${colourKey &&
      html`<label class="knob-row">
        <span class="row-label">colour</span>
        <input type="color" class="swatch" value=${bg.colour}
               onInput=${(e) => setBg({ colour: e.currentTarget.value })} />
      </label>`}
    ${!smooth && html`<${Pills} label="pixel grid" value=${bg.grid}
        options=${[["off", "off"], ["auto", "auto"], ["size", "size"]]}
        onPick=${(grid) => setBg({ grid })} />`}
    ${!smooth && bg.grid === "size" &&
      html`<${Range} label="cell" unit="px" title="how many pixels one art pixel spans"
             min="2" max="64" value=${bg.cell} onInput=${(cell) => setBg({ cell })} />`}
    ${method === "outline"
      ? html`
          <${Range} label="outline darkness" title="how dark a pixel must be to count as outline"
            min="0" max="255" value=${bg.outlineDark} onInput=${(outlineDark) => setBg({ outlineDark })} />
          <${Range} label="close gaps" unit="px" title="bridges breaks in the outline up to twice this wide"
            min="0" max="6" value=${bg.outlineGap} onInput=${(outlineGap) => setBg({ outlineGap })} />`
      : html`<${Range} label="tolerance" min="0" max="128" value=${bg.tolerance}
               onInput=${(tolerance) => setBg({ tolerance })} />`}
    ${method === "halo" &&
      html`
        <${Range} label="halo width" unit="px" title="rows of kept pixels along the cut to repaint"
          min="0" max="8" value=${bg.haloWidth} onInput=${(haloWidth) => setBg({ haloWidth })} />
        <${Range} label="halo tolerance" title="how near the background a kept pixel may be and count as halo"
          min="0" max="255" value=${bg.haloTolerance} onInput=${(haloTolerance) => setBg({ haloTolerance })} />`}
    ${smooth &&
      html`
        <${Range} label="edge feather" unit="px" min="0" max="64" value=${bg.soft}
          onInput=${(soft) => setBg({ soft })} />
        <${Range} label="defringe" unit="px" min="0" max="8" value=${bg.defringe}
          title="clears the pale rim of background colour left on kept edge pixels"
          onInput=${(defringe) => setBg({ defringe })} />`}
    ${extra.length > 0 &&
      html`<button type="button" class="fold-more" aria-expanded=${more} title=${extra.join(", ")} onClick=${onToggleMore}>
        <span class="fold-chev" aria-hidden="true">▸</span>${more ? "less" : `more · ${extra.join(", ")}`}
      </button>`}
    ${more && !colourKey && method !== "outline" &&
      html`<${Range} label="sample depth" unit="px" min="1" max="8" value=${bg.border}
             onInput=${(border) => setBg({ border })} />`}
    ${more && smooth &&
      html`<${Check} label="despill faded edges" checked=${bg.despill}
        onChange=${(e) => setBg({ despill: e.currentTarget.checked })} />`}
    ${more && method !== "outline" &&
      html`<${Check} label="everywhere, not just from the edge" checked=${bg.everywhere}
        onChange=${(e) => setBg({ everywhere: e.currentTarget.checked })} />`}
    <div class="action-row">
      <button class="btn filled stacked" disabled=${busy || !hasFrame} onClick=${onRemove}>
        <span>remove background</span>
        <small>${derives ? `new set from ${target}` : `applies to ${target}`}</small>
      </button>
      <button type="button" class=${"btn tonal square" + (previewMask ? " on" : "")} disabled=${comparing}
              title=${previewMask ? "show frame" : "preview mask"}
              aria-pressed=${previewMask} onClick=${onTogglePreview}>
        <${IconContrast} size=${15} />
      </button>
      <button type="button" class=${"btn tonal square" + (comparing ? " on" : "")} disabled=${!hasFrame}
              title=${comparing ? "close compare" : "compare methods: the frame keyed every way, side by side"}
              aria-pressed=${comparing} onClick=${onToggleCompare}>
        <${IconGrid} size=${15} />
      </button>
    </div>
  <//>`;
}

// The sizes a game asks for most, then the art's own size and a typed one.
const SIZE_PRESETS = ["source", "art", "256", "128", "64", "48", "32", "24", "16", "custom"];
// The ones a click away, beside the full list.
const QUICK_SIZES = [["source", "source"], ["art", "art"], ["128", "128"], ["64", "64"], ["32", "32"]];

const RESAMPLES = {
  snap: "pixel art: one colour per painted block, then to the size with hard pixels",
  nearest: "hard pixels straight from the frame, soft edges and all",
  smooth: "blended, for art that is not pixel art",
};

const dims = (pair) => (pair ? `${pair[0]}×${pair[1]}` : "?");

// What the resize will do, as the preview of the set answered it: the source,
// the grid snapped to, the content after the snap and the trim, the size saved.
function readout(info) {
  const grid = info.art_pixel > 1 ? ` · ${info.art_pixel} px grid` : "";
  const placed = dims(info.to) === dims(info.content) ? "" : ` → ${dims(info.to)}`;
  return `${dims(info.from)}${grid} → ${dims(info.content)}${placed}`;
}

function sizeSummary(resize, info) {
  if (resize.preset === "source") return "source size";
  if (resize.preset === "art") return info ? `art · ${dims(info.to)}` : "art";
  const side = resize.preset === "custom" ? `${resize.width}×${resize.height}` : `${resize.preset}×${resize.preset}`;
  if (resize.fit === "stretch") return `${side} · stretch`;
  return `${side} · ${resize.fit} · ${resize.anchor}`;
}

function SizeSection({ resize, setResize, info, frameCount, open, onToggle, derives, ready, busy, onResize }) {
  const art = resize.preset === "art";
  const resizing = resize.preset !== "source";
  return html`<${Section} title="size" summary=${sizeSummary(resize, info)} open=${open} onToggle=${onToggle}
                          className="size-section">
    <${Select} label="size"
      title=${`every frame${frameCount ? ` · ${frameCount}` : ""} is ${derives ? "resized to" : "saved at"} this size`}
      value=${resize.preset} options=${SIZE_PRESETS}
      onChange=${(e) => setResize({ preset: e.currentTarget.value })} />
    <${Pills} value=${resize.preset} options=${QUICK_SIZES} onPick=${(preset) => setResize({ preset })} />
    ${resize.preset === "custom" &&
      html`<div class="pair">
        <${NumberField} label="width" min="1" max="4096" value=${resize.width}
          onInput=${(e) => setResize({ width: e.currentTarget.value })} />
        <${NumberField} label="height" min="1" max="4096" value=${resize.height}
          onInput=${(e) => setResize({ height: e.currentTarget.value })} />
      </div>`}
    ${resizing && !art &&
      html`<${Pills} label="fit" value=${resize.fit}
        options=${[["pad", "pad"], ["crop", "crop"], ["stretch", "stretch"]]}
        onPick=${(fit) => setResize({ fit })} />`}
    ${resizing && !art && resize.fit !== "stretch" &&
      html`<${Pills} label="anchor" value=${resize.anchor}
        options=${[["centre", "centre"], ["feet", "feet"]]}
        onPick=${(anchor) => setResize({ anchor })} />`}
    ${resizing && !art &&
      html`<${Select} label="resample" title=${RESAMPLES[resize.resample]} value=${resize.resample}
        options=${Object.keys(RESAMPLES)}
        onChange=${(e) => setResize({ resample: e.currentTarget.value })} />`}
    ${resizing &&
      html`<${Check} label="trim to the sprite first" checked=${resize.trim}
        onChange=${(e) => setResize({ trim: e.currentTarget.checked })} />`}
    ${art && html`<p class="panel-hint">one pixel per painted block, nothing scaled</p>`}
    ${resizing && info && !derives && html`<p class="panel-hint size-readout">${readout(info)}</p>`}
    ${resizing && info && info.note && html`<p class="panel-hint size-note">${info.note}</p>`}
    ${!resizing && html`<p class="panel-hint">${derives ? "pick a size to resize to." : "frames are saved at their own size."}</p>`}
    ${derives &&
      html`<div class="action-row resize-row">
        ${resizing && info && html`<p class="panel-hint size-readout" title=${readout(info)}>${readout(info)}</p>`}
        <button class="btn filled" disabled=${busy || !ready} onClick=${onResize}
                title=${`a new set of all ${frameCount} frames at this size; this one stays as it is`}>resize · new set</button>
      </div>`}
  <//>`;
}

// How tall the character is in each frame against the set's median, from the server's survey
// (size.py). Folded it says how many frames are off; open it shows the bars, where the set
// is brought to, and the way to a new set at one height.
function CharacterSection({
  survey, character, setCharacter, active, onPickFrame, derives, canNormalise, busy, onNormalise, onReport,
  standing, open, onToggle,
}) {
  const off = survey ? survey.flagged.length : 0;
  const summary = !survey ? "measuring…" : off ? `${off} of ${survey.frames.length} off size` : `${survey.median} px · even`;
  const custom = character.target === "custom";
  return html`<${Section} title="character" summary=${summary} open=${open} onToggle=${onToggle}
                          className=${"character-section" + (off ? " warn" : "")}>
    ${survey
      ? html`<${HeightBars} frames=${survey.frames} median=${survey.median} flag=${survey.flag}
                            active=${active} onPick=${onPickFrame} />`
      : html`<p class="panel-hint">measuring the character in each frame…</p>`}
    <${Pills} label="target" value=${character.target}
      options=${[
        ["median", "median"],
        ...(standing ? [["standing", `${standing.name} ${standing.height}`]] : []),
        ["custom", "custom"],
      ]}
      onPick=${(target) => setCharacter({ target })} />
    ${custom &&
      html`<${NumberField} label="height" min="1" max="4096" value=${character.height}
        onInput=${(e) => setCharacter({ height: e.currentTarget.value })} />`}
    <${Pills} label="anchor" value=${character.anchor}
      options=${[["feet", "feet"], ["centre", "centre"], ["top", "top"]]}
      onPick=${(anchor) => setCharacter({ anchor })} />
    <${NumberField} label="flag past %" title="a frame this far from the target is off size" min="1" max="100"
      value=${character.flag} onInput=${(e) => setCharacter({ flag: e.currentTarget.value })} />
    ${survey &&
      html`<p class="panel-hint">${off
        ? `frame${off === 1 ? "" : "s"} ${survey.flagged.map((i) => i + 1).join(" and ")} ${off === 1 ? "is" : "are"} rescaled; the other ${survey.frames.length - off} keep their pixels`
        : "every frame is inside the band; nothing would change"}</p>`}
    <div class="action-row">
      ${canNormalise &&
        html`<button class="btn filled" disabled=${busy || !survey || !off} onClick=${onNormalise}
                     title="a new set with every frame at this height; this one stays as it is">normalise · new set</button>`}
      <button class="btn tonal" disabled=${!survey} onClick=${onReport}
              title="copy the sizes as a table">report…</button>
    </div>
  <//>`;
}

// A pair or quad of whole numbers on one mark of the active frame. `fields` names them in order.
function MarkFields({ fields, value, onChange }) {
  return html`<div class="mark-fields">
    ${fields.map((name, i) => html`<${NumberField} key=${name} label=${name} min="0" value=${value[i]}
      onInput=${(e) => {
        const n = Math.round(Number(e.currentTarget.value));
        if (e.currentTarget.value === "" || Number.isNaN(n)) return;
        const next = [...value];
        next[i] = n;
        onChange(next);
      }} />`)}
  </div>`;
}

// Pivot, boxes and points of the active frame (anchors.js), by number as well as by hand on the
// canvas. Folded it says what the frame carries and how many frames carry anything.
function AnchorsSection({ held, active, size, anchors, setAnchors, act, frameCount, open, onToggle, MenuButton = null }) {
  const entry = entryOf(held, active);
  const names = held.points;
  const summary = marked(held) ? `${markSummary(held, active) || "none here"} · ${marked(held)}/${frameCount}` : "none yet";
  const box = (kind, label) => {
    const value = entry[kind];
    const shape = value ? shapeOf(value) : "";
    return html`<div class="mark-block">
      <div class="mark-head"><span class="row-label">${label}${value && html` <span class="size-chip">${shape}</span>`}</span>
        ${value
          ? html`<button type="button" class="btn text small" onClick=${() => act.clear(kind)}>remove</button>`
          : html`<button type="button" class="btn tonal small" disabled=${!size}
                         onClick=${() => act.add(kind)}>add</button>`}
      </div>
      ${value
        ? shape === "polygon"
          ? html`<p class="panel-hint">${value.points.length} corners inside ${boundsOf(value)[2]}×${boundsOf(value)[3]} at
              ${boundsOf(value)[0]}, ${boundsOf(value)[1]}; drag a corner on the canvas. It stays convex.</p>`
          : html`<${MarkFields} fields=${["x", "y", "w", "h"]} value=${boundsOf(value)} onChange=${(v) => act.set(kind, withShape(shape, v))} />`
        : html`<p class="panel-hint">none on this frame</p>`}
    </div>`;
  };
  // What each line of the clear menu would take, so nothing is guessed.
  const here = (scope) => countOf(held, scope, active);
  const everywhere = (scope) => countOf(held, scope);
  const picked = anchors.place === "point" ? (entry.points || {})[anchors.point] : entry[anchors.place];
  const line = (id, label, n, extra = {}) => ({ id, label, desc: String(n), disabled: n === 0, ...extra });
  const clearItems = [
    line("selected", `the selected ${anchors.place === "point" ? anchors.point || "point" : anchors.place}`, picked ? 1 : 0),
    line("frame", "every mark on this frame", here("all")),
    "divider",
    line("hurtbox", "all hurtboxes", everywhere("hurtbox")),
    line("hitbox", "all hitboxes", everywhere("hitbox")),
    line("points", "all points", everywhere("points")),
    line("pivot", "all pivots", everywhere("pivot")),
    "divider",
    line("everything", "everything, every frame", everywhere("all"), { danger: true }),
  ];
  const clearPick = (id) => {
    if (id === "selected") act.deleteMark(false);
    else if (id === "frame") act.clearScope("all", true);
    else act.clearScope(id === "everything" ? "all" : id, false);
  };
  return html`<${Section} title="anchors" summary=${summary} open=${open} onToggle=${onToggle} className="anchors-section">
    ${MenuButton && marked(held) > 0 &&
    html`<div class="mark-head"><span class="row-label">marks</span>
      <${MenuButton} label="clear ▾" title="take marks off this frame or the whole set" items=${clearItems} onPick=${clearPick} />
    </div>`}
    <div class="mark-block">
      <div class="mark-head"><span class="row-label">pivot</span>
        ${entry.pivot
          ? html`<button type="button" class="btn text small" onClick=${() => act.clear("pivot")}>remove</button>`
          : html`<button type="button" class="btn tonal small" disabled=${!size} onClick=${() => act.add("pivot")}
                         title="on the character's feet">add</button>`}
      </div>
      ${entry.pivot
        ? html`<${MarkFields} fields=${["x", "y"]} value=${entry.pivot} onChange=${(v) => act.set("pivot", v)} />`
        : html`<p class="panel-hint">${anchors.follow ? "saved on the feet" : "none on this frame"}</p>`}
    </div>
    ${box("hurtbox", "hurtbox")}
    ${box("hitbox", "hitbox")}
    <div class="mark-block">
      <div class="mark-head"><span class="row-label">points</span>
        <button type="button" class="btn text small" disabled=${active < 1 || !marked(held)}
                title="copy the previous frame's marks onto this one (ctrl+d)" onClick=${act.copyPrevious}>copy previous</button>
      </div>
      ${names.map((name) => {
        const at = (entry.points || {})[name];
        return html`<div class="point-row" key=${name}>
          <button type="button" class=${"pill" + (anchors.point === name ? " on" : "")} aria-pressed=${anchors.point === name}
                  title="place this point with the tool" onClick=${() => act.pick(name)}>${name}</button>
          ${at
            ? html`<${MarkFields} fields=${["x", "y"]} value=${at} onChange=${(v) => act.set("point", v, name)} />
                   <button type="button" class="btn text small" onClick=${() => act.clear("point", name)}>clear</button>`
            : html`<span class="panel-hint grow">not on this frame</span>`}
          <button type="button" class="btn text small" title=${`drop ${name} from the set`}
                  onClick=${() => act.drop(name)}>✕</button>
        </div>`;
      })}
      <${PointAdder} taken=${names} onAdd=${act.addName} />
    </div>
  <//>`;
}

function PointAdder({ taken, onAdd }) {
  const [name, setName] = useState("");
  const clean = name.trim().toLowerCase();
  const ok = /^[a-z][a-z0-9_-]{0,23}$/.test(clean) && !taken.includes(clean);
  const add = () => { if (ok) { onAdd(clean); setName(""); } };
  return html`<div class="point-add" onKeyDown=${(e) => e.key === "Enter" && add()}>
    <${TextField} label="new point" placeholder="hand" value=${name} onInput=${(e) => setName(e.currentTarget.value)} />
    <button type="button" class="btn tonal small" disabled=${!ok} onClick=${add}>+ point</button>
  </div>`;
}

function FramesSection({ keyedCount, frameCount, batchCount, onSelectAll, onClear, open, onToggle }) {
  return html`<${Section} title="frames" summary=${`${keyedCount}/${frameCount} cleaned`} open=${open} onToggle=${onToggle}>
    <div class="pair">
      <button class="btn tonal small" onClick=${onSelectAll}>select all</button>
      <button class="btn tonal small" onClick=${onClear}>clear</button>
    </div>
    <p class="panel-hint">
      ${batchCount > 1
        ? `strokes and background removal apply to all ${batchCount} checked frames. Uncheck to edit one at a time.`
        : "check frames in the strip below to edit them together."}
    </p>
  <//>`;
}

// The ops of the active frame; the one at the cursor is lit, those past it
// are dimmed as undone. Clicking one jumps the frame there.
function HistorySection({ frame, onJump, open, onToggle }) {
  const steps = frame ? `${frame.cursor}/${frame.ops.length} steps` : "";
  return html`<${Section} title="history" summary=${steps} open=${open} onToggle=${onToggle}>
    <div class="history">
      ${frame
        ? frame.ops.map(
            (op, i) => html`<button
              key=${i}
              class=${"history-item" + (i === frame.cursor - 1 ? " on" : "") + (i >= frame.cursor ? " undone" : "")}
              onClick=${() => onJump(i + 1)}
            >
              <span class="dot"></span>${op.label}
            </button>`
          )
        : html`<p class="panel-hint">loading…</p>`}
    </div>
  <//>`;
}

export function EditPanel({
  frame,
  bg,
  setBg,
  busy,
  target,
  previewMask,
  onTogglePreview,
  comparing,
  onToggleCompare,
  onRemoveBackground,
  keyedCount,
  frameCount,
  batchCount,
  onSelectAll,
  onClearChecked,
  onJump,
  canReset,
  onReset,
  saved,
  onSaveAndContinue,
  resize,
  setResize,
  resizeInfo,
  derives,
  resizeReady,
  onResize,
  section,
  onSection,
  moreKnobs,
  onToggleMore,
  survey,
  standing,
  character,
  setCharacter,
  active,
  onPickFrame,
  canNormalise,
  onNormalise,
  onReport,
  held,
  anchors,
  setAnchors,
  anchorActs,
  size,
  MenuButton = null,
}) {
  // A click on the open section's head folds it, leaving every section a line.
  const fold = (name) => ({ open: section === name, onToggle: () => onSection(section === name ? "" : name) });
  return html`<div class="edit-panel">
    <${BackgroundSection}
      ...${fold("background")}
      bg=${bg}
      setBg=${setBg}
      busy=${busy}
      hasFrame=${!!frame}
      target=${target}
      previewMask=${previewMask}
      onTogglePreview=${onTogglePreview}
      comparing=${comparing}
      onToggleCompare=${onToggleCompare}
      onRemove=${onRemoveBackground}
      more=${moreKnobs}
      onToggleMore=${onToggleMore}
      derives=${derives}
    />
    <${SizeSection} ...${fold("size")} resize=${resize} setResize=${setResize} info=${resizeInfo} frameCount=${frameCount}
      derives=${derives} ready=${resizeReady} busy=${busy} onResize=${onResize} />
    <${CharacterSection} ...${fold("character")} survey=${survey} character=${character} setCharacter=${setCharacter}
      active=${active} onPickFrame=${onPickFrame} derives=${derives} canNormalise=${canNormalise} busy=${busy} standing=${standing}
      onNormalise=${onNormalise} onReport=${onReport} />
    <${AnchorsSection} ...${fold("anchors")} held=${held} active=${active} size=${size} anchors=${anchors}
      setAnchors=${setAnchors} act=${anchorActs} frameCount=${frameCount} MenuButton=${MenuButton} />
    <${FramesSection}
      ...${fold("frames")}
      keyedCount=${keyedCount}
      frameCount=${frameCount}
      batchCount=${batchCount}
      onSelectAll=${onSelectAll}
      onClear=${onClearChecked}
    />
    <${HistorySection} ...${fold("history")} frame=${frame} onJump=${onJump} />
    <span class="grow"></span>
    <div class="panel-foot">
      <button class="btn tonal small" disabled=${!canReset} onClick=${onReset}>
        reset frame
      </button>
      <button class="btn filled" disabled=${busy} onClick=${onSaveAndContinue}>
        ${saved ? "continue to pack →" : "save & continue to pack →"}
      </button>
    </div>
  </div>`;
}
