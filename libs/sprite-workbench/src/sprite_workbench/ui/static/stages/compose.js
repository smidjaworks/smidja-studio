"use strict";

// The compose stage: sprites attached to the open set -- a weapon on a hand -- each moving on
// its own frames, and the animation they make together. The points a layer rides are the ones
// edit's anchors tool placed. The server works out where every layer stands on every position
// (compose.py) and the page only draws it, so nothing is encoded until Save; Save writes the
// composed animation and a layers file, beside the plain animation animate makes.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import * as api from "../api.js";
import { useBanner } from "../banner.js";
import { useDebounced, useHistory, useKnobs, useUndoKeys } from "../hooks.js";
import { StageHead } from "../chrome.js";
import { Check, NumberField, Select, Switch, TextField } from "../components.js";
import { Pills } from "./edit/pills.js";
import { DEFAULTS, payload } from "./animate.js";
import { ComposePlayer } from "./compose_player.js";
import { Timeline } from "./compose_timeline.js";
import { Inspector } from "./compose_inspector.js";
import { SourceDrawer, filesOf } from "./compose_sources.js";
import { duplicate, freeId, framesOf, keyed, mapLayer, newLayer, offsetOf, reach, unkeyed, windowed } from "./compose_model.js";

// `Gallery` is the host's tab of pictures for the source drawer: ({picked, onToggle}) with each
// picture as {key, label, src}, src a URL or a File. Without it the drawer has no gallery tab.
export function ComposeStage({ stage, onSaved, Gallery }) {
  const showBanner = useBanner();
  const [data, setData] = useState(null);
  const [doc, setDoc] = useState({ layers: [] });
  const [plan, setPlan] = useState(null);
  const [selected, setSelected] = useState(null);
  const [k, setK] = useState(0);
  const [playing, setPlaying] = useState(false);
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
      showBanner(error, true);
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
      await replan(live.current.knobs);
    } catch (error) {
      showBanner(error, true);
    }
  };
  useEffect(() => { load(); }, [stage.revision]);

  // The layers go to the server a moment after the last change; what comes back is where
  // everything stands now, and the timing is worked out again for it.
  const send = useDebounced(async (layers) => {
    try {
      setData(await api.compose.setLayers(layers));
      await replan(live.current.knobs);
    } catch (error) {
      showBanner(error, true);
      load();
    }
  }, 200);
  const commit = (next, group) => {
    history.record({ doc: live.current.doc }, group);
    setDoc(next);
    send(next.layers);
  };
  const restore = (state) => {
    setDoc(state.doc);
    send(state.doc.layers);
  };
  useUndoKeys(
    () => { const state = history.undo({ doc: live.current.doc }); if (state) restore(state); },
    () => { const state = history.redo({ doc: live.current.doc }); if (state) restore(state); }
  );

  const layout = data && data.plan;
  const order = plan ? plan.animate.order : layout ? layout.base.map((_, p) => p) : [];
  const durations = plan ? plan.animate.effective : [];
  const position = order.length ? order[Math.min(k, order.length - 1)] : 0;
  const base = layout ? layout.base[position] : 0;

  useEffect(() => {
    if (!playing || order.length < 2) return undefined;
    const timer = setTimeout(() => setK((now) => (now + 1) % order.length), Math.max(20, durations[k] || 100));
    return () => clearTimeout(timer);
  }, [playing, k, order, durations]);

  const seek = (p) => {
    setPlaying(false);
    const at = order.indexOf(p);
    setK(at >= 0 ? at : p);
  };
  const step = (delta) => {
    setPlaying(false);
    setK((now) => (now + delta + order.length) % order.length);
  };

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
      const use = source.kind === "set" ? source.use : null;
      if (drawer === "replace" && layer) {
        commit(mapLayer(doc, layer.id, { set: name, start: 0, pin: {}, use: use || undefined }));
      } else {
        const added = newLayer(name, doc.layers, data.base.points, use, source.point);
        commit({ ...doc, layers: [...doc.layers, added] });
        setSelected(added.id);
      }
      setDrawer(null);
    } catch (error) {
      showBanner(error, true);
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

  // Arrows nudge the layer on the frame in view; Del lets it follow the hand again; ctrl+d copies
  // the previous frame's placement.
  useEffect(() => {
    const keys = (event) => {
      if (!layer || !row || /^(INPUT|SELECT|TEXTAREA)$/.test(event.target.tagName)) return;
      const by = event.shiftKey ? 5 : 1;
      const moved = { ArrowLeft: [-by, 0], ArrowRight: [by, 0], ArrowUp: [0, -by], ArrowDown: [0, by] }[event.key];
      if (moved) {
        event.preventDefault();
        const now = offsetOf(row);
        place(layer.id, { dx: now.dx + moved[0], dy: now.dy + moved[1] });
      } else if (event.key === "Delete") clearKey();
      else if (event.key === "d" && (event.ctrlKey || event.metaKey)) { event.preventDefault(); copyPrevious(); }
    };
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  });

  const save = async () => {
    try {
      const saved = await api.compose.save(payload(knobs));
      showBanner(`written to ${saved.output} and ${saved.layers_file}`);
      if (onSaved) onSaved();
    } catch (error) {
      showBanner(error, true);
    }
  };

  if (!data) return html`<div class="stage"><div class="empty">loading…</div></div>`;
  const notes = [...(layout ? layout.notes : []), ...(plan ? plan.animate.notes : [])];
  const set = (name, value) => setKnob(name, value);

  return html`<div class="stage compose">
    <${StageHead} title="compose"
      count=${plan ? `${plan.animate.played} frames · ${plan.animate.total_ms}ms · ${plan.animate.size[0]}×${plan.animate.size[1]} · ${doc.layers.length} ${doc.layers.length === 1 ? "layer" : "layers"}` : `${stage.count} frames`}
      folder=${stage.input}
      actions=${html`<button class="btn tonal" disabled=${!plan || order.length < 2} onClick=${() => setPlaying((p) => !p)}>
          ${playing ? "pause" : "play"}</button>
        <button class="btn filled" disabled=${!plan} onClick=${save}>save composed animation</button>`} />
    <div class="knobs">
      <${Select} label="format" value=${knobs.format} options=${["gif", "apng", "webp"]}
        onChange=${(e) => set("format", e.currentTarget.value)} />
      <${NumberField} label="fps" min="0.1" step="0.5" value=${knobs.fps}
        onInput=${(e) => set("fps", e.currentTarget.value)} />
      <${NumberField} label="loop" title="times to repeat, 0 for forever" min="0" value=${knobs.loop}
        onInput=${(e) => set("loop", e.currentTarget.value)} />
      <${Switch} label="reverse" checked=${knobs.reverse} onChange=${(e) => set("reverse", e.currentTarget.checked)} />
      <${Switch} label="boomerang" checked=${knobs.boomerang} onChange=${(e) => set("boomerang", e.currentTarget.checked)} />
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
          <div class="cl-item base" role="listitem"><span class="cl-name">base</span><span class="count">${data.base.count} frames</span></div>
          ${doc.layers.map((l) => html`<div key=${l.id} role="listitem"
              class=${"cl-item" + (l.id === selected ? " on" : "") + (data.gone.includes(l.id) ? " gone" : "")}>
            <${Check} label="" title="show it" checked=${l.visible}
              onChange=${(e) => commit(mapLayer(doc, l.id, { visible: e.currentTarget.checked }))} />
            <button class="cl-pick" onClick=${() => setSelected(l.id)}>
              ${!data.gone.includes(l.id) && html`<img class="cl-thumb" alt="" draggable="false" src=${api.compose.layerUrl(l.set, l.use ? l.use[0] : 0, stage.revision)} />`}
              <span class="cl-text">
                <span class="cl-name">${l.id}</span>
                <span class="count">${data.gone.includes(l.id) ? "its set is gone" : `${l.set.replace(/^image:/, "")}${l.use ? ` ${l.use[0] + 1}–${l.use[1] + 1}` : ""} · on ${l.to}`}</span>
              </span>
            </button>
          </div>`)}
        </div>
        ${drawer
          ? html`<${SourceDrawer} data=${data} Gallery=${Gallery} replacing=${drawer === "replace"}
              onAdd=${attach} onClose=${() => setDrawer(null)} />`
          : html`<button class="btn tonal" disabled=${doc.layers.length >= 8} onClick=${() => setDrawer("add")}>+ add layer</button>`}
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
          <button class="btn text" title="previous" disabled=${!order.length} onClick=${() => step(-1)}>◀</button>
          <span class="count">${order.length ? k + 1 : 0} / ${order.length}</span>
          <button class="btn text" title="next" disabled=${!order.length} onClick=${() => step(1)}>▶</button>
          <${Pills} value=${tool} options=${[["move", "move"], ["turn", "turn"]]} onPick=${setTool} />
          <${Switch} label="show the point" checked=${points} onChange=${(e) => setPoints(e.currentTarget.checked)} />
        </div>
        <p class="note compose-hint">${layer
          ? "drag to move it on this frame (or turn it, with the turn tool) · arrows nudge, shift 5 px · Del follows the hand again · ctrl+d copies the previous frame"
          : "add a layer, or drop a picture here, to begin"}</p>
        ${notes.length ? html`<div class="notes">${notes.map((n) => html`<p class="note">${n}</p>`)}</div>` : null}
      </div>

      <div class="card compose-inspector">
        ${layer
          ? html`<${Inspector} layer=${layer} data=${data} row=${row} position=${position}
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
        onSeek=${seek} onOrder=${orderAt} v=${stage.revision} />
    </div>`}
  </div>`;
}
