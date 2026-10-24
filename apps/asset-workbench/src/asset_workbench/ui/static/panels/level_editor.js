"use strict";

// One level, edited: its layers (the area's backgrounds, back to front), the sprites placed in it
// and its markers down the left; the level in the middle, with the camera's strip under it; what is
// selected on the right, or the level's own numbers when nothing is. Every change is saved a moment
// after it is made: the level through /levels/save, a layer's scroll and repeat as that background.
// A sprite is a slot of the catalog; "+ sprite" lists every slot that has a sheet. Selecting a tile
// layer turns the pointer into its paint tool (panels/level_tiles.js). Ctrl+Z steps back through the
// level's changes (not a layer's, which are its background's). *Play* runs a character through the
// level instead (panels/level_play.js); nothing is changed while playing. *Budget* weighs what it
// loads in memory (panels/level_budget.js). A layer that repeats is checked for a seam and can be
// mended; a picture can be split into layers through ComfyUI (panels/level_split.js).

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";
import { useAnswer, useDebounced } from "../lib/hooks.js";
import { useKeys } from "../lib/keys.js";
import { useBanner } from "../ui/banner.js";
import { KeyHints, NumberField, Segmented, SelectBox, Switch, TextField } from "../ui/components.js";
import { Drawer } from "../ui/drawer.js";
import { IconChevronLeft, IconPlus, IconRedo, IconUndo } from "../ui/icons.js";
import { Loading } from "../ui/empty.js";
import * as api from "../lib/api.js";
import { LevelCanvas, ScreenStrip } from "./level_canvas.js";
import { LevelExportDialog } from "./level_export.js";
import { PlayPanel, findings, playable, slotFor, usePlay } from "./level_play.js";
import { BudgetMain, BudgetPanel, useBudget } from "./level_budget.js";
import { LevelSplitDialog } from "./level_split.js";
import { COLLISIONS, TILE_TOOLS, TILE_TOOL_KEYS, TilePalette, cellList, cellMap, seams, useTileset } from "./level_tiles.js";

const NUMBERS = [
  ["w", "width", 16, 65536, 16], ["h", "height", 16, 65536, 16], ["view_w", "camera width", 16, 8192, 16],
  ["view_h", "camera height", 16, 8192, 16], ["tile", "tile", 4, 256, 1], ["actor_h", "a character stands", 4, 2048, 1],
];
const STATUS_WORDS = { approved: "approved", needs_review: "review", in_progress: "in progress", planned: "planned", missing: "missing" };
const slotLabel = (s) => `${s.owner} · ${s.animation}${s.direction ? ` · ${s.direction}` : ""}`;
const plain = (sprites) => sprites.map(({ slot, ...kept }) => kept);
const HISTORY = 100;
// Changes closer together than this are one step back.
const MERGE_MS = 800;
const tileName = (taken) => ["ground", "platforms", "decor"].find((n) => !taken.has(n)) || `tiles ${taken.size + 1}`;

// A number typed into a field, or null while it is not one yet.
const typed = (text) => (String(text).trim() === "" || Number.isNaN(Number(text)) ? null : Number(text));

function useFitZoom(ref, width) {
  const [fit, setFit] = useState(1);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const watch = new ResizeObserver(() => setFit(Math.max(0.05, (el.clientWidth - 24) / width)));
    watch.observe(el);
    return () => watch.disconnect();
  }, [width]);
  return fit;
}

function Row({ on, label, detail, hidden, onToggle, onClick }) {
  return html`<div class=${"lv-row" + (on ? " on" : "")}>
    ${onToggle && html`<button type="button" class=${"lv-eye" + (hidden ? " off" : "")} aria-pressed=${!hidden}
      aria-label=${`${hidden ? "show" : "hide"} ${label}`} title=${hidden ? "show" : "hide"} onClick=${onToggle}></button>`}
    <button type="button" class="lv-row-name" onClick=${onClick}>${label}</button>
    ${detail && html`<span class="lv-row-detail">${detail}</span>`}
  </div>`;
}

