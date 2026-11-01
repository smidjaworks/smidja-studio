"use strict";

// The properties panel at the right of the edit workspace, as docks of tabs (ui/panel_tabs.js,
// canvas 2026-10-31 9B): background removal as an explicit action with its knobs, the selection,
// the size the whole set is resized to (or saved at when the host keeps no sets), the anchors,
// the batch of checked frames and the history. Each dock shows its one tab, so two are on screen
// at once; where they sit is the person's (a pref). A tab that acts on frames says on which at its
// head (the scope row), and one that holds something live has a dot (9C). The save foot stays
// under every dock. Props only; the arithmetic behind every button lives in index.js and store.js.

import { useEffect, useState } from "../../../vendor/hooks.module.js";
import { html } from "../../../lib/html.js";
import {
  IconAnchor, IconCheck, IconChevronRight, IconClock, IconContrast, IconCrosshair, IconDiamond, IconExpand, IconFilm,
  IconGrid, IconLasso, IconRect, IconRectDashed, IconX,
} from "../../../ui/icons.js";
import { EmptyState, Loading } from "../../../ui/empty.js";
import { PanelTabs, ScopeRow } from "../../../ui/panel_tabs.js";
import { AnchorGrid } from "../../../ui/anchor_grid.js";
import { Pills } from "./pills.js";
import { HOWS, MODES } from "./select.js";
import { SHAPES, boundsOf, countOf, entryOf, isConvex, marked, shapeOf, summary as markSummary, withShape } from "./anchors.js";
import { plural } from "../../../lib/format.js";
import { Check, Segmented, Switch } from "../../../ui/toggles.js";
import { ColorBox } from "../../../ui/color_box.js";
import { NumberField, TextField } from "../../../ui/fields.js";
import { Select } from "../../../ui/select.js";
import { Slider } from "../slider.js";

// background-remover's methods, and what each is for, in one line.
const METHODS = {
  smooth: "anti-aliased art and video frames: fades and defringes the edge",
  pixel: "pixel art: the same key with hard edges, nothing faded",
  checker: "a painted transparency checkerboard: both squares go",
  outline: "a sprite with a closed dark outline, on any background",
  halo: "pixel art with a pale rim: hard key, rim repainted in sprite colours",
};

// The tabs, and the docks they start in: what acts on the pixels above, what reads the set below.
export const TABS = [
  { id: "background", label: "background", Icon: IconContrast },
  { id: "selection", label: "selection", Icon: IconLasso },
  { id: "size", label: "size", Icon: IconExpand },
  { id: "anchors", label: "anchors", Icon: IconAnchor },
  { id: "frames", label: "frames", Icon: IconFilm },
  { id: "history", label: "history", Icon: IconClock },
];
export const TAB_IDS = TABS.map((tab) => tab.id);
export const DEFAULT_DOCKS = {
  docks: [
    { tabs: ["background", "selection"], active: "background", folded: false, grow: 1 },
    { tabs: ["size", "anchors", "frames", "history"], active: "size", folded: false, grow: 1 },
  ],
  folded: false,
};

// One labelled slider on one row: the label, the track, the value; `onInput` gets the number.
const Range = ({ onInput, ...rest }) =>
  html`<${Slider} layout="row" ...${rest} onInput=${(e) => onInput(Number(e.currentTarget.value))} />`;

// A tab's body, with its scope row over it when it acts on frames.
const Body = ({ scope = null, className = "", children }) => html`
  ${scope && html`<${ScopeRow} ...${scope} />`}
  <div class=${"panel-body" + (className ? " " + className : "")}>${children}</div>`;

// A small caption over a group of knobs.
const Cap = ({ children }) => html`<div class="tab-cap">${children}</div>`;

// What the background knobs are set to, in the few words a tab's title has room for.
function bgSummary(bg) {
  const keyed = bg.method !== "checker" && bg.method !== "outline";
  const grid = bg.method !== "smooth" && bg.grid !== "off" ? `grid ${bg.grid === "size" ? bg.cell + "px" : "auto"}` : "";
  const mode = keyed ? (bg.mode === "colour" ? "colour key" : "auto") : "";
  return [bg.method, mode, grid].filter(Boolean).join(" · ");
}

