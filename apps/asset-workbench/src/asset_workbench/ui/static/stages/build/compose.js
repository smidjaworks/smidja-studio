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
import { IconStepBack, IconStepForward } from "../../ui/icons.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import * as api from "./api.js";
import { useBanner } from "../../ui/banner.js";
import { useDebounced } from "../../lib/hooks.js";
import { useHistory, useKnobs, usePlayer, useUndoKeys } from "./stage_hooks.js";
import { StageHead } from "./chrome.js";
import { Check, NumberField, Select, Switch, TextField } from "./components.js";
import { Pills } from "./edit/pills.js";
import { DEFAULTS, payload } from "./animate.js";
import { ComposePlayer } from "./compose_player.js";
import { Timeline } from "./compose_timeline.js";
import { Inspector } from "./compose_inspector.js";
import { SourceDrawer, filesOf } from "./compose_sources.js";
import { duplicate, freeId, framesOf, held, isShadow, keyed, mapLayer, newLayer, newShadow, offsetOf, reach, sourceLabel, unkeyed, windowed } from "./compose_model.js";
import { pace } from "./compose_sources.js";
import "./stage_keys.js";
import { useKeymap } from "../../lib/keymap.js";
import { knob } from "../../lib/knobs.js";

import { folderName, plural } from "../../lib/format.js";

const MAX_HOLD_MS = 60000; // compose.py's MAX_HOLD_MS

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
  const remove = () => {
    commit({ ...doc, layers: doc.layers.filter((l) => l.id !== layer.id) });
    setSelected(null);
  };
  const addShadow = () => {
    const added = newShadow(doc.layers);
    commit({ ...doc, layers: [...doc.layers, added] });
    setSelected(added.id);
  };

  // h holds the position in view twice as long, shift+h lets it play as the base does; arrows
  // nudge the layer on the frame in view; Del lets it follow the hand again; ctrl+d copies the
  // previous frame's placement.
  const onLayer = (fn) => (event, key) => (layer && row ? fn(event, key) : false);
  useKeymap("compose", {
    hold: () => (layout ? hold(position, Math.min(MAX_HOLD_MS, msAt(position) * 2)) : false),
    release: () => (layout ? hold(position, null) : false),
    nudge: onLayer((event, key) => {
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
      <div class="card compose-layers">
        <div class="card-label">layers</div>
        <div class="cl-list" role="list">
          <div class="cl-item base" role="listitem"><span class="cl-name">base</span>
            <span class="count">${on ? `${sheet} › ${on} · ${data.base.count}` : `${data.base.count} frames`}</span></div>
          ${doc.layers.map((l) => html`<div key=${l.id} role="listitem"
              class=${"cl-item" + (l.id === selected ? " on" : "") + (data.gone.includes(l.id) ? " gone" : "")}>
            <${Check} label="" title="show it" checked=${l.visible}
              onChange=${(e) => commit(mapLayer(doc, l.id, { visible: e.currentTarget.checked }))} />
            <button class="cl-pick" onClick=${() => setSelected(l.id)}>
              ${isShadow(l)
                ? html`<span class="cl-thumb cl-shadow" aria-hidden="true"></span>`
                : !data.gone.includes(l.id) && html`<img class="cl-thumb" alt="" draggable="false" src=${api.compose.layerUrl(l.set, l.use ? l.use[0] : 0, stage.revision)} />`}
              <span class="cl-text">
                <span class="cl-name">${l.id}</span>
                <span class="count">${data.gone.includes(l.id) ? "its set is gone" : isShadow(l) ? sourceLabel(l.set)
                  : `${sourceLabel(l.set, sheet)}${l.use ? ` ${l.use[0] + 1}–${l.use[1] + 1}` : ""} · on ${l.to}${l.blend && l.blend !== "normal" ? ` · ${l.blend}` : ""}`}</span>
              </span>
            </button>
          </div>`)}
        </div>
        ${drawer
          ? html`<${SourceDrawer} data=${data} sheet=${sheet} Gallery=${Gallery} replacing=${drawer === "replace"}
              onAdd=${attach} onClose=${() => setDrawer(null)} />`
          : html`<div class="cl-add">
              <button class="btn tonal" disabled=${doc.layers.length >= 8} onClick=${() => setDrawer("add")}>+ add layer</button>
              <button class="btn text" disabled=${doc.layers.length >= 8 || doc.layers.some(isShadow)}
                title=${doc.layers.some(isShadow) ? "the base has its shadow" : "a soft shadow drawn under the base's feet, no picture needed"}
                onClick=${addShadow}>+ a shadow under the base</button>
            </div>`}
        <p class="note">A layer rides a point of the base, placed in edit's anchors tool, by its own grip. Drop a picture on the preview to add it.</p>
      </div>

      <div class="card compose-main">
        <div class="card-label">preview · ${knobs.format}${layer ? ` · ${layer.id} selected` : ""}</div>
        <div class=${"cp-drop" + (dropping ? " over" : "")}
          onDragOver=${(e) => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); setDropping(true); } }}
          onDragLeave=${() => setDropping(false)} onDrop=${dropped}>
          <${ComposePlayer} layout=${layout} base=${data.base} layers=${doc.layers} selected=${selected}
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
          ? "drag to move it on this frame (or turn it, with the turn tool) · arrows nudge, shift 5 px · Del follows the hand again · ctrl+d copies the previous frame · h holds this position twice as long, shift+h lets it go"
          : "add a layer, or drop a picture here, to begin · h holds this position twice as long, shift+h lets it go"}</p>
        ${notes.length ? html`<div class="notes">${notes.map((n) => html`<p class="note">${n}</p>`)}</div>` : null}
      </div>

      <div class="card compose-inspector">
        ${layer
          ? html`<${Inspector} layer=${layer} data=${data} sheet=${sheet} row=${row} position=${position}
              scope=${scope} onScope=${setScope} onPatch=${patch} onKey=${(change) => place(layer.id, change)}
              onClearKey=${clearKey} onRemove=${remove} onPin=${pin} onWindow=${window_}
              onReplace=${() => setDrawer("replace")}
              onDuplicate=${() => { const copy = duplicate(layer, doc.layers); commit({ ...doc, layers: [...doc.layers, copy] }); setSelected(copy.id); }}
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
  </div>`;
}
