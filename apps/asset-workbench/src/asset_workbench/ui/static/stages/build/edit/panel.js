"use strict";

// The properties panel at the right of the edit workspace: background
// removal as an explicit action with its knobs, the size the whole set is
// resized to, or saved at when the host keeps no sets (with what the server's
// preview says it will do), the batch of checked
// frames, the active frame's history, and the reset / save foot. Each section
// folds to a line that says what it is set to, and one is open at a time, so
// the panel fits without scrolling. Props only; the arithmetic behind every
// button lives in index.js and store.js.

import { useState } from "../../../vendor/hooks.module.js";
import { html } from "../../../lib/html.js";
import { Check, ColorBox, NumberField, Segmented, Select, Slider, TextField } from "../components.js";
import { IconAnchor, IconChevronDown, IconChevronRight, IconContrast, IconCrosshair, IconDiamond, IconGrid, IconRect, IconRectDashed, IconX } from "../../../ui/icons.js";
import { EmptyState, Loading } from "../../../ui/empty.js";
import { Pills } from "./pills.js";
import { MODES } from "./select.js";
import { SHAPES, boundsOf, countOf, entryOf, isConvex, marked, shapeOf, summary as markSummary, withShape } from "./anchors.js";
import { plural } from "../../../lib/format.js";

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
      <span class="fold-chev" aria-hidden="true"><${IconChevronRight} size="xs" /></span>
      <span class="fold-title">${title}</span>
      <span class="panel-meta fold-sum" title=${summary}>${summary}</span>
    </button>
    ${open && html`<div class="panel-body">${children}</div>`}
  </section>`;
}

// One labelled slider on one row: the label, the track, the value; `onInput` gets the number.
const Range = ({ onInput, ...rest }) =>
  html`<${Slider} layout="row" ...${rest} onInput=${(e) => onInput(Number(e.currentTarget.value))} />`;

// What the background knobs are set to, in the few words the folded head has room for.
function bgSummary(bg) {
  const keyed = bg.method !== "checker" && bg.method !== "outline";
  const grid = bg.method !== "smooth" && bg.grid !== "off" ? `grid ${bg.grid === "size" ? bg.cell + "px" : "auto"}` : "";
  const mode = keyed ? (bg.mode === "colour" ? "colour key" : "auto") : "";
  return [bg.method, mode, grid].filter(Boolean).join(" · ");
}

function BackgroundSection({
  bg, setBg, busy, hasFrame, target, previewMask, onTogglePreview, comparing, onToggleCompare, onRemove,
  open, onToggle, more, onToggleMore, derives, palette, sample,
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
      html`<div class="knob-row">
        <span class="row-label">colour</span>
        <${ColorBox} label="key colour" value=${bg.colour} palette=${palette} onSample=${sample}
          onInput=${(e) => setBg({ colour: e.currentTarget.value })} />
      </div>`}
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
        <span class="fold-chev" aria-hidden="true"><${IconChevronRight} size="xs" /></span>${more ? "less" : `more · ${extra.join(", ")}`}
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
              title=${previewMask ? "show the frame" : "preview the mask"} aria-label="preview the mask"
              aria-pressed=${previewMask} onClick=${onTogglePreview}>
        <${IconContrast} size="md" />
      </button>
      <button type="button" class=${"btn tonal square" + (comparing ? " on" : "")} disabled=${!hasFrame}
              title=${comparing ? "close compare" : "compare methods: the frame keyed every way, side by side"}
              aria-pressed=${comparing} onClick=${onToggleCompare}>
        <${IconGrid} size="md" />
      </button>
    </div>
  <//>`;
}

