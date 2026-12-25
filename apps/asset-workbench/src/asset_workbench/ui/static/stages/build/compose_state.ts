// Compose's state, apart from drawing it (compose.tsx): the layers document read from the server,
// changed with undo and sent back a moment after the last change; the plan the knobs time; the
// position played; and the edits a layer takes (its place, its window, its source, its row in the
// stack). The document's arithmetic is compose_model.ts's.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import type { StateUpdater } from "../../vendor/hooks.module.js";
import * as api from "./api.js";
import { useBanner } from "../../ui/banner.js";
import { beforeProjectChange } from "../../lib/api.js";
import { useDebounced, useLatestAsk } from "../../lib/hooks.js";
import { useKnobs } from "./stage_hooks.js";
import { useHistory, useUndoKeys } from "../../lib/history.js";
import { DEFAULT_FPS, usePlayer } from "../../lib/player.js";
import { useKeymap } from "../../lib/keymap.js";
import { knob } from "../../lib/knobs.js";
import { DEFAULTS, payload } from "./animate/animate.js";
import {
  behindBase, composeData, duplicate, freeId, held, isShadow, keyed, mapLayer, nameOf, newLayer, newShadow, offsetOf, reach,
  unkeyed, windowed, BASE,
} from "./compose_model.js";
import type { ComposeData, ComposeDoc, ComposeLayout, Layer, LayerKey, PlanRow } from "./compose_model.js";
import type { LayerSource, PicturePick } from "./compose_sources.js";
import { holdKeys } from "./holds.js";
import type { Holding } from "./holds.js";
import { LAYER_NAME_MAX } from "./edit/model/layout.js";

export const MAX_LAYERS = 8; // compose.py's MAX_LAYERS

// The open set's build stage, as the host hands it to a page.
export type ComposeStageInfo = { input: string; count: number; revision?: string | null };
export type ComposeKnobs = typeof DEFAULTS;
type ComposePlan = Answer<"planCompose">;
type Commit = (next: ComposeDoc, group?: string | null) => void;

// The knobs' plan of the composed animation: asked again whenever the knobs or layers change, and
// only the newest ask's answer drawn.
function usePlan(showBanner: ReturnType<typeof useBanner>) {
  const [plan, setPlan] = useState<ComposePlan | null>(null);
  const latestAsk = useLatestAsk();
  const replan = async (knobs: ComposeKnobs) => {
    const isLatest = latestAsk();
    try {
      const answer = await api.compose.plan(payload(knobs));
      if (isLatest()) setPlan(answer);
    } catch (error) {
      if (!isLatest()) return;
      setPlan(null);
      showBanner.error(error as Error);
    }
  };
  return { plan, replan };
}

// The layers sent a moment after the last change, one send after another. What still waits goes at
// once before the server opens another set (or makes one of this), and on the way out of the page:
// sent after, it would be refused as another set's. What waits is `put` as it was at the change, so
// it names the revision the layers were changed on, whatever the page shows by the time it goes.
function useLayersSend(put: (next: ComposeDoc) => Promise<void>): (next: ComposeDoc) => void {
  const waiting = useRef<(() => Promise<void>) | null>(null);
  const sending = useRef<Promise<void>>(Promise.resolve());
  const flush = (): Promise<void> => {
    const next = waiting.current;
    waiting.current = null;
    if (next) sending.current = sending.current.then(next);
    return sending.current;
  };
  const sendSoon = useDebounced(flush, 200);
  useEffect(() => {
    window.addEventListener("pagehide", flush);
    const stopWaiting = beforeProjectChange(flush);
    return () => {
      window.removeEventListener("pagehide", flush);
      stopWaiting();
      flush();
    };
  }, []);
  return (next) => { waiting.current = () => put(next); sendSoon(); };
}

// The layers document as last read, changed with undo; the layers go to the server a moment after
// the last change, and what comes back is where everything stands now, timed again.
export function useComposeDoc(stage: ComposeStageInfo) {
  const showBanner = useBanner();
  const [data, setData] = useState<ComposeData | null>(null);
  const [doc, setDoc] = useState<ComposeDoc>({ layers: [] });
  const [selected, setSelected] = useState<string | null>(null);
  const live = useRef<{ doc: ComposeDoc; knobs: ComposeKnobs } | null>(null);
  const history = useHistory<{ doc: ComposeDoc }>(stage.revision);
  const { plan, replan } = usePlan(showBanner);
  const { knobs, set: setKnob } = useKnobs(DEFAULTS, replan, { key: "compose.knobs" });
  live.current = { doc, knobs };
  const load = async () => {
    try {
      const state = composeData(await api.compose.state());
      setData(state);
      setDoc(state.document);
      setSelected((now) => (state.document.layers.some((l) => l.id === now) ? now : state.document.layers[0]?.id ?? null));
      if (state.sheet) await replan(live.current!.knobs); // set on every render, before any load
    } catch (error) {
      showBanner.error(error as Error);
    }
  };
  useEffect(() => { load(); }, [stage.revision]);
  const send = useLayersSend(async (next: ComposeDoc) => {
    try {
      setData(composeData(await api.compose.setLayers(next.layers, next.base, next.holds, stage.revision)));
      await replan(live.current!.knobs);
    } catch (error) {
      showBanner.error(error as Error);
      load();
    }
  });
  const commit: Commit = (next, group) => {
    history.record({ doc: live.current!.doc }, group);
    setDoc(next);
    send(next);
  };
  const restore = (state: { doc: ComposeDoc } | undefined) => { if (state) { setDoc(state.doc); send(state.doc); } };
  useUndoKeys(() => restore(history.undo({ doc: live.current!.doc })), () => restore(history.redo({ doc: live.current!.doc })), "compose");
  return { data, doc, plan, knobs, setKnob, commit, selected, setSelected };
}

