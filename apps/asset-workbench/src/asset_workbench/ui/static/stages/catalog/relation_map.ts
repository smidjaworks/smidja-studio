// What the relations tab (relations.tsx) holds while it is worked (TODO canvas 2026-11-20, row R):
// where each card was dragged and who is on the map (the game's prefs), the kinds hidden, the tie
// picked, the form open, the cards selected, the menu open and the tie being removed.

import { useMemo, useState } from "../../vendor/hooks.module.js";
import { toggledIn } from "../../lib/collections.js";
import { usePref } from "../../lib/prefs.js";
import type { Place } from "../../shared/plane.js";
import { NO_CAST, byName, castWith, isMapCast, layoutAll, onTheMap, shownTies, takeWanted } from "./relation_model.js";
import type { MapCast } from "./relation_model.js";
import type { CatalogContext } from "./state.js";

const PLACES = "catalog.relations.places";
const CAST = "catalog.relations.cast";

// A menu open on the map: the kinds at a drop (a tie drawn from one card to another), a tie's,
// a card's; `at` is where on screen.
export type RelationsMenu =
  | { kind: "drop"; from: string; to: string; at: Place }
  | { kind: "tie"; id: string; at: Place }
  | { kind: "card"; id: string; at: Place };

// The form *relate two…* opened, with the ends it starts on.
export type Relating = { from?: string; to?: string };

const isPlaces = (value: unknown): value is Record<string, Place> => !!value && typeof value === "object";

// Where the cards stand and who is on the map: the whole cast laid out, those on the map drawn.
function useCastOnMap(data: CatalogContext["data"]) {
  const [kept, setKept] = usePref<Record<string, Place>>(PLACES, {}, { valid: isPlaces });
  const [cast, setCast] = usePref<MapCast>(CAST, NO_CAST, { valid: isMapCast });
  const everyone = byName(data.characters);
  const places = useMemo(() => layoutAll(everyone.map((c) => c.id), kept), [data.characters, kept]);
  const characters = onTheMap(everyone, data.character_relations, kept, cast);
  const move = (id: string, x: number, y: number) => setKept((was) => ({ ...was, [id]: { x, y } }));
  const put = (ids: string[], isOn: boolean) => setCast((was) => castWith(was, ids, isOn));
  const placeAt = (id: string, place: Place) => { move(id, Math.round(place.x), Math.round(place.y)); put([id], true); };
  return { everyone, characters, places, move, put, placeAt, forgetPlaces: () => setKept({}), hasKept: Object.keys(kept).length > 0 };
}

export function useRelationsMap(data: CatalogContext["data"]) {
  const cast = useCastOnMap(data);
  const [hidden, setHidden] = useState<string[]>([]);
  const [picked, setPicked] = useState<string | null>(takeWanted);
  const [relating, setRelating] = useState<Relating | null>(null);
  const [tidied, setTidied] = useState(0);
  const [selection, setSelection] = useState<ReadonlySet<string>>(new Set());
  const [menu, setMenu] = useState<RelationsMenu | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const toggle = (id: string) => setHidden(toggledIn(hidden, id));
  const tidy = () => { cast.forgetPlaces(); setTidied(tidied + 1); };
  const takeOff = (ids: string[]) => { cast.put(ids, false); setSelection(new Set()); };
  const pick = (id: string | null) => { setPicked(id); setRelating(null); };
  const drawn = new Set(cast.characters.map((c) => c.id));
  // The ties between two on the map (the head counts them), and of those the ones the chips show.
  const onMap = data.character_relations.filter((r) => drawn.has(r.from_id) && drawn.has(r.to_id));
  const relations = shownTies(onMap, hidden);
  return {
    ...cast, tieCount: onMap.length, relations, hidden, toggle, tidy, tidied, takeOff,
    picked, pick, relating, setRelating, selection, setSelection, menu, setMenu, removing, setRemoving,
  };
}

export type RelationsMap = ReturnType<typeof useRelationsMap>;
