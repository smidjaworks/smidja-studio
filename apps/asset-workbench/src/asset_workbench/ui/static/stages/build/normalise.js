"use strict";

// "normalise…" on edit's size strip, and "character size…" in the set bar: the open set's frames brought to one
// character height, as a new set made from it (the same road as resize and remove background).
// The dialog asks for the height and the line the frames stand on, shows every frame before and
// after with the feet aligned, and lists each frame's scale with a tick to force it either way:
// a crouch stays short by being unticked. The measuring and the maths are the server's
// (sprite_workbench.size); the pictures here are the frames themselves, moved with CSS by the
// scale and offset the server answered.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useBanner } from "../../ui/banner.js";
import { Check, NumberField, Segmented, Select } from "../../ui/components.js";
import * as api from "../../lib/api.js";
import { pad, plural } from "../../lib/format.js";

const CELL = 96; // px: the height one frame is drawn at in the strips

const ANCHORS = [["feet", "feet"], ["centre", "centre"], ["top", "top"]];
const RESAMPLES = [
  { value: "nearest", label: "nearest (pixel art)" },
  { value: "smooth", label: "smooth (Lanczos)" },
];

// A drift as a signed whole percent: "−31%".
function percent(drift) {
  const n = Math.round(drift * 100);
  return (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n) + "%";
}

// Where the box's anchor line is in a frame, for the anchor in force.
function anchorY(frame, anchor) {
  const bottom = frame.top + frame.height;
  return anchor === "feet" ? bottom : anchor === "centre" ? frame.top + frame.height / 2 : frame.top;
}

// One frame drawn at the strip's scale; an `after` frame is scaled about its anchor and moved
// onto the shared line, as the server places it.
function Figure({ index, frame, survey, revision, after, bare = false }) {
  const k = CELL / survey.cell[1];
  const scale = after ? survey.scales[index] : null;
  const ay = anchorY(frame, survey.anchor);
  const cx = frame.left + frame.width / 2;
  const move = scale
    ? `transform-origin:${cx * k}px ${ay * k}px;transform:translateY(${(survey.line - ay) * k}px) scale(${scale});`
    : "";
  const src = `/build/edit/source/${index}?w=${Math.min(640, survey.cell[0])}&v=${revision}`;
  const img = html`<img src=${src} alt=${`frame ${index + 1}, ${frame.height} px`} draggable="false"
    style=${`width:${survey.cell[0] * k}px;height:${CELL}px;${move}`} />`;
  return bare
    ? img
    : html`<div class="norm-fig" style=${`width:${survey.cell[0] * k}px;height:${CELL}px`}>${img}</div>`;
}

function Strip({ label, survey, revision, after, onion }) {
  const width = survey.cell[0] * (CELL / survey.cell[1]);
  return html`<div class="norm-row">
    <span class="norm-label">${label}</span>
    <div class=${"norm-strip" + (onion ? " onion" : "")} aria-label=${`${label}, feet aligned`}>
      ${onion
        ? html`<div class="norm-fig" style=${`width:${width}px;height:${CELL}px`}>
            ${survey.frames.map((frame, i) => html`<${Figure} key=${i} index=${i} frame=${frame}
              survey=${survey} revision=${revision} after=${after} bare />`)}
          </div>`
        : survey.frames.map((frame, i) => html`<${Figure} key=${i} index=${i} frame=${frame}
            survey=${survey} revision=${revision} after=${after} />`)}
      <span class="norm-line" style=${`top:${survey.line * (CELL / survey.cell[1])}px`}></span>
    </div>
  </div>`;
}