// The position played: the plan's order at its effective timing (at the view row's `speed`), paused
// at first. `at` is the place in the order, `position` the composed position there, `before` the
// one played before it (the onion skin).
export function usePlayback(plan: ComposePlan | null, layout: ComposeLayout | null, speed = 1) {
  const order = plan ? plan.animate.order : layout ? layout.base.map((_, p) => p) : [];
  const durations = plan ? plan.animate.effective : [];
  const { at, playing, setPlaying, step, goTo } = usePlayer(order.length, (i) => durations[i], { playing: false, speed });
  const place = Math.min(at, order.length - 1);
  const position = order.length ? order[place] : 0;
  const before = order.length ? order[(place - 1 + order.length) % order.length] : 0;
  const seek = (p: number) => {
    const index = order.indexOf(p);
    goTo(index >= 0 ? index : p);
  };
  return { order, at, position, before, isPlaying: playing, setPlaying, seek, seekPlayed: goTo, step };
}

// How long a composed position plays: its hold, else its base frame's milliseconds in the sheet
// animation (or the fps knob's, on a base that is every frame of the sheet).
export function useHolds(doc: ComposeDoc, data: ComposeData, knobs: ComposeKnobs, commit: Commit) {
  const holds = doc.holds || {};
  // Asked only where there is a plan: the hold field, the timeline, and the h key guarded by one.
  const ownMs = (p: number) => (data.base.durations ? data.base.durations[data.plan!.base[p]] : Math.round(1000 / (Number(knobs.fps) || DEFAULT_FPS)));
  const msAt = (p: number) => holds[String(p)] ?? ownMs(p);
  const hold = (p: number, ms: number | null, group?: string) => commit(held(doc, p, ms), group);
  // The position in view, as the shared hold field and keys take it (holds.tsx).
  const holdingAt = (p: number): Holding => ({
    position: p, held: holds[String(p)] ?? null, own: ownMs(p), hold: (ms, typed) => hold(p, ms, typed ? `hold-${p}` : undefined),
  });
  return { holds, msAt, holdingAt };
}

type PlacingOptions = {
  doc: ComposeDoc; data: ComposeData; layer: Layer | null; position: number; scope: string; commit: Commit;
};

// The selected layer changed: patched, keyed on the frames the scope reaches, pinned, windowed.
export function useLayerPlacing({ doc, data, layer, position, scope, commit }: PlacingOptions) {
  const layout = data.plan;
  const base = layout ? layout.base[position] : 0;
  // Placing and ordering are reached only from the player and the timeline, drawn with a plan.
  const planned = () => layout!;
  const stems = data.base.stems;
  const patch = (change: Partial<Layer>) => commit(mapLayer(doc, layer!.id, change), "patch");
  // A change to where the layer stands, on the frames the scope reaches. The three numbers go
  // together, so a key always holds a whole placement.
  const place = (id: string, change: LayerKey) => {
    const target = doc.layers.find((l) => l.id === id)!; // the strip and player name a layer they hold
    const now = (planned().layers[id] || [])[position];
    const whole = "z" in change ? change : { ...offsetOf(now), ...change };
    commit(mapLayer(doc, id, keyed(target, reach(scope, base, stems), whole)), "key");
  };
  const clearKey = () => commit(mapLayer(doc, layer!.id, unkeyed(layer!, reach(scope, base, stems))));
  const orderAt = (p: number, z: LayerKey["z"]) => commit(mapLayer(doc, layer!.id, keyed(layer!, [stems[planned().base[p]]], { z })));
  const pin = (value: string) => patch({ pin: { ...layer!.pin, [String(position)]: value === "hidden" ? null : Number(value) } });
  const copyPrevious = () => {
    const previous = layer && layer.frames[stems[base - 1]];
    if (previous) commit(mapLayer(doc, layer!.id, keyed(layer!, reach(scope, base, stems), previous)));
  };
  const setWindow = (first: number, last: number) => {
    const count = (data.sets.find((s) => s.name === layer!.set) || { count: 1 }).count;
    patch(windowed(layer!, count, first, last));
  };
  return { patch, place, clearKey, orderAt, pin, copyPrevious, setWindow };
}

