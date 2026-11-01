"use strict";

// The compose stage: sprites attached to one animation of the open set's saved sheet -- a weapon
// on a hand -- each moving on its own frames, and the animation they make together. The base
// plays the sheet animation's own order and timing; a layer may be another sheet's animation,
// at its own timing too. The points a layer rides are the ones edit's anchors tool placed. The
// server works out where every layer stands on every position (compose.py) and the page only
// draws it, so nothing is encoded until Save; Save writes the composed animation and a layers
// file, beside the sheet animation's own preview.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { IconArrowDown, IconArrowUp, IconCopy, IconEye, IconImage, IconPencil, IconStepBack, IconStepForward, IconTrash } from "../../ui/icons.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import * as api from "./api.js";
import { useBanner } from "../../ui/banner.js";
import { useDebounced } from "../../lib/hooks.js";
import { useHistory, useKnobs, usePlayer, useUndoKeys } from "./stage_hooks.js";
import { StageHead } from "./chrome.js";
import { ContextMenu, findItem } from "../../ui/menus.js";
import { LayersStrip } from "./layers_strip.js";
import { Pills } from "./edit/pills.js";
import { DEFAULTS, payload } from "./animate.js";
import { ComposePlayer } from "./compose_player.js";
import { Timeline } from "./compose_timeline.js";
import { Inspector } from "./compose_inspector.js";
import { SourceDrawer, filesOf } from "./compose_sources.js";
import {
  BASE, behindBase, duplicate, freeId, framesOf, held, isShadow, keyed, mapLayer, moved, nameOf, newLayer, newShadow, offsetOf, reach,
  sourceLabel, toFront, unkeyed, windowed,
} from "./compose_model.js";
import { pace } from "./compose_sources.js";
import "./stage_keys.js";
import { keyOf, useKeymap } from "../../lib/keymap.js";
import { t, tn } from "../../lib/i18n.js";
import { knob } from "../../lib/knobs.js";

import { folderName, plural } from "../../lib/format.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { Select } from "../../ui/select.js";
import { Switch } from "../../ui/toggles.js";

const MAX_HOLD_MS = 60000; // compose.py's MAX_HOLD_MS
const MAX_LAYERS = 8; // compose.py's MAX_LAYERS

// How long the position in view plays, typed: empty plays it as the base does, ×2 doubles it.
// A number is sent once it is one the server takes (10 ms or more), so typing 400 sends no 4.
function HoldField({ position, held: ms, own, onHold }) {
  const [text, setText] = useState(ms == null ? "" : String(ms));
  useEffect(() => setText(ms == null ? "" : String(ms)), [ms, position]);
  const typed = (value) => {
    setText(value);
    const n = Number(value);
    if (value.trim() === "") onHold(null);
    else if (Number.isInteger(n) && n >= 10 && n <= MAX_HOLD_MS) onHold(n);
  };
  return html`<${NumberField} label=${`position ${position + 1} plays`} unit="ms" min="10" max=${MAX_HOLD_MS} step="10"
      stepper=${false} placeholder=${String(own)} value=${text}
      title="hold this position longer in the composed animation only; empty plays it as the base does"
      onInput=${(e) => typed(e.currentTarget.value)} />
    <button type="button" class="btn text small" title="hold it twice as long (h)"
      onClick=${() => onHold(Math.min(MAX_HOLD_MS, (ms ?? own) * 2))}>×2</button>`;
}