// `character` is edit's saved character knobs, the starting point; `hands()` the page's hand work;
// `onNormalise(knobs)` makes the set (and closes the dialog when it is made).
export function NormaliseDialog({ character, standing, frames, revision, hands, busy, onClose, onNormalise, onKnobs }) {
  const showBanner = useBanner();
  const [knobs, setKnobs] = useState(() => ({
    which: character.target === "standing" && !standing ? "median" : character.target,
    height: character.height,
    anchor: character.anchor,
    flag: character.flag,
    resample: character.resample,
    grow: !!character.grow,
  }));
  const [forced, setForced] = useState(() => new Set());
  const [kept, setKept] = useState(() => new Set());
  const [view, setView] = useState("side");
  const [survey, setSurvey] = useState(null);
  const set = (patch) => setKnobs((now) => ({ ...now, ...patch }));

  const target = knobs.which === "custom" && Number(knobs.height) >= 1
    ? Number(knobs.height)
    : knobs.which === "standing" && standing
    ? standing.height
    : null;
  const sent = {
    target,
    anchor: knobs.anchor,
    flag: Number(knobs.flag) || 10,
    resample: knobs.resample,
    grow: knobs.grow,
    force: [...forced],
    keep: [...kept],
  };
  const sentKey = JSON.stringify(sent);

  // The target, anchor and band also drive the strip behind the dialog, so they go back to edit.
  useEffect(() => {
    if (onKnobs) onKnobs({ target: knobs.which, height: knobs.height, anchor: knobs.anchor, flag: knobs.flag, resample: knobs.resample, grow: knobs.grow });
  }, [knobs]);

  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      api.build
        .editSize({ frames: hands(), normalise: sent, revision })
        .then((answer) => current && setSurvey(answer))
        .catch((error) => current && showBanner(error, true));
    }, 200);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [sentKey]);

  // A tick says "this frame is rescaled": ticking one the band keeps forces it, unticking one
  // the band flags keeps it as it is.
  // What a row shows at once, before the server has answered the tick: the tick itself wins.
  const applied = (i) =>
    survey.frames[i].height > 0 && (forced.has(i) || (!kept.has(i) && survey.scales[i] != null));
  const toggle = (i) => {
    const on = applied(i);
    const flip = (was, add) => {
      const next = new Set(was);
      add ? next.add(i) : next.delete(i);
      return next;
    };
    if (on) {
      setForced((was) => flip(was, false));
      setKept((was) => flip(was, true));
    } else {
      setKept((was) => flip(was, false));
      setForced((was) => flip(was, true));
    }
  };

  const changing = survey ? survey.frames.filter((_, i) => applied(i)).length : 0;
  const goal = survey ? survey.median : "?";
  const hasCell = survey && survey.cell;

  return html`<${Dialog} label="normalise character size" wide locked=${busy} onClose=${onClose} className="norm-dialog">
    <${DialogHeader} onClose=${onClose} disabled=${busy}
      title=${html`normalise character size <span class="hint norm-sub">${frames.length} frames · opens from the size strip and from this set ▾</span>`} />
    <div class="dialog-body norm-body">
      <div class="norm-side">
        <div class="cap">target</div>
        <${Segmented} label="target" wide value=${knobs.which}
          options=${[
            ["median", "set median"],
            ...(standing ? [["standing", `${standing.name} ${standing.height}`]] : []),
            ["custom", "custom"],
          ]}
          onChange=${(v) => set({ which: v })} />
        ${knobs.which === "custom"
          ? html`<${NumberField} label="height" unit="px" min="1" max="4096" value=${knobs.height}
              onInput=${(e) => set({ height: e.currentTarget.value })} />`
          : knobs.which === "standing"
          ? html`<p class="hint">${standing.name}'s standing height from the catalog. Every set of that character lands on the same number.</p>`
          : html`<p class="hint">the median of the frames that have a character in them: ${goal} px</p>`}
        <div class="cap">place</div>
        <${Segmented} label="anchor" wide value=${knobs.anchor} options=${ANCHORS} onChange=${(anchor) => set({ anchor })} />
        <${NumberField} label="flag past" unit="%" min="1" max="100" value=${knobs.flag}
          title="a frame this far from the target is rescaled"
          onInput=${(e) => set({ flag: e.currentTarget.value })} />
        <${Select} label="resample" value=${knobs.resample} options=${RESAMPLES}
          onChange=${(e) => set({ resample: e.currentTarget.value })} />
        <${Check} label=${hasCell ? `grow the cell to fit the largest (now ${survey.cell[0]}×${survey.cell[1]})` : "grow the cell to fit the largest"}
          checked=${knobs.grow} onChange=${(e) => set({ grow: e.currentTarget.checked })} />
        <p class="hint">Frames inside the band keep their pixels. Ticking a row forces it either way, which is how a crouch stays short.</p>
      </div>

      <div class="norm-main">
        <div class="norm-bar">
          <span class="cap">before and after, feet aligned</span>
          <${Segmented} label="view" value=${view} options=${[["side", "side by side"], ["onion", "onion skin"]]} onChange=${setView} />
        </div>
        ${hasCell
          ? html`<div class="norm-strips">
              <${Strip} label="before" survey=${survey} revision=${revision} after=${false} onion=${view === "onion"} />
              <${Strip} label="after" survey=${survey} revision=${revision} after=${true} onion=${view === "onion"} />
            </div>`
          : html`<p class="hint">measuring the frames…</p>`}
        ${survey &&
        html`<table class="norm-table" aria-label="frames">
          <thead><tr><th>frame</th><th>height</th><th>vs ${goal} px</th><th>scale</th><th class="norm-apply">apply</th></tr></thead>
          <tbody>
            ${survey.frames.map((f, i) => html`<tr key=${i}>
              <td class="mono">${pad(i + 1, 3)}</td>
              <td class="mono">${f.height} px</td>
              <td><span class=${"badge" + (f.off ? " warn" : "")}>${percent((f.height - goal) / goal)}</span></td>
              <td class="mono muted">${survey.scales[i] != null ? "×" + survey.scales[i].toFixed(2) : applied(i) ? "…" : "kept"}</td>
              <td class="norm-apply"><${Check} ariaLabel=${`rescale frame ${i + 1}`}
                checked=${applied(i)} onChange=${() => toggle(i)} /></td>
            </tr>`)}
          </tbody>
        </table>`}
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint norm-foot">makes a new linked frame set at ${goal} px; the original stays, as with resize and remove background.</span>
      <button type="button" class="btn tonal" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${busy || !survey || !changing}
        onClick=${() => onNormalise(sent).catch(() => {})}>${busy ? "normalising…" : `normalise ${plural(changing, "frame")} · new set`}</button>
    </div>
  <//>`;
}