// The selection: a rule picks pixels on this frame or the checked ones (shift on select adds, alt takes
// away), then one action works on them all; the tools paint inside them while they are held.
// Folded it says how many pixels are held.
// What each rule takes is its pill's title (select.js has the arithmetic).
function SelectionSection({
  select, setSelect, count, outline, target, hasFrame, colour, setColour, palette, sample, onSelect, onInvert, onNone, onAct,
  open, onToggle,
}) {
  const [more, setMore] = useState(false);
  const mismatch = select.mode === "mismatch";
  const summary = count ? `${count} px · ${select.mode}` : `none · ${select.mode} ${select.width}px`;
  const none = !count;
  const act = (kind, label, title) =>
    html`<button type="button" class="btn tonal small" disabled=${none} title=${title} onClick=${() => onAct(kind)}>${label}</button>`;
  return html`<${Section} title="selection" summary=${summary} open=${open} onToggle=${onToggle} className="selection-section">
    <${Segmented} className="pills" label="select" value=${select.mode} options=${MODES} onChange=${(mode) => setSelect({ mode })} />
    <${Range} label="width" unit="px" min="1" max="8" value=${select.width} onInput=${(width) => setSelect({ width })} />
    ${mismatch &&
      html`<${Range} label="tolerance" title="how unlike the pixel further in an edge pixel must be (a Lab distance)"
        min="1" max="100" value=${select.tolerance} onInput=${(tolerance) => setSelect({ tolerance })} />
      <div class="selection-keep">
        <${Check} label="keep outline colour" checked=${select.keepOutline}
          title="never take the edge's commonest colour: a drawn outline is always unlike the fill"
          onChange=${(e) => setSelect({ keepOutline: e.currentTarget.checked })} />
        ${select.keepOutline && outline &&
          html`<span class="panel-meta" title="the colour kept out"><i class="selection-swatch" style=${`background:${outline}`}></i>${outline}</span>`}
      </div>`}
    <div class="action-row">
      <button class="btn filled small grow" disabled=${!hasFrame} title="shift adds to the selection, alt takes from it"
              onClick=${onSelect}>select on ${target}</button>
      <button type="button" class="btn tonal small" disabled=${!hasFrame} title="select what is not selected (ctrl+shift+i)" onClick=${onInvert}>invert</button>
      <button type="button" class="btn tonal small" disabled=${none} title="drop the selection (ctrl+d, esc)" onClick=${onNone}>none</button>
    </div>
    <div class="selection-acts" role="group" aria-label="on the selection">
      ${act("erase", "erase", "clear the selected pixels (Del)")}
      ${act("fill", "fill", "paint the selected pixels the colour, whole")}
      ${act("recolour", "recolour", "the colour's hue on the selected pixels, their lightness kept")}
      ${act("darker", "darker", `${select.shade}% of the way to black`)}
      ${act("lighter", "lighter", `${select.shade}% of the way to white`)}
      <${ColorBox} label="fill and recolour colour" value=${colour} palette=${palette} onSample=${sample} onInput=${(e) => setColour(e.currentTarget.value)} />
    </div>
    <div class="selection-keep">
      <span class="panel-hint">tools paint inside it · shift adds · alt takes away</span>
      <button type="button" class="fold-more" aria-expanded=${more} title="how far darker and lighter go" onClick=${() => setMore(!more)}>
        <span class="fold-chev" aria-hidden="true"><${IconChevronRight} size="xs" /></span>${more ? "less" : `step ${select.shade}%`}
      </button>
    </div>
    ${more &&
      html`<${Range} label="step" unit="%" title="how far darker and lighter go toward black or white" min="5" max="60"
        value=${select.shade} onInput=${(shade) => setSelect({ shade })} />`}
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

// A glyph and a name for each kind of mark, in the list.
// What each kind of mark is drawn as in its row, the shape it has on the canvas.
const GLYPH = {
  pivot: html`<${IconCrosshair} size="md" />`,
  hurtbox: html`<${IconRect} size="md" />`,
  hitbox: html`<${IconRectDashed} size="md" />`,
  point: html`<${IconDiamond} size="sm" filled=${true} />`,
};
const BOX_SHAPES = SHAPES.filter(([key]) => key === "rect" || key === "ellipse" || key === "capsule");

// The marks of the active frame (anchors.js) as a list: one row each, the selected one drawn lit and
// the same as on the canvas. Under it, the fields of that mark only. Folded it says what the frame
// carries and how many frames carry anything.
function AnchorsSection({ held, active, size, anchors, setAnchors, act, frameCount, open, onToggle, MenuButton = null }) {
  const [naming, setNaming] = useState(false);
  const entry = entryOf(held, active);
  const names = held.points;
  const summary = marked(held) ? `${markSummary(held, active) || "none here"} · ${marked(held)}/${frameCount}` : "none yet";
  const selected = anchors.place === "point" ? "point:" + anchors.point : anchors.place;
  const select = (key) => (key.startsWith("point:") ? act.pick(key.slice(6)) : setAnchors({ place: key }));
  const placed = (entry.points && Object.keys(entry.points).length) || 0;
  const count = (entry.pivot ? 1 : 0) + (entry.hurtbox ? 1 : 0) + (entry.hitbox ? 1 : 0) + placed;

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
  // What the frame lacks: a pivot or box once placed is greyed; a point is named first.
  const addItems = [
    { id: "pivot", label: "pivot", desc: "on the feet", disabled: !!entry.pivot || !size },
    { id: "hurtbox", label: "hurtbox", desc: "where it can be hit", disabled: !!entry.hurtbox || !size },
    { id: "hitbox", label: "hitbox", desc: "where it hits", disabled: !!entry.hitbox || !size },
    "divider",
    { id: "point", label: "point…", desc: "name it, then click the canvas" },
  ];
  const addPick = (id) => {
    if (id === "point") {
      setNaming(true);
      return;
    }
    act.add(id);
    setAnchors({ place: id });
  };

  const row = (key, kind, name, chip, remove) => html`<div class=${"mark-row" + (selected === key ? " on" : "")} key=${key}>
    <button type="button" class="mark-pick" aria-pressed=${selected === key} title=${`select ${name}`} onClick=${() => select(key)}>
      <span class="mark-glyph" aria-hidden="true">${GLYPH[kind]}</span>
      <span class="mark-name">${name}</span>
      ${chip && html`<span class="size-chip">${chip}</span>`}
    </button>
    ${remove}
  </div>`;
  const x = (title, onClick) => html`<button type="button" class="mark-x" title=${title} aria-label=${title} onClick=${onClick}><${IconX} size="sm" /></button>`;
  const boxChip = (value) => {
    const b = boundsOf(value);
    return shapeOf(value) === "polygon" ? `outline · ${value.points.length} pts` : `${shapeOf(value)} ${b[2]}×${b[3]}`;
  };

  // The fields of the selected mark.
  const inspector = () => {
    const kind = anchors.place;
    if (kind === "point") {
      const at = (entry.points || {})[anchors.point];
      return at
        ? html`<div class="mark-block"><div class="cap">point · ${anchors.point}</div>
            <${MarkFields} fields=${["x", "y"]} value=${at} onChange=${(v) => act.set("point", v, anchors.point)} /></div>`
        : html`<p class="panel-hint">${anchors.point ? `${anchors.point} is not on this frame: click the canvas to place it` : "name a point above, then click the canvas"}</p>`;
    }
    const value = entry[kind];
    if (!value) {
      return html`<p class="panel-hint">${kind === "pivot" && anchors.follow ? "no pivot here; one is saved on the feet" : `no ${kind} on this frame: click or drag on the canvas`}</p>`;
    }
    if (kind === "pivot") {
      return html`<div class="mark-block"><div class="cap">pivot</div>
        <${MarkFields} fields=${["x", "y"]} value=${value} onChange=${(v) => act.set("pivot", v)} /></div>`;
    }
    const shape = shapeOf(value);
    if (shape === "polygon") {
      const b = boundsOf(value);
      return html`<div class="mark-block"><div class="cap">${kind} · outline</div>
        <p class="panel-hint">${value.points.length} corners inside ${b[2]}×${b[3]} at ${b[0]}, ${b[1]}. Drag a corner on the canvas.</p>
        <div class="mark-head">
          <button type="button" class="btn tonal small" disabled=${isConvex(value.points)}
                  title="replace the outline by its convex hull, for an engine or a physics body that wants one"
                  onClick=${() => act.makeConvex(kind)}>make convex</button>
        </div></div>`;
    }
    return html`<div class="mark-block"><div class="cap">${kind}</div>
      <${MarkFields} fields=${["x", "y", "w", "h"]} value=${b4(value)} onChange=${(v) => act.set(kind, withShape(shape, v))} />
      <${Pills} label="shape" value=${shape} options=${BOX_SHAPES}
        onPick=${(next) => act.set(kind, withShape(next, b4(value)))} /></div>`;
  };
  const b4 = (value) => boundsOf(value);

  return html`<${Section} title="anchors" summary=${summary} open=${open} onToggle=${onToggle} className="anchors-section">
    <div class="mark-head">
      <span class="cap">this frame · ${plural(count, "mark")}</span>
      <span class="mark-tools">
        ${MenuButton && html`<${MenuButton} label="+ add" caret title="place a pivot, a box or a named point" items=${addItems} onPick=${addPick} />`}
        ${MenuButton && marked(held) > 0 &&
        html`<${MenuButton} label="clear" caret title="take marks off this frame or the whole set" items=${clearItems} onPick=${clearPick} />`}
      </span>
    </div>
    <div class="mark-list" role="group" aria-label="marks on this frame">
      ${entry.pivot && row("pivot", "pivot", "pivot", `${entry.pivot[0]}, ${entry.pivot[1]}`, x("remove the pivot", () => act.clear("pivot")))}
      ${entry.hurtbox && row("hurtbox", "hurtbox", "hurtbox", boxChip(entry.hurtbox), x("remove the hurtbox", () => act.clear("hurtbox")))}
      ${entry.hitbox && row("hitbox", "hitbox", "hitbox", boxChip(entry.hitbox), x("remove the hitbox", () => act.clear("hitbox")))}
      ${names.map((name) => {
        const at = (entry.points || {})[name];
        return at
          ? row("point:" + name, "point", name, `${at[0]}, ${at[1]}`, x(`clear ${name} from this frame`, () => act.clear("point", name)))
          : html`<div class=${"mark-row ghost" + (selected === "point:" + name ? " on" : "")} key=${"point:" + name}>
              <button type="button" class="mark-pick" aria-pressed=${selected === "point:" + name} title=${`select ${name}, then click the canvas`} onClick=${() => select("point:" + name)}>
                <span class="mark-glyph" aria-hidden="true">${GLYPH.point}</span><span class="mark-name">${name}</span>
                <span class="panel-hint">not on this frame</span>
              </button>
              ${x(`remove ${name} from the set`, () => act.drop(name))}
            </div>`;
      })}
      ${count === 0 && names.length === 0 && html`<${EmptyState} inline icon=${IconAnchor} title="no marks on this frame">Click the
        canvas with a place chosen, or use + add.<//>`}
    </div>
    ${naming && html`<${PointAdder} taken=${names} onAdd=${(name) => { act.addName(name); setNaming(false); }} />`}
    <div class="mark-rule"></div>
    ${inspector()}
    <div class="mark-head">
      <button type="button" class="btn text small" disabled=${active < 1 || !marked(held)}
              title="copy the previous frame's marks onto this one (ctrl+d)" onClick=${act.copyPrevious}>copy previous</button>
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
        : html`<${Loading} inline>reading the steps…<//>`}
    </div>
  <//>`;
}