// `Gallery` is the host's tab of pictures for the source drawer: ({picked, onToggle}) with each
// picture as {key, label, src}, src a URL or a File. Without it the drawer has no gallery tab.
// `onStep(name)` takes the person to another step ("pack" for the sheet, "animate" for its
// animations); without it the page only says where to go.
export function ComposeStage({ stage, onSaved, Gallery, onStep = null }) {
  const showBanner = useBanner();
  const [data, setData] = useState(null);
  const [doc, setDoc] = useState({ layers: [] });
  const [plan, setPlan] = useState(null);
  const [selected, setSelected] = useState(null);
  const [tool, setTool] = useState("move");
  const [scope, setScope] = useState("this");
  const [points, setPoints] = useState(true);
  const [drawer, setDrawer] = useState(null);
  const [dropping, setDropping] = useState(false);
  // The strip's view: the row shown alone (alt+click an eye), the base hidden in the preview, the
  // strip folded, a row's menu and a name asked for. None of it is saved.
  const [solo, setSolo] = useState(null);
  const [baseHidden, setBaseHidden] = useState(false);
  const [stripOpen, setStripOpen] = useState(true);
  const [menu, setMenu] = useState(null);
  const [nameAsk, setNameAsk] = useState(null);
  const live = useRef(null);
  const history = useHistory(stage.revision);

  const replan = async (next) => {
    try {
      setPlan(await api.compose.plan(payload(next)));
    } catch (error) {
      setPlan(null);
      showBanner.error(error);
    }
  };
  const { knobs, set: setKnob } = useKnobs(DEFAULTS, replan, { key: "compose.knobs" });
  live.current = { doc, knobs };

  const load = async () => {
    try {
      const state = await api.compose.state();
      setData(state);
      setDoc(state.document);
      setSelected((now) => (state.document.layers.some((l) => l.id === now) ? now : state.document.layers[0]?.id ?? null));
      if (state.sheet) await replan(live.current.knobs);
    } catch (error) {
      showBanner.error(error);
    }
  };
  useEffect(() => { load(); }, [stage.revision]);

  // The layers go to the server a moment after the last change; what comes back is where
  // everything stands now, and the timing is worked out again for it.
  const send = useDebounced(async (next) => {
    try {
      setData(await api.compose.setLayers(next.layers, next.base, next.holds));
      await replan(live.current.knobs);
    } catch (error) {
      showBanner.error(error);
      load();
    }
  }, 200);
  const commit = (next, group) => {
    history.record({ doc: live.current.doc }, group);
    setDoc(next);
    send(next);
  };
  const restore = (state) => {
    setDoc(state.doc);
    send(state.doc);
  };
  useUndoKeys(
    () => { const state = history.undo({ doc: live.current.doc }); if (state) restore(state); },
    () => { const state = history.redo({ doc: live.current.doc }); if (state) restore(state); },
    "compose"
  );

  const layout = data && data.plan;
  const order = plan ? plan.animate.order : layout ? layout.base.map((_, p) => p) : [];
  const durations = plan ? plan.animate.effective : [];
  const { at: k, setAt: setK, playing, setPlaying } = usePlayer(order.length, (i) => durations[i], { playing: false });
  const position = order.length ? order[Math.min(k, order.length - 1)] : 0;
  const base = layout ? layout.base[position] : 0;

  const seek = (p) => {
    setPlaying(false);
    const at = order.indexOf(p);
    setK(at >= 0 ? at : p);
  };
  const step = (delta) => {
    setPlaying(false);
    setK((now) => (now + delta + order.length) % order.length);
  };

  // How long a composed position plays: its hold, else its base frame's milliseconds in the
  // sheet animation (or the fps knob's, on a base that is every frame of the sheet).
  const holds = doc.holds || {};
  const ownMs = (p) => (data.base.durations ? data.base.durations[layout.base[p]] : Math.round(1000 / (Number(knobs.fps) || 12)));
  const msAt = (p) => holds[String(p)] ?? ownMs(p);
  const hold = (p, ms, group) => commit(held(doc, p, ms), group);

  const layer = doc.layers.find((l) => l.id === selected) || null;
  const row = layer && layout ? (layout.layers[layer.id] || [])[position] || null : null;
  const stems = data ? data.base.stems : [];

  const patch = (change) => commit(mapLayer(doc, layer.id, change), "patch");
  // A change to where the layer stands, on the frames the scope reaches. The three numbers go
  // together, so a key always holds a whole placement.
  const place = (id, change) => {
    const target = doc.layers.find((l) => l.id === id);
    const now = (layout.layers[id] || [])[position];
    const whole = "z" in change ? change : { ...offsetOf(now), ...change };
    commit(mapLayer(doc, id, keyed(target, reach(scope, base, stems), whole)), "key");
  };
  const clearKey = () => commit(mapLayer(doc, layer.id, unkeyed(layer, reach(scope, base, stems))));
  const orderAt = (p, z) => commit(mapLayer(doc, layer.id, keyed(layer, [stems[layout.base[p]]], { z })));
  const pin = (value) => {
    const pinned = { ...layer.pin, [String(position)]: value === "hidden" ? null : Number(value) };
    patch({ pin: pinned });
  };
  const copyPrevious = () => {
    const previous = layer && layer.frames[stems[base - 1]];
    if (previous) commit(mapLayer(doc, layer.id, keyed(layer, reach(scope, base, stems), previous)));
  };
  // Pictures become a set of their own on the server (`image:<name>`), one frame each, so a layer
  // from the gallery survives the gallery. A name already taken by another layer's pictures is not reused.
  const keep = async (pictures) => {
    const taken = data.sets.map((s) => s.name.replace(/^image:/, ""));
    const name = freeId(pictures[0].label.replace(/\.[^.]+$/, ""), taken.map((id) => ({ id })));
    for (const picture of pictures) {
      const blob = typeof picture.src === "string" ? await (await fetch(picture.src)).blob() : picture.src;
      await api.compose.addImage(name, blob);
    }
    return "image:" + name;
  };
  const attach = async (source) => {
    try {
      const name = source.kind === "images" ? await keep(source.pictures) : source.name;
      const timed = source.kind === "animation" ? { mode: "time" } : {};
      const use = source.kind === "set" ? source.use : null;
      if (drawer === "replace" && layer) {
        commit(mapLayer(doc, layer.id, { set: name, start: 0, pin: {}, use: use || undefined, ...timed }));
      } else {
        if (doc.layers.length >= MAX_LAYERS) return;
        const added = newLayer(name, doc.layers, data.base.points, use, source.point);
        commit({ ...doc, layers: [...doc.layers, added] });
        setSelected(added.id);
      }
      setDrawer(null);
    } catch (error) {
      showBanner.error(error);
    }
  };
  const dropped = (event) => {
    event.preventDefault();
    setDropping(false);
    const pictures = filesOf(event.dataTransfer.files);
    if (pictures.length) attach({ kind: "images", pictures });
  };
  const window_ = (first, last) => {
    const count = (data.sets.find((s) => s.name === layer.set) || { count: 1 }).count;
    patch(windowed(layer, count, first, last));
  };
  const remove = (id = layer.id) => {
    commit({ ...doc, layers: doc.layers.filter((l) => l.id !== id) });
    if (id === selected) setSelected(null);
    if (id === solo) setSolo(null);
  };
  // A shadow starts right under the base.
  const addShadow = () => {
    const added = newShadow(doc.layers);
    commit({ ...doc, layers: behindBase([...doc.layers, added], added.id) });
    setSelected(added.id);
  };
  const duplicateOf = (id) => {
    const original = doc.layers.find((l) => l.id === id);
    if (!original || isShadow(original) || doc.layers.length >= MAX_LAYERS) return;
    const { copy, layers } = duplicate(original, doc.layers);
    commit({ ...doc, layers });
    setSelected(copy.id);
  };

  // ---- the layers strip (canvas 5B): one stack, the base a row in it
  const rename = (id, name) => {
    const target = doc.layers.find((l) => l.id === id);
    const clean = String(name || "").trim().slice(0, 40);
    if (!target || clean === nameOf(target)) return;
    commit(mapLayer(doc, id, { name: clean && clean !== id ? clean : undefined }));
  };
  const toggle = (id) => {
    if (id === BASE) setBaseHidden((was) => !was);
    else {
      const target = doc.layers.find((l) => l.id === id);
      if (target) commit(mapLayer(doc, id, { visible: !target.visible }));
    }
  };
  const lock = (id) => {
    const target = doc.layers.find((l) => l.id === id);
    if (target) commit(mapLayer(doc, id, { lock: !target.lock }));
  };
  const restack = (layers) => commit({ ...doc, layers });

  // h holds the position in view twice as long, shift+h lets it play as the base does; arrows
  // nudge the layer on the frame in view; Del lets it follow the hand again; ctrl+d copies the
  // previous frame's placement.
  const onLayer = (fn) => (event, key) => (layer && row ? fn(event, key) : false);
  const onPicked = (fn) => (event) => (layer ? (event.preventDefault(), fn(layer.id), true) : false);
  useKeymap("compose", {
    hold: () => (layout ? hold(position, Math.min(MAX_HOLD_MS, msAt(position) * 2)) : false),
    release: () => (layout ? hold(position, null) : false),
    nudge: onLayer((event, key) => {
      if (layer.lock) return false;
      const by = event.shiftKey ? knob("compose", "nudge_shift", 5) : 1;
      const moved = { arrowleft: [-by, 0], arrowright: [by, 0], arrowup: [0, -by], arrowdown: [0, by] }[key];
      if (!moved) return false;
      event.preventDefault();
      const now = offsetOf(row);
      place(layer.id, { dx: now.dx + moved[0], dy: now.dy + moved[1] });
      return true;
    }),
    clearKey: onLayer(() => clearKey()),
    copyPrevious: onLayer((event) => { event.preventDefault(); copyPrevious(); }),
    renameLayer: onPicked((id) => setNameAsk({ id, n: Date.now() })),
    duplicateLayer: onPicked(duplicateOf),
    toFront: onPicked((id) => restack(toFront(doc.layers, id))),
  });

  const save = async () => {
    try {
      const saved = await api.compose.save(payload(knobs));
      showBanner.done(`written to ${saved.output} and ${saved.layers_file}`);
      if (onSaved) onSaved();
    } catch (error) {
      showBanner.error(error);
    }
  };

  if (!data) return html`<div class="stage"><${Loading}>reading the set…<//></div>`;
  if (!data.sheet) {
    return html`<div class="stage compose"><${EmptyState} needs title="a scene is made on a sheet"
      action=${onStep && html`<button type="button" class="btn filled" onClick=${() => onStep("pack")}>back to the sheet</button>`}>This
      set has no saved sheet yet. Save the sheet first; the layers then ride one of its animations, with its frames and timing as
      the game gets them.<//></div>`;
  }
  const notes = [...(layout ? layout.notes : []), ...(plan ? plan.animate.notes : [])];
  const set = (name, value) => setKnob(name, value);
  const sheet = folderName(data.sheet).replace(/\.png$/i, "");
  const animations = data.base.animations;
  const on = data.base.animation;
  const chosen = animations.find((a) => a.name === on) || null;
  const heldCount = Object.keys(holds).filter((p) => Number(p) < (layout ? layout.length : 0)).length;
  const heldNote = heldCount ? html` · <span class="compose-held">${plural(heldCount, "position")} held here</span>` : null;

  // The strip's rows, top first: the front layers, the base, the behind ones.
  const gone = (l) => data.gone.includes(l.id);
  const lineOf = (l) => {
    if (gone(l)) return t("its set is gone");
    const opacity = (l.opacity ?? 100) < 100 ? ` · ${Math.round(l.opacity)}%` : "";
    if (isShadow(l)) return t("under the base") + opacity;
    const span = l.use ? ` · ${l.use[0] + 1}–${l.use[1] + 1}` : "";
    const blend = l.blend && l.blend !== "normal" ? ` · ${l.blend}` : "";
    return t("on {point}", { point: l.to }) + span + opacity + blend;
  };
  const thumbOf = (l) => (isShadow(l)
    ? html`<span class="layer-thumb cl-shadow" aria-hidden="true"></span>`
    : !gone(l) && html`<img class="layer-thumb" alt="" draggable="false" src=${api.compose.layerUrl(l.set, l.use ? l.use[0] : 0, stage.revision)} />`);
  const baseRow = {
    id: BASE,
    name: t("base"),
    kind: on ? `${sheet} › ${on} · ${tn(data.base.count, "{n} frame", "{n} frames")}` : tn(data.base.count, "{n} frame", "{n} frames"),
    thumb: html`<img class="layer-thumb" alt="" draggable="false" src=${api.compose.baseThumbUrl(0, 68, stage.revision)} />`,
    visible: !baseHidden,
    renamable: false,
    title: t("the base: a layer above it stands in front, below it behind"),
    className: "base",
  };
  const rows = [
    ...doc.layers.filter((l) => l.order !== "behind").reverse(),
    BASE,
    ...doc.layers.filter((l) => l.order === "behind").reverse(),
  ].map((l) => (l === BASE ? baseRow : {
    id: l.id,
    name: nameOf(l),
    kind: lineOf(l),
    thumb: thumbOf(l),
    visible: l.visible,
    on: l.id === selected,
    locked: !!l.lock,
    title: isShadow(l) ? sourceLabel(l.set) : `${sourceLabel(l.set, sheet)}${l.use ? ` ${l.use[0] + 1}–${l.use[1] + 1}` : ""}`,
    className: gone(l) ? "gone" : "",
  }));
  const full = doc.layers.length >= MAX_LAYERS;
  const shadowed = doc.layers.some(isShadow);
  const menuOf = (m) => {
    const target = doc.layers.find((l) => l.id === m.id);
    if (!target) return { label: t("layer menu"), items: [] };
    const top = rows[0].id === target.id;
    const under = rows[rows.findIndex((r) => r.id === BASE) + 1];
    const icon = (Icon) => html`<${Icon} size="md" />`;
    return {
      label: t("{name} menu", { name: nameOf(target) }),
      head: html`<span>${nameOf(target)}</span>`,
      items: [
        { id: "rename", label: t("rename"), icon: icon(IconPencil), key: keyOf("compose", "renameLayer"), run: () => setNameAsk({ id: target.id, n: Date.now() }) },
        { id: "duplicate", label: t("duplicate"), icon: icon(IconCopy), key: keyOf("compose", "duplicateLayer"),
          disabled: full || isShadow(target), run: () => duplicateOf(target.id) },
        !isShadow(target) && { id: "replace", label: t("replace the picture…"), icon: icon(IconImage),
          run: () => { setSelected(target.id); setDrawer("replace"); } },
        "divider",
        { id: "front", label: t("bring to the front"), icon: icon(IconArrowUp), key: keyOf("compose", "toFront"), disabled: top,
          run: () => restack(toFront(doc.layers, target.id)) },
        { id: "behind", label: t("send behind the base"), icon: icon(IconArrowDown), disabled: !!under && under.id === target.id,
          run: () => restack(behindBase(doc.layers, target.id)) },
        { id: "solo", label: solo === target.id ? t("show all layers") : t("show only this"), icon: icon(IconEye), key: t("alt+click"),
          run: () => setSolo((was) => (was === target.id ? null : target.id)) },
        "divider",
        { id: "remove", label: t("remove"), icon: icon(IconTrash), danger: true, run: () => remove(target.id) },
      ].filter(Boolean),
    };
  };
  const soloName = solo === BASE ? t("base") : solo && nameOf(doc.layers.find((l) => l.id === solo) || { id: solo });

  return html`<div class="stage compose">
    <${StageHead} title="compose"
      count=${plan ? `${plan.animate.played} positions · ${plan.animate.total_ms} ms · ${plan.animate.size[0]}×${plan.animate.size[1]} · ${plural(doc.layers.length, "layer")}` : `${stage.count} frames`}
      folder=${stage.input}
      actions=${html`<button class="btn tonal" disabled=${!plan || order.length < 2} onClick=${() => setPlaying((p) => !p)}>
          ${playing ? "pause" : "play"}</button>
        <button class="btn filled" disabled=${!plan} onClick=${save}>save composed animation</button>`}>
      ${animations.length > 0 && html`<${Select} label=${`on ${sheet} ›`} title="the sheet animation the layers ride"
        value=${on} options=${animations.map((a) => [a.name, a.name, pace(a)])}
        onChange=${(e) => commit({ ...doc, base: e.currentTarget.value })} />`}
    <//>
    <div class="knobs">
      <${Select} label="format" value=${knobs.format} options=${["gif", "apng", "webp"]}
        onChange=${(e) => set("format", e.currentTarget.value)} />
      ${chosen
        ? html`<div class="compose-timing">timing <b>${on}'s own · ${pace(chosen)} · ${chosen.loop ? `plays ${chosen.loop + 1}×` : "loops"}</b>${heldNote}
            ${onStep && html`<button class="btn text small" onClick=${() => onStep("animate")}>change it on the sheet →</button>`}</div>`
        : html`<${NumberField} label="fps" min="0.1" step="0.5" value=${knobs.fps}
            onInput=${(e) => set("fps", e.currentTarget.value)} />
          <${NumberField} label="loop" title="times to repeat, 0 for forever" min="0" value=${knobs.loop}
            onInput=${(e) => set("loop", e.currentTarget.value)} />
          <${Switch} label="reverse" checked=${knobs.reverse} onChange=${(e) => set("reverse", e.currentTarget.checked)} />
          <${Switch} label="boomerang" checked=${knobs.boomerang} onChange=${(e) => set("boomerang", e.currentTarget.checked)} />
          <span class="compose-timing">every frame of ${sheet}, timed here${heldNote}
            ${onStep && html`<button class="btn text small" onClick=${() => onStep("animate")}>make an animation on the sheet →</button>`}</span>`}
      <${NumberField} label="scale" step="0.1" value=${knobs.scale} placeholder="1"
        onInput=${(e) => set("scale", e.currentTarget.value)} />
      <${Select} label="resample" value=${knobs.resample} options=${["nearest", "bilinear", "bicubic"]}
        onChange=${(e) => set("resample", e.currentTarget.value)} />
      <${TextField} label="background" value=${knobs.background}
        onInput=${(e) => set("background", e.currentTarget.value)} />
    </div>
    <div class="compose-body">
      <div class="compose-side">
        <${LayersStrip} className="compose-layers" rows=${rows} solo=${solo} open=${stripOpen} onOpen=${setStripOpen} nameAsk=${nameAsk}
          addLabel=${t("add a layer")} addTitle=${t("add a layer…")} onAdd=${() => !full && setDrawer("add")}
          onPick=${(id) => setSelected(id === BASE ? null : id)} onRename=${rename} onToggle=${toggle} onLock=${lock}
          onSolo=${(id) => setSolo((was) => (was === id ? null : id))}
          onMove=${(from, to) => restack(moved(doc.layers, from, to))}
          onMenu=${(id, at) => id !== BASE && setMenu({ id, at })} onMore=${(id, at) => setMenu({ id, at })}
          lockHint=${t("not moved on the preview")}
          opacity=${layer && {
            value: Math.round(layer.opacity ?? 100),
            title: t("how much of {name} shows, on every frame without a key of its own", { name: nameOf(layer) }),
            onInput: (e) => patch({ opacity: Number(e.currentTarget.value) }),
          }}
          buttons=${html`<button type="button" class="btn tonal small" disabled=${full} onClick=${() => setDrawer("add")}>${t("+ layer")}</button>
            <button type="button" class="btn tonal small" disabled=${full || shadowed}
              title=${shadowed ? t("the base has its shadow") : t("a soft shadow drawn under the base's feet, no picture needed")}
              onClick=${addShadow}>${t("+ shadow")}</button>`} />
        ${stripOpen && html`<p class="note compose-strip-hint">${t("drag a row above or below the base · right-click for more")}</p>`}
        ${drawer && html`<${SourceDrawer} data=${data} sheet=${sheet} Gallery=${Gallery} replacing=${drawer === "replace"}
          onAdd=${attach} onClose=${() => setDrawer(null)} />`}
      </div>

      <div class="card compose-main">
        <div class="card-label">preview · ${knobs.format}${layer ? ` · ${t("{name} selected", { name: nameOf(layer) })}` : ""}
          ${soloName && html` · <span class="compose-solo">${t("showing only {name}", { name: soloName })}</span>
            <button type="button" class="btn text small" onClick=${() => setSolo(null)}>${t("show all")}</button>`}</div>
        <div class=${"cp-drop" + (dropping ? " over" : "")}
          onDragOver=${(e) => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); setDropping(true); } }}
          onDragLeave=${() => setDropping(false)} onDrop=${dropped}>
          <${ComposePlayer} layout=${layout} base=${data.base} layers=${doc.layers} selected=${selected}
            solo=${solo} baseHidden=${baseHidden}
            position=${position} tool=${tool} onPlace=${place} onTurn=${(id, rot) => place(id, { rot })}
            showPoints=${points} resample=${knobs.resample} v=${stage.revision} />
        </div>
        <div class="controls compose-controls">
          <button type="button" class="icon-btn" aria-label="a frame back" title="a frame back" disabled=${!order.length} onClick=${() => step(-1)}><${IconStepBack} size="md" /></button>
          <span class="count">${order.length ? k + 1 : 0} / ${order.length}</span>
          <button type="button" class="icon-btn" aria-label="a frame on" title="a frame on" disabled=${!order.length} onClick=${() => step(1)}><${IconStepForward} size="md" /></button>
          ${layout && html`<${HoldField} position=${position} held=${holds[String(position)] ?? null} own=${ownMs(position)}
            onHold=${(ms) => hold(position, ms, `hold-${position}`)} />`}
          <${Pills} value=${tool} options=${[["move", "move"], ["turn", "turn"]]} onPick=${setTool} />
          <${Switch} label="show the point" checked=${points} onChange=${(e) => setPoints(e.currentTarget.checked)} />
        </div>
        <p class="note compose-hint">${layer
          ? layer.lock
            ? t("{name} is locked: unlock it in the layers to move it here", { name: nameOf(layer) })
            : "drag to move it on this frame (or turn it, with the turn tool) · arrows nudge, shift 5 px · Del follows the hand again · ctrl+d copies the previous frame · h holds this position twice as long, shift+h lets it go"
          : "add a layer, or drop a picture here, to begin · h holds this position twice as long, shift+h lets it go"}</p>
        ${notes.length ? html`<div class="notes">${notes.map((n) => html`<p class="note">${n}</p>`)}</div>` : null}
      </div>

      <div class="card compose-inspector">
        ${layer
          ? html`<${Inspector} layer=${layer} data=${data} sheet=${sheet} row=${row} position=${position}
              scope=${scope} onScope=${setScope} onPatch=${patch} onKey=${(change) => place(layer.id, change)}
              onClearKey=${clearKey} onRemove=${() => remove(layer.id)} onPin=${pin} onWindow=${window_}
              onReplace=${() => setDrawer("replace")}
              onDuplicate=${() => duplicateOf(layer.id)}
              shown=${(() => {
                const at = layer.pin[String(position)];
                const count = framesOf(layer, data.sets.find((s) => s.name === layer.set) || { count: 1 });
                return at === null ? "hidden" : String(at ?? Math.min(position, count - 1));
              })()} />`
          : html`<p class="note">Select a layer to set where it is held and how it moves.</p>`}
      </div>
    </div>
    ${layout && html`<div class="card compose-timeline">
      <div class="card-label">timeline · ${layout.length} positions</div>
      <${Timeline} layout=${layout} base=${data.base} layer=${layer} position=${position}
        ms=${msAt} held=${(p) => String(p) in holds} onSeek=${seek} onOrder=${orderAt} v=${stage.revision} />
    </div>`}
    ${menu && html`<${ContextMenu} at=${menu.at} ...${menuOf(menu)} onClose=${() => setMenu(null)}
      onPick=${(id) => { const item = findItem(menuOf(menu).items, id); if (item) item.run(); }} />`}
  </div>`;
}
