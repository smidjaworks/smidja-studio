// The level the editor holds (editor.tsx): read from the server, saved a moment after each change,
// with the steps back and forward. Ctrl+Z steps back through the level's changes, not a layer's,
// which are its background's (saved as that background).

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useAnswer, useDebounced, useInOrder } from "../../lib/hooks.js";
import { indexById } from "../../lib/collections.js";
import { useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import type { Layer, Level, LevelPatch, LevelView, Slot, Sprite } from "./model.js";
import { errorText, t } from "../../lib/i18n.js";

const HISTORY = 100;
// Changes closer together than this are one step back.
const MERGE_MS = 800;

export type SaveState = "saved" | "saving…" | "not saved";
// What the live link last did: the save's `exported` (what was written, or an error).
export type Written = NonNullable<Answer<"saveLevel">["exported"]>;
type History = { past: Level[]; future: Level[]; at: number };

// A placed sprite without the slot the server reads it with.
const plainSprite = (sprite: Sprite): Sprite => {
  const { slot, ...kept } = sprite as Sprite & { slot?: unknown }; // the view's sprites carry their slot
  return kept;
};

// The level as the editor holds it: the sprites without their slots.
const levelOf = (view: LevelView): Level => ({
  ...view.level, props: view.level.props || [], sprites: (view.level.sprites || []).map((sprite) => plainSprite(sprite)),
}) as Level; // the server's level with its sprites made plain

// The slots by id: the catalog's with a sheet, and those placed sprites play.
function slotsById(data: LevelView | null): Map<string, Slot> {
  const known = indexById(data ? data.slots : []);
  for (const sprite of data?.level.sprites ?? []) if (sprite.slot && !known.has(sprite.slot.id)) known.set(sprite.slot.id, sprite.slot);
  return known;
}

// A save, a moment after the last change: the level without what the server fills in.
function useStore(areaId: string, setSaved: (state: SaveState) => void, setWritten: (written: Written) => void) {
  const showBanner = useBanner();
  // One save at a time, in the order made: a slow save cannot land after the one that followed it.
  const inOrder = useInOrder();
  return useDebounced((next: Level) => {
    const { id, area_id, created, updated, ...rest } = next;
    inOrder(() => api.levels.save({ area_id: areaId, ...rest, props: (rest.props || []).map(({ draw, ...kept }) => kept) }))
      .then((answer) => {
        setSaved("saved");
        if (answer.exported) setWritten(answer.exported);
        if (answer.exported && "error" in answer.exported) showBanner.warn(t("not written to Godot: {why}", { why: errorText(answer.exported.error) }));
      })
      .catch((error) => { setSaved("not saved"); showBanner.error(error); });
  }, 500);
}

// The steps back and forward. `remember(before)` keeps a step; with `merge`, changes made in quick
// succession (typing a number) share one. `travel` steps from one list to the other.
function useHistory() {
  const history = useRef<History>({ past: [], future: [], at: 0 });
  const [, setSteps] = useState(0); // redraws the undo buttons
  const remember = (before: Level, merge = false): void => {
    const steps = history.current;
    const now = Date.now();
    if (!(merge && steps.past.length && now - steps.at < MERGE_MS)) {
      steps.past.push(before);
      if (steps.past.length > HISTORY) steps.past.shift();
    }
    steps.at = merge ? now : 0;
    steps.future = [];
    setSteps((count) => count + 1);
  };
  const travel = (from: "past" | "future", to: "past" | "future", current: Level): Level | null => {
    const steps = history.current;
    const next = steps[from].pop();
    if (!next) return null;
    steps[to].push(current);
    steps.at = 0;
    setSteps((count) => count + 1);
    return next;
  };
  return { history, remember, travel };
}

export function useLevelDoc(areaId: string, version: number) {
  const showBanner = useBanner();
  const [fresh, setFresh] = useState(0); // a split placed: read the level again
  const [data] = useAnswer(() => api.levels.level(areaId), [areaId, version, fresh], { onError: (e) => showBanner.error(e) });
  const [level, setLevel] = useState<Level | null>(null);
  const [layers, setLayers] = useState<Layer[]>([]);
  const [saved, setSaved] = useState<SaveState>("saved");
  const [written, setWritten] = useState<Written | null>(null);
  // The level as it is now, for a save after a drag (whose moves only set state).
  const latest = useRef<Level | null>(null);
  latest.current = level;
  useEffect(() => { if (data) { setLevel(levelOf(data)); setLayers(data.layers); } }, [data]);
  const known = slotsById(data);
  const store = useStore(areaId, setSaved, setWritten);
  const { history, remember, travel } = useHistory();
  const keep = (next: Level): void => { setLevel(next); setSaved("saving…"); store(next); };
  const step = (from: "past" | "future", to: "past" | "future"): void => { const next = travel(from, to, latest.current as Level); if (next) keep(next); }; // a step needs a level
  // A change to the level, kept as a step back and saved.
  const change = (patch: LevelPatch): void => { remember(level as Level, true); keep({ ...(level as Level), ...patch }); }; // a change needs a level
  return {
    data, level, setLevel, layers, setLayers, saved, setSaved, written, setWritten, latest, store, history, remember, change,
    undo: () => step("past", "future"), redo: () => step("future", "past"),
    reread: () => setFresh((count) => count + 1),
    slots: data ? data.slots : [], slotOf: (id: string | null): Slot | null => (id ? known.get(id) || null : null),
  };
}

export type LevelDoc = ReturnType<typeof useLevelDoc>;

// A layer's changes, saved as its background a moment later; the layers read again after a
// background changed under them (made, given a picture, restacked), leaving the level as it is.
export function useLayerChanges(areaId: string, doc: LevelDoc) {
  const showBanner = useBanner();
  // Every layer's changes since the last save, merged, so a second layer (or a second field)
  // changed within the moment is saved too, not dropped for the last one.
  const pending = useRef(new Map<string, Partial<Layer>>());
  const flushLayers = useDebounced(() => {
    const patches = [...pending.current];
    pending.current.clear();
    for (const [id, patch] of patches) {
      api.catalog.backgrounds.save({ id, ...patch } as BodyOf<"saveBackground">).catch((error) => showBanner.error(error)); // a layer's patch is its background's fields
    }
  }, 400);
  const changeLayer = (id: string, patch: Partial<Layer>): void => {
    doc.setLayers(doc.layers.map((layer) => (layer.id === id ? { ...layer, ...patch } : layer)));
    pending.current.set(id, { ...pending.current.get(id), ...patch });
    flushLayers();
  };
  const reloadLayers = (): Promise<unknown> => api.levels.level(areaId).then((view) => doc.setLayers(view.layers)).catch((e) => showBanner.error(e));
  return { changeLayer, reloadLayers };
}
