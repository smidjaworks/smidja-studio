// The level the editor holds (editor.tsx): read from the server, saved a moment after each change,
// with the steps back and forward. Ctrl+Z steps back through the level's changes, not a layer's,
// which are its background's (saved as that background).

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useAnswer, useLatestAsk } from "../../lib/hooks.js";
import { useSendSoon, whenLeftSent } from "../../lib/send_soon.js";
import { createHistory } from "../../lib/history.js";
import { indexById } from "../../lib/collections.js";
import { goneOr, useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import type { Layer, Level, LevelPatch, LevelView, Slot, Sprite } from "./model.js";
import { errorText, t } from "../../lib/i18n.js";

const HISTORY = 100;
// Changes closer together than this are one step back.
const MERGE_MS = 800;

export type SaveState = "saved" | "saving…" | "not saved";
// What the live link last did: the save's `exported` (what was written, or an error).
type Written = NonNullable<Answer<"saveLevel">["exported"]>;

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

// A save, a moment after the last change (at once on the way out): the level without what the
// server fills in.
function useStore(areaId: string, setSaved: (state: SaveState) => void, setWritten: (written: Written) => void) {
  const showBanner = useBanner();
  // Only the last change's save says how it stands: an earlier one answers while that one waits.
  const begin = useLatestAsk();
  const sendSoon = useSendSoon(500);
  const send = (next: Level, isLatest: () => boolean, leaving: api.Leaving): Promise<unknown> => {
    const { id, area_id, created, updated, ...rest } = next;
    return api.levels.save({ area_id: areaId, ...rest, props: (rest.props || []).map(({ draw, ...kept }) => kept) }, leaving)
      .then((answer) => {
        if (isLatest()) setSaved("saved");
        if (answer.exported) setWritten(answer.exported);
        if (answer.exported && "error" in answer.exported) showBanner.warn(t("not written to Godot: {why}", { why: errorText(answer.exported.error) }));
      })
      .catch((error) => { if (isLatest()) setSaved("not saved"); showBanner.error(error); });
  };
  return (next: Level): void => {
    setSaved("saving…");
    const isLatest = begin();
    sendSoon((leaving) => send(next, isLatest, leaving));
  };
}

// The steps back and forward (lib/history.ts). `remember(before)` keeps a step; with `merge`,
// changes made in quick succession (typing a number) share one. `travel` steps back or forward.
function useLevelHistory() {
  const [history] = useState(() => createHistory<Level>({ limit: HISTORY, mergeMs: MERGE_MS }));
  const [, setSteps] = useState(0); // redraws the undo buttons
  const remember = (before: Level, merge = false): void => {
    history.record(before, merge ? "change" : null);
    setSteps((count) => count + 1);
  };
  const travel = (move: (present: Level) => Level | undefined, current: Level): Level | null => {
    const next = move(current);
    if (!next) return null;
    setSteps((count) => count + 1);
    return next;
  };
  return { history, remember, travel };
}

export function useLevelDoc(areaId: string, version: number, onBack: () => void) {
  const showBanner = useBanner();
  const [fresh, setFresh] = useState(0); // a split placed: read the level again
  const asked = useAnswer(() => whenLeftSent().then(() => api.levels.level(areaId)), [areaId, version, fresh], goneOr(showBanner, onBack));
  const data = asked.answer;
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
  const { history, remember, travel } = useLevelHistory();
  const keep = (next: Level): void => { latest.current = next; setLevel(next); store(next); };
  const step = (move: (present: Level) => Level | undefined): void => { const next = travel(move, latest.current as Level); if (next) keep(next); }; // a step needs a level
  // A change to the level as it is now (an answer that comes late builds on what came before it),
  // kept as a step back and saved.
  // Quick ones share a step; `isOwnStep` keeps one apart (each thing added is undone by itself).
  const change = (patch: LevelPatch, isOwnStep = false): void => {
    const now = latest.current as Level; // a change needs a level
    remember(now, !isOwnStep);
    keep({ ...now, ...patch });
  };
  return {
    data, problem: asked.error, retry: asked.reload, level, setLevel, layers, setLayers, saved, written, setWritten, latest, store, remember, change,
    canUndo: history.canUndo, canRedo: history.canRedo, undo: () => step(history.undo), redo: () => step(history.redo),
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
  const sendSoon = useSendSoon(400);
  const sendLayers = (leaving: api.Leaving): Promise<unknown> => {
    const patches = [...pending.current];
    pending.current.clear();
    return Promise.all(patches.map(([id, patch]) =>
      api.catalog.backgrounds.save({ id, ...patch } as BodyOf<"saveBackground">, leaving).catch((error) => showBanner.error(error)))); // a layer's patch is its background's fields
  };
  const changeLayer = (id: string, patch: Partial<Layer>): void => {
    doc.setLayers(doc.layers.map((layer) => (layer.id === id ? { ...layer, ...patch } : layer)));
    pending.current.set(id, { ...pending.current.get(id), ...patch });
    sendSoon(sendLayers);
  };
  const reloadLayers = (): Promise<unknown> => api.levels.level(areaId).then((view) => doc.setLayers(view.layers)).catch((e) => showBanner.error(e));
  return { changeLayer, reloadLayers };
}