function SlotDrawer({ slots, onPick, onClose }) {
  return html`<${Drawer} title="add a sprite" hint="every slot of the catalog that has a sheet; it stays a pointer to the slot"
    label="add a sprite" onClose=${onClose}>
    ${slots.length === 0
      ? html`<p class="hint">No slot has a sheet yet. A pack or animate save of a slot's frame set gives it one, or assign a
          library sheet to it in the catalog.</p>`
      : html`<div class="lv-slots">${slots.map((s) => html`<button type="button" key=${s.id} class="lv-slot" onClick=${() => onPick(s)}>
          <span class="lv-slot-pic">${s.draw && html`<${SlotPicture} slot=${s} />`}</span>
          <span class="lv-slot-text"><b>${s.owner}</b><span class="hint">${s.animation}${s.direction ? ` · ${s.direction}` : ""}</span></span>
          <span class=${"chip" + (s.status === "approved" ? " ok" : " warn")}>${STATUS_WORDS[s.status] || s.status}</span>
        </button>`)}</div>`}
  <//>`;
}

// A slot's first frame, fitted into a 40 px square.
function SlotPicture({ slot }) {
  const draw = slot.draw;
  const f = draw.frames[0];
  const s = 40 / Math.max(f.w, f.h);
  return html`<span style=${`width:${f.w * s}px;height:${f.h * s}px;background-image:url("${draw.image}");` +
    `background-size:${draw.sheet_w * s}px ${draw.sheet_h * s}px;background-position:${-f.x * s}px ${-f.y * s}px`}></span>`;
}

function SpriteInspector({ sprite, slot, slots, onChange, onRemove }) {
  const options = slots.map((s) => ({ value: s.id, label: slotLabel(s), detail: STATUS_WORDS[s.status] || s.status }));
  if (sprite.animation_id && !slots.some((s) => s.id === sprite.animation_id) && slot) options.unshift({ value: slot.id, label: slotLabel(slot), detail: "no sheet" });
  const num = (key) => (e) => { const n = typed(e.currentTarget.value); if (n !== null) onChange({ [key]: n }); };
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${sprite.name || slot?.owner || "sprite"}</b>
      <span class="hint">${slot ? `${slot.owner_kind} · ${STATUS_WORDS[slot.status] || slot.status}` : "its slot is gone"}</span></div>
    <div class="knob"><span class="knob-label">slot</span>
      <${SelectBox} label="slot" value=${sprite.animation_id || ""} options=${options} placeholder="choose a slot…"
        onChange=${(e) => onChange({ animation_id: e.currentTarget.value || null })} /></div>
    <${TextField} label="name in the game" value=${sprite.name} placeholder=${slot?.owner || ""}
      onInput=${(e) => onChange({ name: e.currentTarget.value })} />
    <div class="lv-form-row">
      <${NumberField} label="x" unit="px" min=${0} value=${String(sprite.x)} onInput=${num("x")} />
      <${NumberField} label="y" unit="px" min=${0} value=${String(sprite.y)} onInput=${num("y")} />
    </div>
    <${NumberField} label="scale" min=${0.05} max=${20} step=${0.05} value=${String(sprite.scale)} onInput=${num("scale")} />
    <${Switch} label="flip" checked=${sprite.flip} onChange=${(e) => onChange({ flip: e.currentTarget.checked })} />
    ${slot && slot.status !== "approved" && html`<p class="hint warn">This slot is ${STATUS_WORDS[slot.status] || slot.status}: only approved slots go to the game.</p>`}
    ${slot && !slot.draw && html`<p class="hint warn">This slot has no sheet yet, so it is drawn as a box.</p>`}
    <button type="button" class="btn text danger" onClick=${onRemove}>remove from the level</button>
  </div>`;
}

function MarkerInspector({ marker, onChange, onRemove }) {
  const num = (key) => (e) => { const n = typed(e.currentTarget.value); if (n !== null) onChange({ [key]: n }); };
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${marker.name}</b><span class="hint">a marker: a point the game looks up by name</span></div>
    <${TextField} label="name" value=${marker.name} onInput=${(e) => onChange({ name: e.currentTarget.value })} />
    <div class="lv-form-row">
      <${NumberField} label="x" unit="px" min=${0} value=${String(marker.x)} onInput=${num("x")} />
      <${NumberField} label="y" unit="px" min=${0} value=${String(marker.y)} onInput=${num("y")} />
    </div>
    <button type="button" class="btn text danger" onClick=${onRemove}>remove the marker</button>
  </div>`;
}

