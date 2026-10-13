"use strict";

// The properties panel at the right of the edit workspace: background
// removal as an explicit action with its knobs, the batch of checked
// frames, the active frame's history, and the reset / save foot. Props
// only; the arithmetic behind every button lives in index.js and store.js.

import { html } from "../../html.js";
import { Check } from "../../components.js";

function BackgroundSection({ bg, setBg, busy, hasFrame, target, previewMask, onTogglePreview, onRemove }) {
  return html`<section class="panel-section">
    <div class="panel-head"><span>background removal</span></div>
    <div class="panel-body">
      <div class="field">
        <span class="field-label">mode</span>
        <div class="pills">
          <button class=${"pill" + (bg.mode === "auto" ? " on" : "")}
                  onClick=${() => setBg({ mode: "auto" })}>auto</button>
          <button class=${"pill" + (bg.mode === "colour" ? " on" : "")}
                  onClick=${() => setBg({ mode: "colour" })}>colour key</button>
        </div>
      </div>
      ${bg.mode === "colour"
        ? html`<div class="field row">
            <span class="field-label">colour</span>
            <input type="color" class="swatch" value=${bg.colour}
                   onInput=${(e) => setBg({ colour: e.currentTarget.value })} />
          </div>`
        : html`<div class="field">
            <span class="field-label">sample depth <b>${bg.border}px</b></span>
            <input type="range" min="1" max="8" value=${bg.border}
                   onInput=${(e) => setBg({ border: Number(e.currentTarget.value) })} />
          </div>`}
      <div class="field">
        <span class="field-label">tolerance <b>${bg.tolerance}</b></span>
        <input type="range" min="0" max="128" value=${bg.tolerance}
               onInput=${(e) => setBg({ tolerance: Number(e.currentTarget.value) })} />
      </div>
      <div class="field">
        <span class="field-label">edge feather <b>${bg.soft}px</b></span>
        <input type="range" min="0" max="64" value=${bg.soft}
               onInput=${(e) => setBg({ soft: Number(e.currentTarget.value) })} />
      </div>
      <div class="field" title="clears the pale rim of background colour left on kept edge pixels">
        <span class="field-label">defringe <b>${bg.defringe}px</b></span>
        <input type="range" min="0" max="8" value=${bg.defringe}
               onInput=${(e) => setBg({ defringe: Number(e.currentTarget.value) })} />
      </div>
      <${Check} label="despill faded edges" checked=${bg.despill}
        onChange=${(e) => setBg({ despill: e.currentTarget.checked })} />
      <${Check} label="everywhere, not just from the edge" checked=${bg.everywhere}
        onChange=${(e) => setBg({ everywhere: e.currentTarget.checked })} />
      <button class="btn filled stacked" disabled=${busy || !hasFrame} onClick=${onRemove}>
        <span>remove background</span>
        <small>applies to ${target}</small>
      </button>
      <button class=${"btn tonal small" + (previewMask ? " on" : "")} onClick=${onTogglePreview}>
        ${previewMask ? "show frame" : "preview mask"}
      </button>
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
      onRemove=${onRemoveBackground}
    />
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
