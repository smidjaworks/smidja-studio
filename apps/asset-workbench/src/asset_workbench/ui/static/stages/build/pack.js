"use strict";

// The sheet page: pack-sprites' knobs in a settings card, the sheet drawn
// in a preview card beside it. The layout is recomputed as the knobs turn;
// Save runs the real writer, so the sheet and atlas land exactly as the
// command would have written them -- and, when an engine is ticked, the
// file that engine loads directly beside them (pack-sprites --export).
// The saved sheet's named animations are made in the same card ("animations"):
// they live in its atlas, and the engine files carry every one of them.
// Other frame sets may join the sheet after the open set's frames (a character's idle, run
// and attack on one atlas, canvas C2), each bringing an animation named in its row; so may one
// picture (sheet canvas 2026-11-03, M3: pack_picture.tsx). The frames themselves drag into another
// order on the sheet preview (F2a: pack_cells.tsx).

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { EmptySlot, Loading } from "../../ui/empty.js";
import { IconGrid, IconX } from "../../ui/icons.js";
import * as api from "./api.js";
import { useBanner } from "../../ui/banner.js";
import { useKnobs } from "./stage_hooks.js";
import { StageHead } from "./chrome.js";
import { SheetPlayer } from "./pack_play.js";
import { FrameData } from "./pack_data.js";
import { SheetAnimations } from "./animate.js";
import { folderName } from "../../lib/format.js";
import { MenuButton } from "../../ui/menus.js";
import { ReorderList } from "../../ui/reorder.js";
import { moved } from "../../lib/collections.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { Select } from "../../ui/select.js";
import { useFileDrop } from "../../shared/picker.js";
import { SheetPictureDialog, keepFile } from "./pack_picture.js";
import { usePackCells } from "./pack_cells.js";

export const DEFAULTS = {
  mode: "grid",
  columns: "",
  rows: "",
  cell: "",
  padding: 0,
  margin: 0,
  max_width: 2048,
  trim: false,
  pot: false,
  square: false,
  background: "none",
  exports: [],
  pixel_snap: false,
  pixel_size: "",
  colors: "",
  keep_size: false,
  frame_data: false,
};

// What each engine export writes beside the sheet, as pack-sprites names it.
const ENGINES = [
  ["godot", "Godot", ".tres", "a Godot 4 SpriteFrames: AtlasTexture regions of the sheet, one entry per animation"],
  ["aseprite", "Aseprite", ".aseprite.json", "Aseprite's JSON export, which most engine loaders read; one tag per animation"],
  ["unity", "Unity", ".png.meta", "Unity's importer settings: the sheet as named sprites"],
];

// A set's tint on the sheet preview and its row, by its place on the sheet (the open set's
// first): the identity colours, in an order that keeps neighbours apart (0 and 1 are both warm).
const TINTS = [0, 3, 2, 4, 5, 1];
const tint = (at) => `--tint: var(--id-${TINTS[at % TINTS.length]}, var(--text-tertiary))`;

// The sets joining the open one as the server takes them: a name left empty is the set's own (a
// picture's row names its picture instead of a set); `ownAt` is where the open set's frames sit
// among theirs (first unless dragged, canvas O1); `order` each set's frames in the order dragged
// on the sheet (F2a), by file name.
const joinedBody = (joined, own, ownAt = 0, order = {}) => ({
  sets: joined.map((row) => ({
    ...(row.picture ? { picture: row.picture } : { set: row.set }),
    ...(row.animation.trim() ? { animation: row.animation.trim() } : {}),
  })),
  ...(joined.length && own.trim() ? { own_animation: own.trim() } : {}),
  ...(joined.length && ownAt ? { own_at: Math.min(ownAt, joined.length) } : {}),
  ...(Object.keys(order).length ? { frame_order: order } : {}),
});
// The menu's last item: one picture, not a set.
const A_PICTURE = "+picture";