// Whether a repeating layer's right edge runs into its left, and mending it when it does not.
function SeamCheck({ layer, onMended }) {
  const showBanner = useBanner();
  const [strip, setStrip] = useState(64);
  const [busy, setBusy] = useState(false);
  const [seam] = useAnswer(() => api.levels.seam(layer.id), [layer.id, layer.image], { onError: (e) => showBanner(e, true) });
  const mend = () => {
    setBusy(true);
    api.levels.mend({ background_id: layer.id, strip })
      .then((answer) => { showBanner(answer.seam.wraps ? "mended: the edges now meet" : "mended, but the edges still differ"); onMended(answer.entry_id); })
      .catch((e) => showBanner(e, true))
      .finally(() => setBusy(false));
  };
  return html`<div class="lv-seam">
    <span class="cap">wraps?</span>
    ${!seam ? html`<span class="hint">measuring…</span>` : html`
      <div class="lv-seam-edges" aria-label="the right edge beside the left">
        <span style=${`background-image:url(${layer.image});background-position:right center`}></span>
        <i class=${seam.wraps ? "" : "warn"}></i>
        <span style=${`background-image:url(${layer.image});background-position:left center`}></span>
      </div>
      <span class=${"hint" + (seam.wraps ? "" : " warn")} role="status">${seam.wraps
        ? `The edges meet (ΔE ${seam.delta} down the seam).`
        : `The right edge doesn't meet the left: ΔE ${seam.delta} down the seam.`}</span>
      ${!seam.wraps && html`<${NumberField} label="strip" unit="px" min=${4} max=${1024} step=${4} value=${String(strip)}
          onInput=${(e) => { const n = Number(e.currentTarget.value); if (n >= 4 && n <= 1024) setStrip(Math.round(n)); }} />
        <button type="button" class="btn tonal small" disabled=${busy} onClick=${mend}>${busy ? "mending…" : "mend the seam"}</button>
        <p class="hint">Blends ${strip} px at each edge into the picture's middle, so the edges meet. Makes a new picture; the old one
          stays in the library.</p>`}`}
  </div>`;
}

function LayerInspector({ layer, onChange, onMended }) {
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${layer.name}</b>
      <span class="hint">${layer.type}${layer.variant ? ` · ${layer.variant}` : ""} · ${STATUS_WORDS[layer.status] || layer.status}</span></div>
    ${!layer.image && html`<p class="hint warn">No picture yet: link one to this background in catalog › Backgrounds.</p>`}
    ${layer.drawn && html`<${NumberField} label="scroll" unit="× camera" min=${0} max=${4} step=${0.05}
      value=${layer.scroll === null ? "" : String(layer.scroll)} placeholder=${String(layer.suggested)}
      onInput=${(e) => { const n = typed(e.currentTarget.value); if (n !== null || e.currentTarget.value === "") onChange({ scroll: n }); }} />
      <p class="hint">1 moves with the ground, 0 stays put; blank uses ${layer.suggested}, from its place in the stack.</p>
      <${Switch} label="repeat across" checked=${layer.tileable} onChange=${(e) => onChange({ tileable: e.currentTarget.checked })} />`}
    ${layer.drawn && layer.image && layer.tileable && html`<${SeamCheck} layer=${layer} onMended=${onMended} />`}
  </div>`;
}

function TileInspector({ layer, level, tilesets, stamp, marking, onStamp, onMarking, onChange, onRemove }) {
  const tileset = tilesets.find((l) => l.id === layer.tileset_id) || null;
  const set = useTileset(tileset?.image, layer.src);
  const found = seams(layer.cells, set).length;
  const toggleSolid = ([tx, ty]) => {
    const has = layer.solid.some((t) => t[0] === tx && t[1] === ty);
    onChange({ solid: has ? layer.solid.filter((t) => t[0] !== tx || t[1] !== ty) : [...layer.solid, [tx, ty]] });
  };
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${layer.name}</b>
      <span class="hint">a tile layer · ${plural(layer.cells.length, "cell")}${set ? ` · ${set.columns * set.rows} tiles` : ""}</span></div>
    <${TextField} label="name" value=${layer.name} onInput=${(e) => onChange({ name: e.currentTarget.value })} />
    <div class="knob"><span class="knob-label">tileset</span>
      <${SelectBox} label="tileset" value=${layer.tileset_id || ""} placeholder="choose a tileset…"
        options=${tilesets.map((l) => ({ value: l.id, label: l.name, detail: l.image ? "" : "no picture" }))}
        onChange=${(e) => onChange({ tileset_id: e.currentTarget.value || null })} /></div>
    ${tilesets.length === 0 && html`<p class="hint warn">This area has no tileset yet: add a background of type tileset to it in catalog ›
      Backgrounds, and link its picture.</p>`}
    ${tileset && !tileset.image && html`<p class="hint warn">${tileset.name} has no picture yet: link one in catalog › Backgrounds.</p>`}
    <${NumberField} label="a tile in the tileset" unit="px" min=${1} max=${1024} value=${String(layer.src)}
      onInput=${(e) => { const n = typed(e.currentTarget.value); if (n !== null && n >= 1 && n <= 1024) onChange({ src: Math.round(n) }); }} />
    ${set && html`<${TilePalette} set=${set} stamp=${stamp} solid=${layer.solid} marking=${marking} onStamp=${onStamp} onSolid=${toggleSolid} />
      <p class="hint">${marking ? "Click a tile to make it solid or not." : "Click a tile to paint with it; drag for a block. Alt-click the level picks one up."}</p>`}
    <${Switch} label="mark solid tiles" checked=${marking} onChange=${(e) => onMarking(e.currentTarget.checked)} />
    <div class="knob"><span class="knob-label">collision</span>
      <${Segmented} label="collision" value=${layer.collision} options=${COLLISIONS} onChange=${(collision) => onChange({ collision })} /></div>
    <p class="hint">${layer.collision === "one_way" ? "Solid tiles are stood on from above and jumped through from below."
      : layer.collision === "solid" ? `${plural(layer.solid.length, "solid tile")}: walls and floors in the game.` : "Nothing in this layer stops a character."}</p>
    ${set?.pixels && html`<p class=${"hint" + (found ? " warn" : "")}>${found
      ? `${plural(found, "edge")} where two tiles don't meet, outlined amber.`
      : "Every painted edge meets its neighbour."}</p>`}
    <button type="button" class="btn text danger" onClick=${onRemove}>remove the tile layer</button>
  </div>`;
}