// The frame keyed each method's way, small, for the method tiles. Fetched only once the pointer
// (or the keyboard) comes to the tiles, one at a time, and asked again for a new frame or new knobs;
// a method whose picture is not back shows its name. Nothing is fetched while the page is busy, as
// the set may be changing under it. checker refuses a frame that is not on a painted checkerboard,
// so its tile is the checkerboard; a frame already cut has no background to key and shows names.
const THUMBED = ["smooth", "pixel", "outline", "halo"];
function useMethodThumbs(thumbKey, keyed) {
  const [asked, setAsked] = useState(null);
  const [thumbs, setThumbs] = useState({ key: null, urls: {} });
  const live = !!keyed && asked === thumbKey;
  useEffect(() => {
    if (!keyed) setAsked(null);
  }, [!!keyed]);
  useEffect(() => {
    if (!live) return undefined;
    let cancelled = false;
    const urls = [];
    const timer = setTimeout(async () => {
      for (const method of THUMBED) {
        if (cancelled) return;
        try {
          const url = URL.createObjectURL(await keyed(method));
          urls.push(url);
          if (!cancelled) setThumbs((was) => ({ key: thumbKey, urls: { ...(was.key === thumbKey ? was.urls : {}), [method]: url } }));
        } catch (error) {
          // The name stands in for a picture that could not be keyed.
        }
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [thumbKey, live]);
  return { urls: live && thumbs.key === thumbKey ? thumbs.urls : {}, ask: () => keyed && asked !== thumbKey && setAsked(thumbKey) };
}

function BackgroundTab({
  bg, setBg, busy, hasFrame, target, previewMask, onTogglePreview, comparing, onToggleCompare, onRemove,
  more, onToggleMore, derives, palette, sample, scope, keyed, thumbKey,
}) {
  const { urls: thumbs, ask } = useMethodThumbs(thumbKey, keyed);
  const method = bg.method;
  const smooth = method === "smooth";
  // checker samples its two colours and outline keys none, so neither has a colour to pick.
  const keyedMethod = method !== "checker" && method !== "outline";
  const colourKey = keyedMethod && bg.mode === "colour";
  // The knobs seldom touched, behind "more": named on its button so nothing is out of sight unsaid.
  const extra = [
    !colourKey && method !== "outline" && "sample depth",
    method !== "outline" && "everywhere",
    !smooth && "pixel grid",
  ].filter(Boolean);
  const tiles = Object.keys(METHODS).map((name) => ({
    value: name,
    title: name,
    label: html`<span class="seg-tile-thumb">${thumbs[name] ? html`<img src=${thumbs[name]} alt="" draggable="false" />` : ""}</span>
      <span class="seg-tile-name">${name}</span>`,
  }));
  return html`<${Body} scope=${scope} className="bg-tab">
    <${Cap}>method<//>
    <div class="tiles-wrap" onPointerEnter=${ask} onFocusIn=${ask}>
      <${Segmented} className="tiles" label="method" value=${method} options=${tiles} onChange=${(m) => setBg({ method: m })} />
    </div>
    <p class="panel-hint one-line" title=${METHODS[method]}>${METHODS[method]}</p>
    ${keyedMethod && html`<div class="knob-row pill-row">
        <span class="row-label">key</span>
        <span class="tab-inline">
          <${Segmented} className="pills" label="mode" value=${bg.mode} options=${[["auto", "auto"], ["colour", "colour key"]]}
            onChange=${(mode) => setBg({ mode })} />
          ${colourKey && html`<${ColorBox} label="key colour" value=${bg.colour} palette=${palette} onSample=${sample}
            onInput=${(e) => setBg({ colour: e.currentTarget.value })} />`}
        </span>
      </div>`}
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
        <${Switch} label="despill faded edges" checked=${bg.despill}
          onChange=${(e) => setBg({ despill: e.currentTarget.checked })} />`}
    ${extra.length > 0 &&
      html`<button type="button" class="fold-more" aria-expanded=${more} title=${extra.join(", ")} onClick=${onToggleMore}>
        <span class="fold-chev" aria-hidden="true"><${IconChevronRight} size="xs" /></span>${more ? "less" : `more · ${extra.join(", ")}`}
      </button>`}
    ${more && !colourKey && method !== "outline" &&
      html`<${Range} label="sample depth" unit="px" min="1" max="8" value=${bg.border}
             onInput=${(border) => setBg({ border })} />`}
    ${more && method !== "outline" &&
      html`<${Check} label="everywhere, not just from the edge" checked=${bg.everywhere}
        onChange=${(e) => setBg({ everywhere: e.currentTarget.checked })} />`}
    ${more && !smooth && html`<${Pills} label="pixel grid" value=${bg.grid}
        options=${[["off", "off"], ["auto", "auto"], ["size", "size"]]}
        onPick=${(grid) => setBg({ grid })} />`}
    ${more && !smooth && bg.grid === "size" &&
      html`<${Range} label="cell" unit="px" title="how many pixels one art pixel spans"
             min="2" max="64" value=${bg.cell} onInput=${(cell) => setBg({ cell })} />`}
    <div class="tab-foot">
      <div class="pair">
        <button type="button" class=${"btn tonal small" + (comparing ? " on" : "")} disabled=${!hasFrame}
                title=${comparing ? "close compare" : "compare methods: the frame keyed every way, side by side"}
                aria-pressed=${comparing} onClick=${onToggleCompare}>
          <${IconGrid} size="sm" /> ${comparing ? "close compare" : "compare methods…"}
        </button>
        <button type="button" class=${"btn tonal small" + (previewMask ? " on" : "")} disabled=${comparing}
                title=${previewMask ? "show the frame" : "preview the mask"} aria-label="preview the mask"
                aria-pressed=${previewMask} onClick=${onTogglePreview}>
          <${IconContrast} size="sm" /> ${previewMask ? "preview on" : "preview"}
        </button>
      </div>
      <button type="button" class="btn filled stacked" disabled=${busy || !hasFrame} onClick=${onRemove}>
        <span>${derives ? "remove background · new set" : "remove background"}</span>
        <small>${derives ? `from ${target}` : `applies to ${target}`}</small>
      </button>
    </div>
  <//>`;
}

// The selection: a rule picks pixels on this frame or the checked ones, laid on as `combine` says
// (shift on select adds, alt takes away), then one action works on them all; the tools paint inside
// them while they are held. What each rule takes is its button's title (select.js has the arithmetic).
function SelectionTab({
  select, setSelect, how, setHow, count, outline, target, active, hasFrame, colour, setColour, palette, sample,
  onSelect, onInvert, onNone, onAct, scope,
}) {
  const mismatch = select.mode === "mismatch";
  const none = !count;
  const act = (kind, label, key, title, danger = false) =>
    html`<button type="button" class=${"btn tonal small sel-act" + (danger ? " danger-text" : "")} disabled=${none && kind !== "invert"}
      title=${title} onClick=${() => onAct(kind)}>
      ${key && html`<kbd class="sel-key">${key}</kbd>`}<span>${label}</span>
    </button>`;
  return html`<${Body} scope=${scope} className="selection-section">
    <div class="tab-count">
      <b class="tab-big">${count ? `${count} px` : "none"}</b>
      <span class="panel-hint">${count ? `selected on frame ${active + 1} · ants on the picture` : "nothing selected on this frame"}</span>
    </div>
    <${Cap}>pick by<//>
    <${Segmented} className="pills" label="select" value=${select.mode} options=${MODES} onChange=${(mode) => setSelect({ mode })} />
    <${Range} label="width" unit="px" min="1" max="8" value=${select.width} onInput=${(width) => setSelect({ width })} />
    ${mismatch &&
      html`<${Range} label="tolerance" title="how unlike the pixel further in an edge pixel must be (a Lab distance)"
        min="1" max="100" value=${select.tolerance} onInput=${(tolerance) => setSelect({ tolerance })} />`}
    <${Pills} label="combine" value=${how} options=${HOWS} onPick=${setHow} />
    <button class="btn filled small" disabled=${!hasFrame} title="shift adds to the selection, alt takes from it"
            onClick=${onSelect}>select on ${target}</button>
    ${mismatch &&
      html`<div class="selection-keep">
        <${Check} label="keep outline colour" checked=${select.keepOutline}
          title="never take the edge's commonest colour: a drawn outline is always unlike the fill"
          onChange=${(e) => setSelect({ keepOutline: e.currentTarget.checked })} />
        ${select.keepOutline && outline &&
          html`<span class="panel-meta" title="the colour kept out"><i class="selection-swatch" style=${`background:${outline}`}></i>${outline}</span>`}
      </div>`}
    <${Cap}>do to it<//>
    <div class="selection-acts" role="group" aria-label="on the selection">
      ${act("erase", "erase", "Del", "clear the selected pixels (Del)", true)}
      ${act("fill", "fill", "", "paint the selected pixels the colour, whole")}
      ${act("recolour", "recolour", "", "the colour's hue on the selected pixels, their lightness kept")}
      ${act("darker", "darker", "", `${select.shade}% of the way to black`)}
      ${act("lighter", "lighter", "", `${select.shade}% of the way to white`)}
      <button type="button" class="btn tonal small sel-act" disabled=${!hasFrame} title="select what is not selected (ctrl+shift+i)"
        onClick=${onInvert}><kbd class="sel-key">^⇧I</kbd><span>invert</span></button>
      <button type="button" class="btn tonal small sel-act" disabled=${none} title="drop the selection (ctrl+d, esc)"
        onClick=${onNone}><kbd class="sel-key">Esc</kbd><span>none</span></button>
    </div>
    <div class="knob-row pill-row">
      <span class="row-label">colour</span>
      <${ColorBox} label="fill and recolour colour" value=${colour} palette=${palette} onSample=${sample} onInput=${(e) => setColour(e.currentTarget.value)} />
    </div>
    <${Range} label="step" unit="%" title="how far darker and lighter go toward black or white" min="5" max="60"
      value=${select.shade} onInput=${(shade) => setSelect({ shade })} />
    <p class="panel-hint tab-foot">tools paint inside it · each action is one undo step; making or dropping it is not</p>
  <//>`;
}

// The sizes a game asks for most, under "side"; the art's own size and a typed one are presets.
const SIDES = ["256", "128", "96", "64", "48", "32", "24", "16"];
const PRESETS = [["source", "source"], ["art", "art"], ["side", "side"], ["custom", "custom"]];

const RESAMPLES = {
  snap: "pixel art: one colour per painted block, then to the size with hard pixels",
  nearest: "hard pixels straight from the frame, soft edges and all",
  smooth: "blended, for art that is not pixel art",
};

// Where a frame stays put as it is fitted: resize.py knows the centre and the feet.
const ANCHOR_CELLS = {
  4: { value: "centre", label: "centre" },
  7: { value: "feet", label: "feet" },
};
const ANCHOR_WORDS = {
  centre: "centre: the middle stays put",
  feet: "feet: the bottom-centre stays put, so a walk does not bob",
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

// Before and after at one scale: the frame's size and the size saved, as boxes.
function BeforeAfter({ info, thumb }) {
  if (!info || !info.from || !info.to) return null;
  const most = Math.max(info.from[0], info.from[1], info.to[0], info.to[1], 1);
  const box = (pair, cls, img) => {
    const k = 96 / most;
    return html`<span class="ba-cell">
      <span class=${"ba-box " + cls} style=${`width:${Math.max(4, Math.round(pair[0] * k))}px;height:${Math.max(4, Math.round(pair[1] * k))}px`}>
        ${img && html`<img src=${img} alt="" draggable="false" />`}
      </span>
      <span class="ba-dims">${dims(pair)}</span>
    </span>`;
  };
  return html`<div class="ba" role="img" aria-label=${`before ${dims(info.from)}, after ${dims(info.to)}`}>
    ${box(info.from, "before", thumb)}<span class="ba-arrow" aria-hidden="true">→</span>${box(info.to, "after", null)}
  </div>`;
}

function SizeTab({ resize, setResize, info, frameCount, derives, ready, busy, onResize, thumb }) {
  const art = resize.preset === "art";
  const resizing = resize.preset !== "source";
  const preset = SIDES.includes(resize.preset) ? "side" : resize.preset;
  const pickPreset = (next) => setResize({ preset: next === "side" ? (SIDES.includes(resize.preset) ? resize.preset : "64") : next });
  return html`<${Body} className="size-section">
    <${Pills} label="preset" value=${preset} options=${PRESETS} onPick=${pickPreset} />
    ${preset === "side" &&
      html`<${Select} label="size"
        title=${`every frame${frameCount ? ` · ${frameCount}` : ""} is ${derives ? "resized to" : "saved at"} this size`}
        value=${resize.preset} options=${SIDES} onChange=${(e) => setResize({ preset: e.currentTarget.value })} />`}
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
      html`<div class="knob-row pill-row"><span class="row-label">anchor</span>
        <${AnchorGrid} label="anchor" value=${resize.anchor} options=${ANCHOR_CELLS}
          onChange=${(anchor) => setResize({ anchor })} caption=${ANCHOR_WORDS[resize.anchor]} />
      </div>`}
    ${resizing && !art &&
      html`<${Pills} label="resample" value=${resize.resample}
        options=${Object.keys(RESAMPLES).map((r) => ({ value: r, label: r, title: RESAMPLES[r] }))}
        onPick=${(resample) => setResize({ resample })} />`}
    ${resizing &&
      html`<${Switch} label="trim to the sprite first" checked=${resize.trim}
        onChange=${(e) => setResize({ trim: e.currentTarget.checked })} />`}
    ${art && html`<p class="panel-hint">one pixel per painted block, nothing scaled</p>`}
    ${resizing && info && html`<${Cap}>before · after<//><${BeforeAfter} info=${info} thumb=${thumb} />`}
    ${resizing && info && html`<p class="panel-hint size-readout" title=${readout(info)}>${readout(info)}</p>`}
    ${resizing && info && info.note && html`<p class="panel-hint size-note">${info.note}</p>`}
    ${!resizing && html`<p class="panel-hint">${derives ? "pick a size to resize to." : "frames are saved at their own size."}</p>`}
    ${derives &&
      html`<div class="tab-foot">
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

// What each kind of mark is drawn as in its row, the shape and colour it has on the canvas.
const GLYPH = {
  pivot: html`<${IconCrosshair} size="md" />`,
  hurtbox: html`<${IconRect} size="md" />`,
  hitbox: html`<${IconRectDashed} size="md" />`,
  point: html`<${IconDiamond} size="sm" filled=${true} />`,
};
const BOX_SHAPES = SHAPES.filter(([key]) => key === "rect" || key === "ellipse" || key === "capsule");

function anchorsSummary(held, active, frameCount) {
  return marked(held) ? `${markSummary(held, active) || "none here"} · ${marked(held)}/${frameCount}` : "none yet";
}

// The marks of the active frame (anchors.js) as a list: one row each, the selected one drawn lit and
// the same as on the canvas. Under it, the fields of that mark only, and which frames carry marks.
function AnchorsTab({ held, active, size, anchors, setAnchors, act, frameCount, MenuButton = null, scope }) {
  const [naming, setNaming] = useState(false);
  const entry = entryOf(held, active);
  const names = held.points;
  const selected = anchors.place === "point" ? "point:" + anchors.point : anchors.place;
  const select = (key) => (key.startsWith("point:") ? act.pick(key.slice(6)) : setAnchors({ place: key }));
  const placed = (entry.points && Object.keys(entry.points).length) || 0;
  const count = (entry.pivot ? 1 : 0) + (entry.hurtbox ? 1 : 0) + (entry.hitbox ? 1 : 0) + placed;

  // What each line of the clear menu would take, so nothing is guessed.
  const here = (kind) => countOf(held, kind, active);
  const everywhere = (kind) => countOf(held, kind);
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

  const row = (key, kind, name, chip, remove) => html`<div class=${"mark-row k-" + kind + (selected === key ? " on" : "")} key=${key}>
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
      <${Pills} label="shape" value=${shape} options=${BOX_SHAPES}
        onPick=${(next) => act.set(kind, withShape(next, boundsOf(value)))} />
      <${MarkFields} fields=${["x", "y", "w", "h"]} value=${boundsOf(value)} onChange=${(v) => act.set(kind, withShape(shape, v))} /></div>`;
  };

  const carried = marked(held);
  return html`<${Body} scope=${scope} className="anchors-section">
    <div class="mark-head">
      <span class="mark-tools">
        ${MenuButton && html`<${MenuButton} label="+ add" caret title="place a pivot, a box or a named point" items=${addItems} onPick=${addPick} />`}
        <button type="button" class="btn tonal small" disabled=${active < 1 || !carried}
                title="copy the previous frame's marks onto this one (ctrl+d)" onClick=${act.copyPrevious}>copy previous <kbd class="sel-key">^D</kbd></button>
      </span>
      ${MenuButton && carried > 0 &&
        html`<${MenuButton} label="clear" caret title="take marks off this frame or the whole set" items=${clearItems} onPick=${clearPick} />`}
    </div>
    <span class="cap">this frame · ${plural(count, "mark")}</span>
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
    <p class="panel-hint tab-foot">${carried ? `on ${carried} of ${frameCount} frames · a frame without takes the first that has some` : "no frame carries anchors yet"}</p>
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

// The set at a glance: how many frames are cleaned and checked, a tile per frame to check, and the
// ways to check many at once. The filmstrip stays the way to move between frames.
function FramesTab({ frames, cleaned, checked, active, thumbOf, onToggle, onCheckAll, onCheckNone, onCheckUncleaned, onResetChecked }) {
  return html`<${Body} className="frames-tab">
    <div class="tab-count">
      <b class="tab-big">${cleaned.size} / ${frames.length}</b>
      <span class="panel-hint">cleaned · ${checked.size} checked</span>
    </div>
    <div class="frames-grid" role="group" aria-label="frames">
      ${frames.map((f) => {
        const on = checked.has(f.index);
        const clean = cleaned.has(f.index);
        return html`<button type="button" key=${f.index} class=${"frames-cell" + (on ? " checked" : "") + (f.index === active ? " current" : "")}
          aria-pressed=${on} title=${`${on ? "uncheck" : "check"} frame ${f.index + 1}`} onClick=${() => onToggle(f.index)}>
          <span class="frames-thumb"><img src=${thumbOf(f.index)} alt="" draggable="false" loading="lazy" />
            <span class=${"frames-check" + (on ? " on" : "")} aria-hidden="true">${on && html`<${IconCheck} size="xs" />`}</span>
          </span>
          <span class="frames-meta"><span class="frames-num">${String(f.index + 1).padStart(3, "0")}</span>
            <span class=${clean ? "frames-clean" : "frames-raw"}>${clean ? "cleaned" : "raw"}</span></span>
        </button>`;
      })}
    </div>
    <div class="pair">
      <button type="button" class="btn tonal small" title="check every frame (ctrl+A)" disabled=${checked.size === frames.length}
        onClick=${onCheckAll}>check all <kbd class="sel-key">^A</kbd></button>
      <button type="button" class="btn tonal small" disabled=${checked.size === 0} onClick=${onCheckNone}>check none</button>
    </div>
    <div class="pair">
      <button type="button" class="btn tonal small" title="check the frames with no key and no hand work"
        disabled=${cleaned.size === frames.length} onClick=${onCheckUncleaned}>check uncleaned</button>
      <button type="button" class="btn tonal small" title="take the hand work and the key off every checked frame (undoable, frame by frame)"
        disabled=${checked.size === 0} onClick=${onResetChecked}>reset checked</button>
    </div>
    <p class="panel-hint tab-foot">cleaned: the frame has a key or hand work · the filmstrip below moves between frames</p>
  <//>`;
}

const clock = (at) => (at ? new Date(at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "");

// The steps of the active frame, or of every frame held and the set's layers; the one at the cursor
// is lit, those past it faded as undone. Clicking one jumps its frame there.
function HistoryTab({ frame, steps, onJump, onJumpAt, onUndo, onRedo, canUndo, canRedo }) {
  const [scope, setScope] = useState("frame");
  const set = scope === "set";
  const item = (key, n, label, at, cls, onClick, title) => html`<button type="button" key=${key}
      class=${"history-item" + cls} disabled=${!onClick} title=${title} onClick=${onClick}>
    <span class="history-n">${n}</span><span class="history-label">${label}</span><span class="history-at">${clock(at)}</span>
  </button>`;
  return html`<${Body} className="history-tab"
      scope=${{ label: "history of", value: scope, options: [["frame", "this frame"], ["set", "the set"]], onChange: setScope }}>
    <div class="history">
      ${!set && (frame
        ? frame.ops.map((op, i) => item(i, i + 1, op.label, op.at,
            (i === frame.cursor - 1 ? " on" : "") + (i >= frame.cursor ? " undone" : ""), () => onJump(i + 1)))
        : html`<${Loading} inline>reading the steps…<//>`)}
      ${set && steps.map((s, i) => item(s.key, i + 1, s.label, s.at, (s.on ? " on" : "") + (s.undone ? " undone" : ""),
        s.targets ? () => onJumpAt(s.targets) : null, s.targets ? undefined : "a change to the set's layers: undo and redo take it back"))}
    </div>
    <p class="panel-hint">${set ? "every frame held and the set's layers, oldest first; a click jumps that frame" : "click a step to go back to it; the steps after it fade until you draw again"}</p>
    <div class="pair tab-foot">
      <button type="button" class="btn tonal small" disabled=${!canUndo} title="undo (ctrl+z)" onClick=${onUndo}>undo <kbd class="sel-key">^Z</kbd></button>
      <button type="button" class="btn tonal small" disabled=${!canRedo} title="redo (ctrl+shift+z)" onClick=${onRedo}>redo <kbd class="sel-key">^⇧Z</kbd></button>
    </div>
  <//>`;
}

const PARTS = {
  background: BackgroundTab,
  selection: SelectionTab,
  size: SizeTab,
  anchors: AnchorsTab,
  frames: FramesTab,
  history: HistoryTab,
};

// What each tab is set to, in the few words its title has room for (a tab says it on hover).
function titles(parts) {
  const sel = parts.selection;
  const fr = parts.frames;
  const hist = parts.history;
  return {
    background: bgSummary(parts.background.bg),
    selection: sel.count ? `${sel.count} px · ${sel.select.mode}` : `none · ${sel.select.mode} ${sel.select.width}px`,
    size: sizeSummary(parts.size.resize, parts.size.info),
    anchors: anchorsSummary(parts.anchors.held, parts.anchors.active, parts.anchors.frameCount),
    frames: `${fr.cleaned.size}/${fr.frames.length} cleaned`,
    history: hist.frame ? `${hist.frame.cursor}/${hist.frame.ops.length} steps` : "",
  };
}

// The line over the save buttons: when the hand work was last kept on the server (work.py).
function KeepNote({ keep }) {
  if (!keep) return null;
  if (keep.state === "failed") {
    return html`<span class="keep-note failed" role="status" title=${keep.error}>work not kept: ${keep.error}</span>`;
  }
  return html`<span class="keep-note" role="status" title="your edits are kept on disk as you go; save writes the cutouts">
    ${keep.state === "keeping" ? "keeping work…" : `work kept · ${clock(keep.at)}`}
  </span>`;
}

// `layout` is where the tabs sit (ui/panel_tabs.js), `onLayout` hears a change; `parts[id]` are each
// tab's props; `dots` ({ id: [kind, why] }) the tabs holding something live; `foot` is
// {canReset, onReset, busy, saved, keep, onSaveAndContinue}.
export function EditPanel({ layout, onLayout, parts, dots, foot }) {
  const words = titles(parts);
  const tabs = TABS.map((tab) => ({
    ...tab,
    title: words[tab.id],
    dot: dots[tab.id] ? dots[tab.id][0] : null,
    dotTitle: dots[tab.id] ? dots[tab.id][1] : undefined,
  }));
  const save = foot.saved ? "continue to sheet →" : "save & continue to sheet →";
  return html`<${PanelTabs} className="edit-panel" label="properties" tabs=${tabs} layout=${layout} onLayout=${onLayout}
    render=${(id) => {
      const Part = PARTS[id];
      return html`<${Part} key=${id} ...${parts[id]} />`;
    }}
    foot=${html`<div class="panel-foot">
      <${KeepNote} keep=${foot.keep} />
      <button class="btn tonal small" disabled=${!foot.canReset} onClick=${foot.onReset}>
        reset frame
      </button>
      <button class="btn filled" disabled=${foot.busy} onClick=${foot.onSaveAndContinue}>${save}</button>
    </div>`}
    footFolded=${html`<div class="panel-foot folded">
      <button type="button" class="btn filled square" disabled=${foot.busy} title=${save} aria-label=${save}
        onClick=${foot.onSaveAndContinue}><${IconCheck} size="sm" /></button>
    </div>`} />`;
}