// animation, fps and loop were the one exported animation's, before a sheet carried its own;
// knobs remembered from then are dropped.
// The cell sizes the frames suggest (sheet grid + section loops canvas, G1): their own canvas
// (what an empty cell knob packs to), square, a power of two each way, and a fifth more room,
// each once; any other is typed ("a size of mine…"). The packer refuses a cell a frame does not fit.
const MINE = "+mine";
const pow2 = (n) => 2 ** Math.ceil(Math.log2(Math.max(1, n)));
const up8 = (n) => Math.ceil(n / 8) * 8;
function cellSizes(frames) {
  if (!frames || !frames.length) return [{ value: "", label: "the frames' size", detail: "the largest frame's canvas" }];
  const w = Math.max(...frames.map((f) => f.source.w));
  const h = Math.max(...frames.map((f) => f.source.h));
  const s = Math.max(w, h);
  const sizes = [
    ["", w, h, "the frames", "the largest frame's canvas; nothing to spare"],
    [null, s, s, "square", "the longer side both ways"],
    [null, pow2(w), pow2(h), "power of two", "for engines and GPUs that want 2ⁿ"],
    [null, up8(w * 1.2), up8(h * 1.2), "with room", "a fifth more, for frames that grow later"],
  ];
  const seen = new Set();
  return sizes.filter(([, a, b]) => !seen.has(`${a}x${b}`) && seen.add(`${a}x${b}`))
    .map(([value, a, b, what, detail]) => ({ value: value ?? `${a}x${b}`, label: `${a}×${b} · ${what}`, detail }));
}

// The grid's cells over the sheet preview, in its own pixels, numbered from 1 as the frames are.
function gridCells(sheet, knobs) {
  if (!sheet || sheet.layout !== "grid" || !sheet.cell) return [];
  const margin = Number(knobs.margin) || 0;
  const padding = Number(knobs.padding) || 0;
  const { width: cw, height: ch } = sheet.cell;
  return Array.from({ length: sheet.columns * sheet.rows }, (_, i) => ({
    n: i + 1,
    x: margin + (i % sheet.columns) * (cw + padding),
    y: margin + Math.floor(i / sheet.columns) * (ch + padding),
    w: cw,
    h: ch,
  }));
}

export function payload({ animation, fps, loop, ...knobs }) {
  return {
    ...knobs,
    columns: knobs.columns === "" ? null : Number(knobs.columns),
    rows: knobs.rows === "" ? null : Number(knobs.rows),
    padding: Number(knobs.padding),
    margin: Number(knobs.margin),
    max_width: Number(knobs.max_width),
    pixel_size: knobs.pixel_size === "" || knobs.pixel_size === "auto" ? "auto" : Number(knobs.pixel_size),
    colors: knobs.colors === "" ? null : Number(knobs.colors),
  };
}