function LevelInspector({ level, onChange }) {
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>the level</b><span class="hint">in game pixels</span></div>
    <div class="lv-form-row">
      ${NUMBERS.map(([key, label, min, max, step]) => html`<${NumberField} key=${key} label=${label} unit="px" min=${min} max=${max} step=${step}
        value=${String(level[key])} onInput=${(e) => { const n = typed(e.currentTarget.value); if (n !== null && n >= min && n <= max) onChange({ [key]: Math.round(n) }); }} />`)}
    </div>
    <p class="hint">A character's standing height (catalog › characters) is drawn ${level.actor_h} px tall here; a sprite's scale
      multiplies it.</p>
  </div>`;
}

export function LevelEditor({ areaId, version, onBack }) {
  const showBanner = useBanner();
  const [fresh, setFresh] = useState(0); // a split placed: read the level again
  const [data] = useAnswer(() => api.levels.level(areaId), [areaId, version, fresh], { onError: (e) => showBanner(e, true) });
  const [level, setLevel] = useState(null);
  const [layers, setLayers] = useState([]);
  const [selection, setSelection] = useState(null); // {kind: sprite|marker|layer, index | id}
  const [hidden, setHidden] = useState(() => new Set());
  const [cameraX, setCameraX] = useState(0);
  const [zoomMode, setZoomMode] = useState("fit");
  const [grid, setGrid] = useState(true);
  const [snap, setSnap] = useState(true);
  const [animate, setAnimate] = useState(true);
  const [adding, setAdding] = useState(false);
  const [saved, setSaved] = useState("saved");
  const [tool, setTool] = useState("brush");
  const [stamp, setStamp] = useState(null); // {tx, ty, w, h} of the tileset
  const [marking, setMarking] = useState(false);
  const [showSeams, setShowSeams] = useState(true);
  const [mode, setMode] = useState("edit");
  const [playAs, setPlayAs] = useState("");
  const [playing, setPlaying] = useState({ run: 140, jump: 3, boxes: false, slow: false });
  const [exporting, setExporting] = useState(false);
  const [splitting, setSplitting] = useState(false);
  // What the live link last did: null, or the save's `exported` (what was written, or an error).
  const [written, setWritten] = useState(null);
  const [, setSteps] = useState(0); // redraws the undo buttons
  const history = useRef({ past: [], future: [], at: 0 });
  const viewRef = useRef(null);
  // The level as it is now, for a save after a drag (whose moves only set state).
  const latest = useRef(null);
  latest.current = level;
  const paintIndex = selection?.kind === "tiles" ? selection.index : -1;
  useEffect(() => { setStamp(null); setMarking(false); }, [paintIndex]);

  useEffect(() => {
    if (!data) return;
    setLevel({ ...data.level, sprites: plain(data.level.sprites) });
    setLayers(data.layers);
  }, [data]);

  const slots = data ? data.slots : [];
  const known = new Map(slots.map((s) => [s.id, s]));
  for (const sprite of data ? data.level.sprites : []) if (sprite.slot && !known.has(sprite.slot.id)) known.set(sprite.slot.id, sprite.slot);
  const slotOf = (id) => (id ? known.get(id) || null : null);

  const fit = useFitZoom(viewRef, level ? (mode === "play" ? level.view_w : level.w) : 1);
  const zoom = zoomMode === "fit" ? fit : Number(zoomMode);

  const store = useDebounced((next) => {
    const { id, area_id, created, updated, ...rest } = next;
    api.levels.save({ area_id: areaId, ...rest })
      .then((answer) => {
        setSaved("saved");
        if (answer.exported) setWritten(answer.exported);
        if (answer.exported?.error) showBanner(`not written to Godot: ${answer.exported.error}`, { kind: "warn" });
      })
      .catch((error) => { setSaved("not saved"); showBanner(error, true); });
  }, 500);
  // `before` is kept as a step back; with `merge`, changes made in quick succession (typing a
  // number) share one step.
  const remember = (before, merge = false) => {
    const h = history.current;
    const now = Date.now();
    if (!(merge && h.past.length && now - h.at < MERGE_MS)) {
      h.past.push(before);
      if (h.past.length > HISTORY) h.past.shift();
    }
    h.at = merge ? now : 0;
    h.future = [];
    setSteps((n) => n + 1);
  };
  const travel = (from, to) => {
    const h = history.current;
    if (!h[from].length) return;
    h[to].push(latest.current);
    const next = h[from].pop();
    h.at = 0;
    setLevel(next);
    setSaved("saving…");
    store(next);
    setSteps((n) => n + 1);
  };
  const undo = () => travel("past", "future");
  const redo = () => travel("future", "past");
  const change = (patch) => {
    remember(level, true);
    const next = { ...level, ...patch };
    setLevel(next);
    setSaved("saving…");
    store(next);
  };
  const storeLayer = useDebounced((id, patch) => {
    api.catalog.backgrounds.save({ id, ...patch }).catch((error) => showBanner(error, true));
  }, 400);
  const changeLayer = (id, patch) => {
    setLayers(layers.map((l) => (l.id === id ? { ...l, ...patch } : l)));
    storeLayer(id, patch);
  };

  const at = () => ({ x: Math.round(cameraX + level.view_w / 2), y: Math.max(0, level.h - level.tile * 2) });
  const addSprite = (slot) => {
    const sprites = [...level.sprites, { animation_id: slot.id, name: "", ...at(), scale: 1, flip: false }];
    change({ sprites });
    setSelection({ kind: "sprite", index: sprites.length - 1 });
    setAdding(false);
  };
  const addMarker = () => {
    const taken = new Set(level.markers.map((m) => m.name));
    const name = !taken.has("spawn") ? "spawn" : !taken.has("exit") ? "exit" : `marker ${level.markers.length + 1}`;
    const markers = [...level.markers, { name, ...at() }];
    change({ markers });
    setSelection({ kind: "marker", index: markers.length - 1 });
  };
  const addTiles = () => {
    const tilesets = layers.filter((l) => l.type === "tileset");
    const tiles = [...level.tiles, {
      name: tileName(new Set(level.tiles.map((l) => l.name))), tileset_id: tilesets[0]?.id || null, src: level.tile,
      collision: "solid", cells: [], solid: [],
    }];
    change({ tiles });
    setSelection({ kind: "tiles", index: tiles.length - 1 });
  };
  // A paint tool's change to the selected tile layer's cells; saved when the stroke ends.
  const editCells = (fn) => setLevel((now) => {
    const map = cellMap(now.tiles[paintIndex].cells);
    fn(map, { columns: Math.ceil(now.w / now.tile), rows: Math.ceil(now.h / now.tile) });
    return { ...now, tiles: now.tiles.map((l, i) => (i === paintIndex ? { ...l, cells: cellList(map) } : l)) };
  });
  const listOf = (kind) => (kind === "sprite" ? "sprites" : kind === "tiles" ? "tiles" : "markers");
  const patchItem = (kind, index, patch) => {
    const key = listOf(kind);
    change({ [key]: level[key].map((item, i) => (i === index ? { ...item, ...patch } : item)) });
  };
  const removeItem = (kind, index) => {
    const key = listOf(kind);
    change({ [key]: level[key].filter((_, i) => i !== index) });
    setSelection(null);
  };
  const toggle = (key) => {
    const next = new Set(hidden);
    if (next.has(key)) next.delete(key); else next.add(key);
    setHidden(next);
  };

  useKeys((event, key) => {
    if (!level || adding) return false;
    if (mode === "play") {
      if (key !== "escape") return false;
      setMode("edit");
      return true;
    }
    if (key === "escape" && selection) { setSelection(null); return true; }
    if ((event.ctrlKey || event.metaKey) && (key === "z" || key === "y")) {
      event.preventDefault();
      if (key === "y" || event.shiftKey) redo(); else undo();
      return true;
    }
    if (paintIndex >= 0 && TILE_TOOL_KEYS[key] && !event.ctrlKey && !event.metaKey && !event.altKey) { setTool(TILE_TOOL_KEYS[key]); return true; }
    const item = selection?.kind === "sprite" || selection?.kind === "marker" ? level[listOf(selection.kind)][selection.index] : null;
    if (!item) return false;
    if (key === "delete" || key === "backspace") { removeItem(selection.kind, selection.index); return true; }
    const step = event.shiftKey ? level.tile : 1;
    const moves = { arrowleft: [-step, 0], arrowright: [step, 0], arrowup: [0, -step], arrowdown: [0, step] };
    if (!moves[key]) return false;
    event.preventDefault();
    patchItem(selection.kind, selection.index, { x: Math.max(0, item.x + moves[key][0]), y: Math.max(0, item.y + moves[key][1]) });
    return true;
  }, { active: !!level });

  const owners = playable(slots);
  const owner = owners.has(playAs) ? playAs : [...owners.keys()][0] || "";
  const ownSlots = owners.get(owner) || [];
  const budget = useBudget(areaId, mode === "budget", (e) => showBanner(e, true));
  const frame = usePlay({ on: mode === "play" && !!level && ownSlots.length > 0, level, run: playing.run, jump: playing.jump, slow: playing.slow, onExit: () => setMode("edit") });

  if (!data || !level) return html`<div class="stage"><${Loading} /></div>`;

  const selected = selection?.kind === "sprite" || selection?.kind === "marker" ? level[listOf(selection.kind)][selection.index] : null;
  const selectedLayer = selection?.kind === "layer" ? layers.find((l) => l.id === selection.id) : null;
  const selectedTiles = paintIndex >= 0 ? level.tiles[paintIndex] || null : null;
  const tilesets = layers.filter((l) => l.type === "tileset");
  const tileImage = (layer) => tilesets.find((l) => l.id === layer.tileset_id)?.image || null;
  const paint = selectedTiles && {
    index: paintIndex, tool, stamp, onEdit: editCells,
    onPick: (picked) => { setStamp(picked); if (tool === "erase") setTool("brush"); },
  };
  const h = history.current;
  const play = mode === "play";
  const player = play && frame && { ...frame, ...slotFor(ownSlots, frame.state, frame.facing), boxes: playing.boxes };
  const screens = Math.ceil(level.w / level.view_w);
  return html`<div class="stage lv-editor">
    <div class="lv-head">
      <button type="button" class="btn text small" onClick=${onBack}><${IconChevronLeft} size=${14} /> levels</button>
      <h1 class="lv-title">${data.area.name}</h1>
      <span class="hint">${data.area.kind} · ${level.w} × ${level.h} · ${plural(screens, "screen")} · ${level.tile} px tiles</span>
      <span class=${"hint lv-saved" + (saved === "not saved" ? " warn" : "")} role="status">${saved}</span>
      <${Segmented} label="mode" value=${mode} options=${[["edit", "edit"], ["play", "▶ play"], ["budget", "budget"]]}
        onChange=${(next) => { setMode(next); if (next === "play") { setSelection(null); document.activeElement?.blur?.(); } }} />
      <button type="button" class=${"btn small" + (level.export.live ? " lv-live" + (written?.error ? " warn" : "") : "")}
        title=${level.export.live ? (written?.error ? `not written: ${written.error}` : `every save is written into ${level.export.folder}`) : ""}
        onClick=${() => setExporting(true)}>${level.export.live ? "● live · Godot" : "export to Godot"}</button>
    </div>
    <div class="lv-body">
      <div class="lv-side" aria-label="what is in the level">
        <div class="lv-sec">
          <div class="lv-sec-head"><span class="cap">layers · ${layers.length}</span></div>
          ${layers.length === 0 && html`<p class="hint">No backgrounds yet: add them to this area in catalog › Backgrounds.</p>`}
          ${[...layers].reverse().map((l) => html`<${Row} key=${l.id} label=${l.name}
            on=${selection?.kind === "layer" && selection.id === l.id}
            detail=${!l.image ? "no picture" : l.drawn ? `${(l.scroll ?? l.suggested).toFixed(2)}` : l.type}
            hidden=${hidden.has(l.id)} onToggle=${l.drawn ? () => toggle(l.id) : null}
            onClick=${() => setSelection({ kind: "layer", id: l.id })} />`)}
          <button type="button" class="btn text small lv-split-open" onClick=${() => setSplitting(true)}>split a picture into layers…</button>
        </div>
        <div class="lv-sec">
          <div class="lv-sec-head"><span class="cap">tiles · ${level.tiles.length}</span>
            <button type="button" class="btn text small" onClick=${addTiles}><${IconPlus} size=${12} /> tile layer</button></div>
          ${level.tiles.map((l, i) => html`<${Row} key=${i} label=${l.name} detail=${plural(l.cells.length, "cell")}
            on=${paintIndex === i} hidden=${hidden.has(`tiles:${i}`)} onToggle=${() => toggle(`tiles:${i}`)}
            onClick=${() => setSelection({ kind: "tiles", index: i })} />`)}
        </div>
        <div class="lv-sec">
          <div class="lv-sec-head"><span class="cap">sprites · ${level.sprites.length}</span>
            <button type="button" class="btn text small" onClick=${() => setAdding(true)}><${IconPlus} size=${12} /> sprite</button></div>
          ${level.sprites.map((s, i) => {
            const slot = slotOf(s.animation_id);
            return html`<${Row} key=${i} label=${s.name || slot?.owner || "gone"} detail=${slot ? slot.animation : "slot gone"}
              on=${selection?.kind === "sprite" && selection.index === i} onClick=${() => setSelection({ kind: "sprite", index: i })} />`;
          })}
        </div>
        <div class="lv-sec">
          <div class="lv-sec-head"><span class="cap">markers · ${level.markers.length}</span>
            <button type="button" class="btn text small" onClick=${addMarker}><${IconPlus} size=${12} /> marker</button></div>
          ${level.markers.map((m, i) => html`<${Row} key=${i} label=${m.name} detail=${`${m.x}, ${m.y}`}
            on=${selection?.kind === "marker" && selection.index === i} onClick=${() => setSelection({ kind: "marker", index: i })} />`)}
        </div>
      </div>
      ${mode === "budget" ? html`<div class="lv-main"><${BudgetMain} budget=${budget} budgetMb=${level.budget_mb} /></div>` : html`<div class="lv-main">
        ${play ? html`<div class="lv-tools"><span class="hint">${`${owner ? `playing as ${owner}` : "nobody to play"} from ${
            level.markers.find((m) => m.name.toLowerCase() === "spawn") ? "spawn" : level.markers[0]?.name || "the left"}`}</span>
          <span class="grow"></span>
          <${Segmented} label="zoom" value=${zoomMode} options=${[["fit", "fit"], ["1", "1×"], ["2", "2×"], ["4", "4×"]]} onChange=${setZoomMode} />
        </div>` : html`<div class="lv-tools">
          <button type="button" class="icon-btn" aria-label="undo" title="undo (ctrl+z)" disabled=${!h.past.length} onClick=${undo}>
            <${IconUndo} size=${15} /></button>
          <button type="button" class="icon-btn" aria-label="redo" title="redo (ctrl+shift+z)" disabled=${!h.future.length} onClick=${redo}>
            <${IconRedo} size=${15} /></button>
          ${paint && html`<${Segmented} label="paint tool" value=${tool} onChange=${setTool}
            options=${TILE_TOOLS.map(([value, label]) => ({ value, label, title: `${label} (${Object.keys(TILE_TOOL_KEYS).find((k) => TILE_TOOL_KEYS[k] === value)})` }))} />
            <span class="hint">painting ${selectedTiles.name}${!stamp && tool !== "erase" ? ": pick a tile in the inspector" : ""}</span>`}
          <${Switch} label="grid" checked=${grid} onChange=${(e) => setGrid(e.currentTarget.checked)} />
          ${!paint && html`<${Switch} label="snap to tiles" checked=${snap} onChange=${(e) => setSnap(e.currentTarget.checked)} />
            <${Switch} label="animate" checked=${animate} onChange=${(e) => setAnimate(e.currentTarget.checked)} />`}
          ${level.tiles.length > 0 && html`<${Switch} label="edge check" checked=${showSeams} onChange=${(e) => setShowSeams(e.currentTarget.checked)} />`}
          <span class="grow"></span>
          <${Segmented} label="zoom" value=${zoomMode} options=${[["fit", "fit"], ["1", "1×"], ["2", "2×"], ["4", "4×"]]} onChange=${setZoomMode} />
        </div>`}
        <div class="lv-view" ref=${viewRef}>
          <${LevelCanvas} level=${level} layers=${layers} hidden=${hidden} slotOf=${slotOf} selection=${selection}
            onSelect=${setSelection} zoom=${zoom} cameraX=${player ? player.cameraX : cameraX} grid=${grid && !play} snap=${snap}
            animate=${animate || play} tileImage=${tileImage} paint=${play ? null : paint} showSeams=${showSeams && !play}
            player=${player || null} onBegin=${() => remember(latest.current)}
            onMove=${(kind, index, x, y) => {
              const key = listOf(kind);
              setLevel((now) => ({ ...now, [key]: now[key].map((item, i) => (i === index ? { ...item, x, y } : item)) }));
            }}
            onDone=${() => { setSaved("saving…"); store(latest.current); }} />
        </div>
        ${!play && html`<div class="lv-strip-row">
          <span class="cap">camera</span>
          <${ScreenStrip} level=${level} layers=${layers} cameraX=${cameraX} onCamera=${setCameraX} />
          <span class="hint mono">${cameraX} px</span>
        </div>`}
        <${KeyHints} keys=${play
          ? [["← →", "run"], ["space", "jump"], ["x", "attack"], ["esc", "back to edit"]]
          : paint
          ? [["drag", "paint"], ["alt-click", "pick a tile"], ["b r f e", "brush, box, fill, erase"], ["ctrl+z", "undo"], ["esc", "stop painting"]]
          : [["drag", "move"], ["← → ↑ ↓", "nudge, shift a tile"], ["del", "remove"], ["ctrl+z", "undo"], ["esc", "deselect"]]} />
      </div>`}
      <div class="lv-side right" aria-label="inspector">
        ${mode === "budget"
          ? html`<${BudgetPanel} budget=${budget} level=${level} onChange=${change} />`
          : play
          ? html`<${PlayPanel} owners=${owners} owner=${owner} onOwner=${setPlayAs} settings=${playing}
              onSettings=${(patch) => setPlaying({ ...playing, ...patch })} found=${findings(level, ownSlots, owner, playing.jump)} frame=${frame} />`
          : selection?.kind === "sprite" && selected
          ? html`<${SpriteInspector} sprite=${selected} slot=${slotOf(selected.animation_id)} slots=${slots}
              onChange=${(patch) => patchItem("sprite", selection.index, patch)} onRemove=${() => removeItem("sprite", selection.index)} />`
          : selection?.kind === "marker" && selected
          ? html`<${MarkerInspector} marker=${selected}
              onChange=${(patch) => patchItem("marker", selection.index, patch)} onRemove=${() => removeItem("marker", selection.index)} />`
          : selectedTiles
          ? html`<${TileInspector} key=${paintIndex} layer=${selectedTiles} level=${level} tilesets=${tilesets} stamp=${stamp}
              marking=${marking} onStamp=${setStamp} onMarking=${setMarking}
              onChange=${(patch) => patchItem("tiles", paintIndex, patch)} onRemove=${() => removeItem("tiles", paintIndex)} />`
          : selectedLayer
          ? html`<${LayerInspector} layer=${selectedLayer} onChange=${(patch) => changeLayer(selectedLayer.id, patch)}
              onMended=${(entryId) => setLayers((now) => now.map((l) => (l.id === selectedLayer.id ? { ...l, image: api.library.imageUrl(entryId) } : l)))} />`
          : html`<${LevelInspector} level=${level} onChange=${change} />`}
      </div>
    </div>
    ${adding && html`<${SlotDrawer} slots=${slots} onPick=${addSprite} onClose=${() => setAdding(false)} />`}
    ${splitting && html`<${LevelSplitDialog} areaId=${areaId} layers=${layers} onClose=${() => setSplitting(false)}
      onPlaced=${() => { setSplitting(false); setFresh((n) => n + 1); }} />`}
    ${exporting && html`<${LevelExportDialog} areaId=${areaId} level=${level} onClose=${() => setExporting(false)}
      onExport=${(state) => { setWritten(null); setLevel((now) => ({ ...now, export: state })); }} />`}
  </div>`;
}