// Pictures become a set of their own on the server (`image:<name>`), one frame each, so a layer
// from the gallery survives the gallery. A name already taken by another layer's pictures is not reused.
async function keepPictures(data: ComposeData, pictures: PicturePick[]): Promise<string> {
  const taken = data.sets.map((s) => s.name.replace(/^image:/, ""));
  const name = freeId(pictures[0].label.replace(/\.[^.]+$/, ""), taken.map((id) => ({ id })));
  for (const picture of pictures) {
    const blob = typeof picture.src === "string" ? await api.getBlob(picture.src) : picture.src;
    await api.compose.addImage(name, blob);
  }
  return "image:" + name;
}

type StackOptions = {
  doc: ComposeDoc; data: ComposeData; layer: Layer | null; commit: Commit; drawer: string | null;
  setDrawer: (drawer: string | null) => void; selected: string | null; setSelected: (id: string | null) => void;
  solo: string | null; setSolo: StateUpdater<string | null>; setBaseHidden: StateUpdater<boolean>;
};

// The layers added, replaced, copied and taken off.
export function useLayerSources({ doc, data, layer, commit, drawer, setDrawer, selected, setSelected, solo, setSolo }: StackOptions) {
  const showBanner = useBanner();
  const attach = async (source: LayerSource) => {
    try {
      const name = source.kind === "images" ? await keepPictures(data, source.pictures) : source.name;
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
      showBanner.error(error as Error);
    }
  };
  const remove = (id = layer!.id) => {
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
  const duplicateOf = (id: string) => {
    const original = doc.layers.find((l) => l.id === id);
    if (!original || isShadow(original) || doc.layers.length >= MAX_LAYERS) return;
    const { copy, layers } = duplicate(original, doc.layers);
    commit({ ...doc, layers });
    setSelected(copy.id);
  };
  return { attach, remove, addShadow, duplicateOf };
}

// The layers strip (canvas 5B): one stack, the base a row in it. A row renamed, shown or hidden,
// locked, or put elsewhere in the stack.
export function useLayerRows({ doc, commit, setBaseHidden }: StackOptions) {
  const find = (id: string) => doc.layers.find((l) => l.id === id);
  const rename = (id: string, name: string) => {
    const target = find(id);
    const clean = String(name || "").trim().slice(0, LAYER_NAME_MAX);
    if (!target || clean === nameOf(target)) return;
    commit(mapLayer(doc, id, { name: clean && clean !== id ? clean : undefined }));
  };
  const toggle = (id: string) => {
    if (id === BASE) setBaseHidden((was) => !was);
    else {
      const target = find(id);
      if (target) commit(mapLayer(doc, id, { visible: !target.visible }));
    }
  };
  const lock = (id: string) => {
    const target = find(id);
    if (target) commit(mapLayer(doc, id, { lock: !target.lock }));
  };
  const restack = (layers: Layer[]) => commit({ ...doc, layers });
  return { rename, toggle, lock, restack };
}

type KeyOptions = {
  layer: Layer | null; row: PlanRow | null; layout: ComposeLayout | null; position: number; canPlay: boolean;
  holds: ReturnType<typeof useHolds>; placing: ReturnType<typeof useLayerPlacing>;
  onRename: (id: string) => void; onDuplicate: (id: string) => void; onFront: (id: string) => void; onPlay: () => void;
};

// The arrows' nudge, as [dx, dy], by `by` pixels.
const nudgeOf = (key: string, by: number): number[] | undefined =>
  ({ arrowleft: [-by, 0], arrowright: [by, 0], arrowup: [0, -by], arrowdown: [0, by] } as Record<string, number[]>)[key];

// h holds the position in view twice as long, shift+h lets it play as the base does; arrows
// nudge the layer on the frame in view; Del lets it follow the hand again; ctrl+d copies the
// previous frame's placement.
export function useComposeKeys({ layer, row, layout, position, canPlay, holds, placing, onRename, onDuplicate, onFront, onPlay }: KeyOptions) {
  type Handler = (event: KeyboardEvent, key: string) => boolean | void;
  const onLayer = (handler: Handler): Handler => (event, key) => (layer && row ? handler(event, key) : false);
  const onPicked = (handler: (id: string) => void): Handler => (event) => (layer ? (event.preventDefault(), handler(layer.id), true) : false);
  useKeymap("compose", {
    ...holdKeys(layout ? holds.holdingAt(position) : null),
    nudge: onLayer((event, key) => {
      if (layer!.lock) return false; // onLayer runs this only with a layer
      const by = event.shiftKey ? knob("compose", "nudge_shift", 5) : 1;
      const nudge = nudgeOf(key, by);
      if (!nudge) return false;
      event.preventDefault();
      const now = offsetOf(row);
      placing.place(layer!.id, { dx: now.dx + nudge[0], dy: now.dy + nudge[1] });
      return true;
    }),
    clearKey: onLayer(() => placing.clearKey()),
    copyPrevious: onLayer((event) => { event.preventDefault(); placing.copyPrevious(); }),
    renameLayer: onPicked(onRename),
    duplicateLayer: onPicked(onDuplicate),
    toFront: onPicked(onFront),
    play: (event) => (canPlay ? (event.preventDefault(), onPlay(), true) : false),
  });
}