export function PackStage({ stage, onSaved, startView = "sheet" }) {
  const [layout, setLayout] = useState(null);
  const [preview, setPreview] = useState(null);
  const [typingCell, setTypingCell] = useState(false); // "a size of mine…" chosen, typed in its own field
  // The preview card shows the sheet, plays it through its atlas, lists its frame data,
  // or makes the saved sheet's animations.
  const [view, setView] = useState(startView);
  // Counts the saves, so the animations read the sheet anew after each one.
  const [saves, setSaves] = useState(0);
  // The saved sheet's animation names; null while there is no saved sheet.
  const [animations, setAnimations] = useState(null);
  // One frame before and after pixel snap, while it is on.
  const [snapPair, setSnapPair] = useState(null);
  // The other sets on the sheet ({set, animation, count}), the open set's own animation name,
  // and the sets that may join (null until read). Kept with the sheet, not with the knobs,
  // which every set shares; the layout reads them through the ref.
  const [joined, setJoinedState] = useState([]);
  const [ownAnimation, setOwnAnimationState] = useState("");
  const [ownAt, setOwnAtState] = useState(0);
  const [offered, setOffered] = useState(null);
  const [pickingPicture, setPickingPicture] = useState(false);
  const joining = useRef({ joined: [], own: "", ownAt: 0, order: {} });
  const sheetImg = useRef(null);
  const showBanner = useBanner();
  const bodyOf = (now) => joinedBody(now.joined, now.own, now.ownAt, now.order);

  const { knobs, set, notify } = useKnobs(
    DEFAULTS,
    async (next) => {
      const body = { ...payload(next), ...bodyOf(joining.current) };
      try {
        setLayout(await api.pack.layout(body));
      } catch (error) {
        setLayout(null);
        showBanner.error(error);
        return;
      }
      try {
        const url = await api.pack.preview(body);
        setPreview((old) => {
          if (old) URL.revokeObjectURL(old);
          return url;
        });
      } catch (error) {
        showBanner.error(error);
      }
      if (!next.pixel_snap) { setSnapPair(null); return; }
      try {
        const url = await api.pack.snapPreview(body);
        setSnapPair((old) => {
          if (old) URL.revokeObjectURL(old);
          return url;
        });
      } catch (error) {
        showBanner.error(error);
      }
    },
    { initial: true, key: "pack.knobs" }
  );

  // The saved sheet's revision: the animations view is made again when it changes (a save here,
  // a flip's copies put on the sheet, or the sheet written from another tab), never on a stale one.
  const [revision, setRevision] = useState(null);
  const readAnimations = () =>
    api.animate.state()
      .then((data) => {
        setAnimations(data.sheet ? data.animations.map((a) => a.name) : null);
        setRevision(data.revision);
      })
      .catch(() => { setAnimations(null); setRevision((now) => now ?? ""); });
  // Read again after each save, and each time the animations view is opened.
  useEffect(() => { readAnimations(); }, [saves, view === "animations"]);

  // The sets the saved sheet carries come back with it; a sheet saved again keeps what it holds.
  useEffect(() => {
    api.pack.sets()
      .then((data) => {
        const counts = new Map(data.offered.map((o) => [o.name, o.count]));
        setOffered(data.offered);
        if (saves === 0) {
          // The order the saved sheet has each set's frames in, when it is not the files' own.
          const order = Object.fromEntries([[data.own, data.own_order || []], ...data.joined.map((row) => [row.set, row.order || []])]
            .filter(([, files]) => files.length));
          joining.current = {
            joined: data.joined.map((row) => ({ set: row.set, picture: row.picture, animation: row.animation,
              count: row.picture ? 1 : counts.get(row.set) ?? row.count })),
            own: data.own_animation || "",
            ownAt: data.own_at || 0,
            order,
          };
          setJoinedState(joining.current.joined);
          setOwnAnimationState(joining.current.own);
          setOwnAtState(joining.current.ownAt);
          if (data.joined.length || Object.keys(order).length) notify(knobs);
        }
      })
      .catch(() => setOffered([]));
  }, [saves]);
  // A set taken off before the open one moves it up a place; the open set never sits past the last.
  const changeJoined = (rows, own = joining.current.own, at = Math.min(joining.current.ownAt, rows.length)) => {
    joining.current = { ...joining.current, joined: rows, own, ownAt: at };
    setJoinedState(rows);
    setOwnAnimationState(own);
    setOwnAtState(at);
    notify(knobs);
  };
  // A set's frames in the order dragged on the sheet (F2a); none given puts every set back in its
  // files' order. The layout it brings back redraws the page.
  const changeOrder = (order) => {
    joining.current = { ...joining.current, order };
    notify(knobs);
  };
  const addSet = (name) => {
    if (name === A_PICTURE) { setPickingPicture(true); return; }
    const found = (offered || []).find((o) => o.name === name);
    if (found) changeJoined([...joining.current.joined, { set: name, animation: "", count: found.count }]);
  };
  // A picture the server kept goes on the sheet as a row of its own, after the others.
  const addPicture = (kept) => {
    const rows = joining.current.joined;
    if (rows.some((r) => r.picture === kept.picture)) {
      showBanner.error(`${kept.picture}.png is on this sheet already`);
      return;
    }
    changeJoined([...rows, { set: `picture:${kept.picture}`, picture: kept.picture, animation: "", count: 1 }]);
  };
  const [dropOver, drop] = useFileDrop(async (files) => {
    for (const file of files) {
      try {
        addPicture(await keepFile(file));
      } catch (error) {
        showBanner.error(error);
        return;
      }
    }
  });
  const takeOff = (name) => {
    const rows = joining.current.joined;
    const gone = rows.findIndex((r) => r.set === name);
    const at = joining.current.ownAt;
    changeJoined(rows.filter((r) => r.set !== name), joining.current.own, gone >= 0 && gone < at ? at - 1 : at);
  };
  // The rows in the sheet's order, the open set's among them; dragged, the sheet packs in the new order.
  const OWN = { own: true };
  const setRows = [...joined.slice(0, ownAt), OWN, ...joined.slice(ownAt)];
  const moveSet = (from, to) => {
    const next = moved(setRows, from, to);
    const at = next.indexOf(OWN);
    changeJoined(next.filter((r) => r !== OWN), joining.current.own, at);
  };

  const save = async () => {
    try {
      const data = await api.pack.save({ ...payload(knobs), ...bodyOf(joining.current) });
      const also = (data.exports || []).map((e) => e.file);
      const changed = data.changed || [];
      showBanner(`written to ${data.output} and ${data.atlas}` +
        (also.length ? `, with ${also.join(", ")}` : "") +
        (changed.length ? `; frames these animations played are gone, check them: ${changed.join(", ")}` : ""),
        { kind: changed.length ? "error" : "done" });
      setSaves((n) => n + 1);
      if (onSaved) onSaved();
    } catch (error) {
      showBanner.error(error);
    }
  };

  const toggleExport = (engine, on) =>
    set("exports", on ? [...knobs.exports.filter((e) => e !== engine), engine]
      : knobs.exports.filter((e) => e !== engine));
  const exporting = knobs.exports.length;
  const name = folderName(stage.input) || "sheet";

  const snapped = layout && layout.pixel_snap;

  const sheet = layout && layout.sheet;
  // A snapped sheet is small; it is drawn a whole number of times larger, so its pixels show.
  const zoom = snapped && snapped.size > 1 && sheet
    ? Math.max(1, Math.floor(Math.min(600 / sheet.width, 240 / sheet.height))) : 1;
  const used = layout ? Math.round(layout.occupancy * 100) : 0;
  const sizes = cellSizes(layout && layout.frames);
  const cellChoice = typingCell || (knobs.cell && !sizes.some((o) => o.value === knobs.cell)) ? MINE : knobs.cell;
  const cells = gridCells(sheet, knobs);
  const count = layout ? layout.source.count : stage.count;
  // Each joined set's frames on the preview, tinted as its row, while other sets are on the sheet.
  const regions = sheet && joined.length > 0 && layout.sets
    ? layout.frames.map((frame, i) => ({ frame, at: layout.sets.findIndex((span) => i >= span.first && i < span.first + span.count) }))
    : [];
  const available = (offered || []).filter((o) => !joined.some((row) => row.set === o.name));
  // A row's own name: a set's, or a picture's.
  const rowName = (row) => row.picture || row.set;
  // What a save gives an animation: every set the sheet has none for (by its name).
  const toMake = joined.length > 0 && animations !== null
    ? [ownAnimation.trim() || name, ...joined.map((row) => row.animation.trim() || rowName(row))].filter((a) => !animations.includes(a))
    : [];
  // The frames dragged on the sheet into another order (F2a), in the sheet view.
  const cellDrag = usePackCells({
    layout, cells, imgRef: sheetImg, disabled: view !== "sheet" || !preview,
    onOrder: (setName, files) => changeOrder({ ...joining.current.order, [setName]: files }),
  });
  const addItems = [
    ...available.map((o) => ({ id: o.name, label: o.name, desc: `${o.count} frames` })),
    ...(available.length ? ["divider"] : []),
    { id: A_PICTURE, label: "a picture…", desc: "one image from the renders, the library or disk; or drop it on this list" },
  ];

  return html`<div class="stage">
    <${StageHead} title="sheet" count=${`${count} sprites`} folder=${stage.input} />
    <div class="cards">
      <div class="card">
        <div class="card-label" id="pack-sets">sets on this sheet</div>
        <div class=${"pack-sets-drop" + (dropOver ? " over" : "")} ...${drop}>
        <${ReorderList} className="pack-sets" label="sets on this sheet" items=${setRows} keyOf=${(row) => (row === OWN ? "+own" : row.set)}
          onMove=${moveSet} renderItem=${(row, at) => (row === OWN
            ? html`<div class="pack-set" style=${tint(at)}>
                <span class="pack-set-tint"></span>
                <span class="pack-set-name" title=${name}>${name}</span>
                <span class="pack-set-count">${stage.count}</span>
                ${joined.length > 0 && html`<${TextField} bare label=${`animation ${name} brings`} className="select text pack-set-anim"
                  value=${ownAnimation} placeholder=${name} maxLength=${64}
                  onInput=${(e) => changeJoined(joined, e.currentTarget.value)} />
                  <span class="pack-set-gap" aria-hidden="true"></span>`}
              </div>`
            : html`<div class="pack-set" style=${tint(at)}>
                ${row.picture
                  ? html`<img class="pack-set-pic" src=${api.pack.pictureUrl(row.picture)} alt="" />`
                  : html`<span class="pack-set-tint"></span>`}
                <span class="pack-set-name" title=${row.picture ? `${row.picture}.png` : row.set}>${row.picture ? `${row.picture}.png` : row.set}</span>
                ${row.picture && html`<span class="pack-set-kind">a picture</span>`}
                <span class="pack-set-count">${row.count}</span>
                <${TextField} bare label=${`animation ${rowName(row)} brings`} className="select text pack-set-anim"
                  value=${row.animation} placeholder=${rowName(row)} maxLength=${64}
                  onInput=${(e) => changeJoined(joined.map((r) => (r.set === row.set ? { ...r, animation: e.currentTarget.value } : r)))} />
                <button type="button" class="icon-btn" aria-label=${`take ${rowName(row)} off the sheet`} title="take it off the sheet"
                  onClick=${() => takeOff(row.set)}><${IconX} size="sm" /></button>
              </div>`)} />
        ${dropOver && html`<p class="hint pack-drop-hint">drop to add it as one picture: one cell, an animation of one frame</p>`}
        </div>
        <div class="pack-sets-foot">
          <${MenuButton} label="+ add" caret
            title="another frame set's frames after these, or one picture, each with an animation of its own: a character's idle, run and attack on one sheet"
            items=${addItems} onPick=${addSet} />
          ${joined.length > 0 && html`<span class="hint">${count} frames · one sheet, one ${knobs.exports.length ? "set of engine files" : "atlas"}</span>`}
        </div>
        ${pickingPicture && html`<${SheetPictureDialog} onClose=${() => setPickingPicture(false)}
          onKept=${(kept) => { setPickingPicture(false); addPicture(kept); }} />`}
        <div class="card-label">atlas settings</div>
        <div class="fields">
          <${Select} label="layout" title="uniform grid, or shelf-packed by size"
            value=${knobs.mode} options=${["grid", "packed"]}
            onChange=${(e) => set("mode", e.currentTarget.value)} />
          ${knobs.mode === "grid"
            ? html`<${NumberField} label="columns"
                  title="grid columns; empty aims for a near-square sheet"
                  min="1" value=${knobs.columns} placeholder="auto"
                  onInput=${(e) => set("columns", e.currentTarget.value)} />
                <${NumberField} label="rows" title="grid rows; empty derives it"
                  min="1" value=${knobs.rows} placeholder="auto"
                  onInput=${(e) => set("rows", e.currentTarget.value)} />
                <${Select} label="cell" title="each cell's size; a frame sits in the middle of its cell"
                  value=${cellChoice}
                  options=${[...sizes, { value: MINE, label: "a size of mine…", detail: "width × height, at least the frames' size" }]}
                  onChange=${(e) => {
                    const value = e.currentTarget.value;
                    setTypingCell(value === MINE);
                    if (value !== MINE) set("cell", value);
                  }} />
                ${cellChoice === MINE && html`<${TextField} label="size" title="the cell as WxH, at least the frames' size"
                  value=${knobs.cell} placeholder="WxH"
                  onInput=${(e) => set("cell", e.currentTarget.value)} />`}`
            : html`<${NumberField} label="max width"
                  title="packed layout wraps at this width" min="1"
                  value=${knobs.max_width}
                  onInput=${(e) => set("max_width", e.currentTarget.value)} />`}
          <${NumberField} label="padding" title="pixels of gap between sprites"
            min="0" value=${knobs.padding}
            onInput=${(e) => set("padding", e.currentTarget.value)} />
          <${NumberField} label="margin" title="pixels of border around the sheet"
            min="0" value=${knobs.margin}
            onInput=${(e) => set("margin", e.currentTarget.value)} />
          <${TextField} label="background"
            title="fill colour: none, #rrggbb[aa], a colour name, or r,g,b[,a]"
            value=${knobs.background}
            onInput=${(e) => set("background", e.currentTarget.value)} />
        </div>
        <div class="fields">
          ${knobs.mode === "grid"
            ? html`<${Switch} label="power-of-two" title="round the sheet up to a power of two"
                  checked=${knobs.pot}
                  onChange=${(e) => set("pot", e.currentTarget.checked)} />
                <${Switch} label="square" title="make the sheet square"
                  checked=${knobs.square}
                  onChange=${(e) => set("square", e.currentTarget.checked)} />`
            : null}
          <${Switch} label="trim" title="crop transparent borders before packing"
            checked=${knobs.trim}
            onChange=${(e) => set("trim", e.currentTarget.checked)} />
        </div>
        <div class="card-label sub">pixel snap</div>
        <div class="fields">
          <${Switch} label="snap to the art's grid"
            title="put pixel art back on its own pixels: one colour per block, at its true size"
            checked=${knobs.pixel_snap}
            onChange=${(e) => set("pixel_snap", e.currentTarget.checked)} />
          ${knobs.pixel_snap && html`<${TextField} label="pixel size"
              title="the block size the art was painted at; empty finds it"
              value=${knobs.pixel_size} placeholder="auto"
              onInput=${(e) => set("pixel_size", e.currentTarget.value)} />
            <${NumberField} label="colours" title="share one palette of at most this many colours; empty keeps them all"
              min="1" max="256" value=${knobs.colors} placeholder="all"
              onInput=${(e) => set("colors", e.currentTarget.value)} />
            <${Switch} label="keep size" title="scale the clean pixels back up to about the old size"
              checked=${knobs.keep_size}
              onChange=${(e) => set("keep_size", e.currentTarget.checked)} />`}
        </div>
        ${snapped && html`<div class="snap-info">
          ${snapped.size > 1
            ? `${snapped.detected ? "found" : "given"} ${snapped.size} px blocks · ${snapped.from.join("×")} → ${snapped.to.join("×")}`
            : "no pixel grid found; frames left as they are (give a pixel size if they have one)"}
          ${snapped.palette.length > 0 && html`<span class="swatches" aria-label=${`${snapped.palette.length} colours`}>
            ${snapped.palette.map((c) => html`<span key=${c} class="swatch" title=${c} style=${`background: ${c}`}></span>`)}</span>`}
        </div>`}
        <div class="card-label sub" id="pack-exports">also write, for</div>
        <div class="fields exports" role="group" aria-labelledby="pack-exports">
          ${ENGINES.map(([engine, label, suffix, title]) => html`<${Switch} key=${engine}
            label=${`${label} ${suffix}`} title=${title}
            checked=${knobs.exports.includes(engine)}
            onChange=${(e) => toggleExport(engine, e.currentTarget.checked)} />`)}
        </div>
        <div class="fields">
          <${Switch} label="frame data" title="write each frame's pivot, boxes and points (from the anchors saved in edit) into the atlas"
            checked=${knobs.frame_data}
            onChange=${(e) => set("frame_data", e.currentTarget.checked)} />
        </div>
        <div class="anim-line" title="the engine files carry every animation the saved sheet has">
          <span>${animations === null
            ? "animations: save the sheet, then make them on it"
            : animations.length
            ? `animations: ${animations.join(", ")}`
            : `animations: none yet; the engine files play the whole sheet as "${name}"`}${toMake.length
            ? ` · saving adds ${toMake.join(", ")}` : ""}</span>
          ${animations !== null && view !== "animations" && html`<button type="button" class="btn text"
            onClick=${() => setView("animations")}>${animations.length ? "edit" : "make one"} →</button>`}
        </div>
        <button class="btn filled" disabled=${!layout} onClick=${save}>
          ${exporting ? `save sheet + ${exporting} export${exporting > 1 ? "s" : ""}` : "save sheet"}
        </button>
      </div>
      <div class="card wide">
        <div class="card-head">
          <div class="card-label">
            ${view === "animations" ? "the saved sheet's animations"
              : `sheet preview${sheet ? ` · ${sheet.width}×${sheet.height}` : ""}`}
          </div>
          <${Segmented} label="preview" value=${view} onChange=${setView} options=${[
            { value: "sheet", label: "sheet" },
            { value: "play", label: "play", disabled: !(preview && layout), title: "play the sheet through the atlas the save would write" },
            { value: "data", label: "data", disabled: !layout, title: "each frame's rect, pivot, boxes and points, as the atlas will carry them" },
            { value: "animations", label: "animations", title: "the animations the saved sheet carries: idle, run, attack" },
          ]} />
        </div>
        ${view === "animations" && revision === null
          ? html`<${Loading} slot className="stage-slot">reading the sheet…<//>`
          : view === "animations"
          ? html`<${SheetAnimations} version=${revision}
              onSaved=${() => { readAnimations(); if (onSaved) onSaved(); }}
              onPack=${() => setView("sheet")} />`
          : html`${sheet
              ? html`<div class="stats">
                  ${sheet.layout === "grid"
                    ? `grid, ${sheet.columns}×${sheet.rows} of ` +
                      `${sheet.cell.width}×${sheet.cell.height} cells`
                    : "packed"}
                  <span class="occupancy" title="fraction of the sheet covered by sprites">
                    <span style=${`width: ${used}%`}></span>
                  </span>
                  ${used}% used
                </div>`
              : html`<div class="stats">turn the knobs to see a sheet</div>`}
            ${view === "sheet" && cellDrag.line && html`<div class="hint pack-order">${cellDrag.line}
              ${cellDrag.ordered && html`<button type="button" class="btn text small"
                title="every set's frames back in the order of their files" onClick=${() => changeOrder({})}>back to file order</button>`}</div>`}
            ${view === "data" && layout
              ? html`<${FrameData} layout=${layout} on=${knobs.frame_data} name=${name} onTurnOn=${() => set("frame_data", true)} />`
              : view === "play" && preview && layout
              ? html`<${SheetPlayer} src=${preview} layout=${layout} fps=${12}
                  pixelated=${!!(snapped && snapped.size > 1)} />`
              : !preview
              ? html`<${EmptySlot} className="stage-slot" icon=${IconGrid}>the sheet shows here<//>`
              : html`<div class=${"checker" + (snapped && snapped.size > 1 ? " pixelated" : "")}>
                  <div class="pack-sheet">
                    <img ref=${sheetImg} src=${preview} alt="sheet preview" style=${zoom > 1 ? `width: ${sheet.width * zoom}px` : ""} />
                    ${cellDrag.overlay || cells.length > 0 && html`<div class="pack-grid" aria-hidden="true">
                      ${cells.map((c) => html`<span key=${c.n} class="pack-cell"
                        style=${`left: ${(c.x / sheet.width) * 100}%; top: ${(c.y / sheet.height) * 100}%; ` +
                          `width: ${(c.w / sheet.width) * 100}%; height: ${(c.h / sheet.height) * 100}%`}>
                        ${sheet.columns <= 16 && html`<span class="pack-cell-n">${c.n}</span>`}</span>`)}
                    </div>`}
                    ${regions.map(({ frame, at }) => at >= 0 && html`<span key=${frame.index} class="pack-region" aria-hidden="true"
                      style=${`${tint(at)}; left: ${(frame.x / sheet.width) * 100}%; top: ${(frame.y / sheet.height) * 100}%; ` +
                        `width: ${(frame.w / sheet.width) * 100}%; height: ${(frame.h / sheet.height) * 100}%`}></span>`)}
                  </div>
                </div>
                ${zoom > 1 && html`<div class="stats">drawn ${zoom}× larger</div>`}`}
            ${snapPair && html`<div class="card-label sub">first frame · before and after</div>
              <div class="checker snap-pair"><img src=${snapPair} alt="the first frame before and after pixel snap" /></div>`}`}
      </div>
    </div>
  </div>`;
}
