"use strict";

// The properties panel at the right of the edit workspace: background
// removal as an explicit action with its knobs, the size the whole set is
// saved at (with what the server's preview says it will do), the batch of checked
// frames, the active frame's history, and the reset / save foot. Props
// only; the arithmetic behind every button lives in index.js and store.js.

import { html } from "../../html.js";
import { Check, NumberField, Select } from "../../components.js";

// background-remover's methods, and what each is for, in one line.
const METHODS = {
  smooth: "anti-aliased art and video frames: fades and defringes the edge",
  pixel: "pixel art: the same key with hard edges, nothing faded",
  checker: "a painted transparency checkerboard: both squares go",
  outline: "a sprite with a closed dark outline, on any background",
  halo: "pixel art with a pale rim: hard key, rim repainted in sprite colours",
};

// One labelled slider; every knob below is one.
function Range({ label, unit = "", title, min, max, value, onInput }) {
  return html`<div class="field" title=${title}>
    <span class="field-label">${label} <b>${value}${unit}</b></span>
    <input type="range" min=${min} max=${max} value=${value}
           onInput=${(e) => onInput(Number(e.currentTarget.value))} />
  </div>`;
}

function Pills({ label, value, options, onPick, rows = false }) {
  return html`<div class="field">
    ${label && html`<span class="field-label">${label}</span>`}
    <div class=${"pills" + (rows ? " rows" : "")}>
      ${options.map(
        ([key, text]) => html`<button key=${key} class=${"pill" + (value === key ? " on" : "")}
                                      onClick=${() => onPick(key)}>${text}</button>`
      )}
    </div>
  </div>`;
}