// The panel's sections, top to bottom. Each folds to one line; the page hands each its own
// props as `parts[id]`, so a new section (a set operation) is one entry here and one part there.
const SECTIONS = [
  { id: "background", Section: BackgroundSection },
  { id: "selection", Section: SelectionSection },
  { id: "size", Section: SizeSection },
  { id: "anchors", Section: AnchorsSection },
  { id: "frames", Section: FramesSection },
  { id: "history", Section: HistorySection },
];

// The line over the save buttons: when the hand work was last kept on the server (work.py).
function KeepNote({ keep }) {
  if (!keep) return null;
  if (keep.state === "failed") {
    return html`<span class="keep-note failed" role="status" title=${keep.error}>work not kept: ${keep.error}</span>`;
  }
  const at = keep.at ? new Date(keep.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "";
  return html`<span class="keep-note" role="status" title="your edits are kept on disk as you go; save writes the cutouts">
    ${keep.state === "keeping" ? "keeping work…" : `work kept · ${at}`}
  </span>`;
}

// `section` is the open one ("" for none); `foot` is {canReset, onReset, busy, saved, keep, onSaveAndContinue}.
export function EditPanel({ section, onSection, parts, foot }) {
  // A click on the open section's head folds it, leaving every section a line.
  const fold = (name) => ({ open: section === name, onToggle: () => onSection(section === name ? "" : name) });
  return html`<div class="edit-panel">
    ${SECTIONS.map(({ id, Section }) => html`<${Section} key=${id} ...${fold(id)} ...${parts[id]} />`)}
    <span class="grow"></span>
    <div class="panel-foot">
      <${KeepNote} keep=${foot.keep} />
      <button class="btn tonal small" disabled=${!foot.canReset} onClick=${foot.onReset}>
        reset frame
      </button>
      <button class="btn filled" disabled=${foot.busy} onClick=${foot.onSaveAndContinue}>
        ${foot.saved ? "continue to sheet →" : "save & continue to sheet →"}
      </button>
    </div>
  </div>`;
}