function BackgroundSection({
  bg, setBg, busy, hasFrame, target, previewMask, onTogglePreview, comparing, onToggleCompare, onRemove,
}) {
  const method = bg.method;
  const smooth = method === "smooth";
  // checker samples its two colours and outline keys none, so neither has a colour to pick.
  const keyed = method !== "checker" && method !== "outline";
  return html`<section class="panel-section">
    <div class="panel-head"><span>background removal</span></div>
    <div class="panel-body">
      <${Select} label="method" title=${METHODS[method]} value=${method}
        options=${Object.keys(METHODS)}
        onChange=${(e) => setBg({ method: e.currentTarget.value })} />
      <p class="panel-hint">${METHODS[method]}</p>
      ${keyed && html`<${Pills} label="mode" value=${bg.mode}
          options=${[["auto", "auto"], ["colour", "colour key"]]}
          onPick=${(mode) => setBg({ mode })} />`}
      ${keyed && bg.mode === "colour"
        ? html`<div class="field row">
            <span class="field-label">colour</span>
            <input type="color" class="swatch" value=${bg.colour}
                   onInput=${(e) => setBg({ colour: e.currentTarget.value })} />
          </div>`
        : method !== "outline" &&
          html`<${Range} label="sample depth" unit="px" min="1" max="8" value=${bg.border}
                 onInput=${(border) => setBg({ border })} />`}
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
            onInput=${(defringe) => setBg({ defringe })} />
          <${Check} label="despill faded edges" checked=${bg.despill}
            onChange=${(e) => setBg({ despill: e.currentTarget.checked })} />`}
      ${method !== "outline" &&
        html`<${Check} label="everywhere, not just from the edge" checked=${bg.everywhere}
          onChange=${(e) => setBg({ everywhere: e.currentTarget.checked })} />`}
      <button class="btn filled stacked" disabled=${busy || !hasFrame} onClick=${onRemove}>
        <span>remove background</span>
        <small>applies to ${target}</small>
      </button>
      <div class="pair">
        <button class=${"btn tonal small" + (previewMask ? " on" : "")} disabled=${comparing} onClick=${onTogglePreview}>
          ${previewMask ? "show frame" : "preview mask"}
        </button>
        <button class=${"btn tonal small" + (comparing ? " on" : "")} disabled=${!hasFrame}
                title="the frame keyed every way, side by side" onClick=${onToggleCompare}>
          ${comparing ? "close compare" : "compare methods"}
        </button>
      </div>
    </div>
  </section>`;
}

// The sizes a game asks for most, then the art's own size and a typed one.
const SIZE_PRESETS = [
  ["source", "source"], ["art", "art"], ["256", "256"], ["128", "128"], ["64", "64"],
  ["48", "48"], ["32", "32"], ["24", "24"], ["16", "16"], ["custom", "custom"],
];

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

function SizeSection({ resize, setResize, info, frameCount }) {
  const art = resize.preset === "art";
  const resizing = resize.preset !== "source";
  return html`<section class="panel-section size-section">
    <div class="panel-head">
      <span>size</span>
      <span class="panel-meta">every frame${frameCount ? ` · ${frameCount}` : ""}</span>
    </div>
    <div class="panel-body">
      <${Pills} value=${resize.preset} options=${SIZE_PRESETS} rows
        onPick=${(preset) => setResize({ preset })} />
      ${resize.preset === "custom" &&
        html`<div class="pair">
          <${NumberField} label="width" min="1" max="4096" value=${resize.width}
            onInput=${(e) => setResize({ width: e.currentTarget.value })} />
          <${NumberField} label="height" min="1" max="4096" value=${resize.height}
            onInput=${(e) => setResize({ height: e.currentTarget.value })} />
        </div>`}
      ${resizing && !art &&
        html`<${Pills} label="fit" value=${resize.fit}
          options=${[["pad", "fit · pad"], ["crop", "fill · crop"], ["stretch", "stretch"]]}
          onPick=${(fit) => setResize({ fit })} />`}
      ${resizing && !art && resize.fit !== "stretch" &&
        html`<${Pills} label="anchor" value=${resize.anchor}
          options=${[["centre", "centre"], ["feet", "feet"]]}
          onPick=${(anchor) => setResize({ anchor })} />`}
      ${resizing &&
        html`<${Check} label="trim to the sprite first" checked=${resize.trim}
          onChange=${(e) => setResize({ trim: e.currentTarget.checked })} />`}
      ${resizing && !art &&
        html`<${Select} label="resample" title=${RESAMPLES[resize.resample]} value=${resize.resample}
          options=${Object.keys(RESAMPLES)}
          onChange=${(e) => setResize({ resample: e.currentTarget.value })} />
        <p class="panel-hint">${RESAMPLES[resize.resample]}</p>`}
      ${art && html`<p class="panel-hint">one pixel per painted block, nothing scaled</p>`}
      ${resizing && info && html`<p class="panel-hint size-readout">${readout(info)}</p>`}
      ${resizing && info && info.note && html`<p class="panel-hint size-note">${info.note}</p>`}
      ${!resizing && html`<p class="panel-hint">frames are saved at their own size.</p>`}
    </div>
  </section>`;
}

function FramesSection({ keyedCount, frameCount, batchCount, onSelectAll, onClear }) {
  return html`<section class="panel-section">
    <div class="panel-head">
      <span>frames</span>
      <span class="panel-meta">${keyedCount}/${frameCount} cleaned</span>
    </div>
    <div class="panel-body">
      <div class="pair">
        <button class="btn tonal small" onClick=${onSelectAll}>select all</button>
        <button class="btn tonal small" onClick=${onClear}>clear</button>
      </div>
      <p class="panel-hint">
        ${batchCount > 1
          ? `strokes and background removal apply to all ${batchCount} checked frames. Uncheck to edit one at a time.`
          : "check frames in the strip below to edit them together."}
      </p>
    </div>
  </section>`;
}

// The ops of the active frame; the one at the cursor is lit, those past it
// are dimmed as undone. Clicking one jumps the frame there.
function HistorySection({ frame, onJump }) {
  return html`<section class="panel-section">
    <div class="panel-head"><span>history</span></div>
    <div class="panel-body history">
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
  </section>`;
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
}) {
  return html`<div class="edit-panel">
    <${BackgroundSection}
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
    />
    <${SizeSection} resize=${resize} setResize=${setResize} info=${resizeInfo} frameCount=${frameCount} />
    <${FramesSection}
      keyedCount=${keyedCount}
      frameCount=${frameCount}
      batchCount=${batchCount}
      onSelectAll=${onSelectAll}
      onClear=${onClearChecked}
    />
    <${HistorySection} frame=${frame} onJump=${onJump} />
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
