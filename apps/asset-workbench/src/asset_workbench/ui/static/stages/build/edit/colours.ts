// Recolour as the edit stage holds it (the colours tab draws it, panel_colours.tsx): the set's
// colour groups as the server keeps them, what the look in hand does to each group, the group
// picked and the one lit, the looks the game keeps, and the look shown on the canvas as it would
// be (colour_over.ts). Nothing here changes a frame; "on this set" and the new set are colour_acts.ts.

import { useEffect, useMemo, useRef, useState } from "../../../vendor/hooks.module.js";
import * as api from "../../../lib/api.js";
import { useProgress } from "../../../state/progress.js";
import { hexToRgb } from "./pixels.js";
import { isStill, recolourerOf, sorterOf } from "./colour_math.js";
import type { Move, Moves, Recolourer, Sorter, Table } from "./colour_math.js";
import { overOf } from "./colour_over.js";
import type { EditorState } from "./editor_state.js";
import { t } from "../../../lib/i18n.js";

export type Look = Schema<"KeptLook">;

type Held = ReturnType<typeof useHeld>;

function useHeld() {
  // undefined until the server has answered; null when the groups were never found.
  const [table, setTable] = useState<Table | null | undefined>(undefined);
  const [moves, setMoves] = useState<Moves>({});
  const [picked, setPicked] = useState<string | null>(null);
  const [lit, setLit] = useState<string | null>(null);
  const [isPreviewing, setPreviewing] = useState(true);
  // The hold key is down: the frame shows as it is.
  const [isBefore, setBefore] = useState(false);
  const [isFinding, setFinding] = useState(false);
  const [looks, setLooks] = useState<Look[]>([]);
  // The look whose moves these are, until one is changed.
  const [worn, setWorn] = useState<string | null>(null);
  return {
    table, setTable, moves, setMoves, picked, setPicked, lit, setLit, isPreviewing, setPreviewing, isBefore, setBefore,
    isFinding, setFinding, looks, setLooks, worn, setWorn,
  };
}

export type Colours = Omit<Held, "setTable" | "setMoves" | "setFinding" | "setWorn" | "setPicked" | "setLit"> & {
  // What the moves do to a colour; null when they move nothing.
  paint: Recolourer | null;
  // Changes with what is laid over the canvas.
  stamp: string;
  // The moves that change something, as a look carries them.
  moved: Moves;
  find: () => Promise<Table | null>;
  change: (table: Table) => Promise<Table | null>;
  pick: (id: string | null) => void;
  light: (id: string | null) => void;
  move: (id: string, patch: Partial<Move>) => void;
  rest: (id?: string) => void;
  wear: (look: Look) => void;
  keepLook: (name: string) => Promise<void>;
  forgetLook: (name: string) => Promise<void>;
  groupOf: (hex: string) => string | null;
};

// The moves that change something.
export function movedOf(moves: Moves): Moves {
  return Object.fromEntries(Object.entries(moves).filter(([, move]) => !isStill(move)));
}

// A move with `patch` laid on it; a target taken away takes `flat` with it.
function patched(was: Move | undefined, patch: Partial<Move>): Move {
  const next: Move = { ...was, ...patch };
  if (next.target == null) {
    delete next.target;
    delete next.flat;
  }
  return next;
}

// What is laid over the canvas, written where the canvas reads it; its stamp.
function useOver(s: EditorState, held: Held, sorter: Sorter | null, paint: Recolourer | null): string {
  const { table, lit, isPreviewing, isBefore } = held;
  const place = table && lit ? table.groups.findIndex((group) => group.id === lit) : -1;
  const shown = isPreviewing && !isBefore ? paint : null;
  const over = useMemo(
    () => (sorter && (shown || place >= 0) ? overOf(shown, place >= 0 ? { sorter, place } : null) : null),
    [sorter, shown, place],
  );
  const count = useRef(0);
  if (s.over.current !== over) count.current++;
  s.over.current = over;
  return String(count.current);
}

type Acts = Pick<Colours, "find" | "change" | "keepLook" | "forgetLook">;

// What asks the server: the groups found again or kept as changed, a look kept or forgotten.
function useServerActs(s: EditorState, held: Held, keepWork: () => Promise<void>): Acts {
  const track = useProgress();
  const failed = (error: unknown): null => {
    s.showBanner.error(error as Error); // what an api call throws
    return null;
  };
  const landed = (table: Table | null): Table | null => {
    held.setTable(table);
    held.setMoves((was) => Object.fromEntries(Object.entries(was).filter(([id]) => table?.groups.some((group) => group.id === id))));
    return table;
  };
  return {
    // The hand work is kept first: the server reads the frames with it laid on.
    find: () => {
      held.setFinding(true);
      return keepWork()
        .then(() => track(t("finding the colours"), (id: string) => api.recolour.find(id), { stage: "edit" }))
        .then((found: Answer<"findColourGroups">) => ("table" in found ? landed(found.table) : null))
        .catch(failed)
        .finally(() => held.setFinding(false));
    },
    change: (table) => api.recolour.keep(table).then((kept) => landed(kept.table)).catch(failed),
    keepLook: (name) => api.recolour
      .keepLook({ name, groups: movedOf(held.moves), table: held.table! }) // offered only with groups
      .then((kept) => {
        held.setLooks(kept.looks);
        held.setWorn(kept.look.name);
        s.showBanner.done(t("kept the look {name}", { name: kept.look.name }));
      }).catch(failed).then(() => undefined),
    forgetLook: (name) => api.recolour.forgetLook(name).then((left) => held.setLooks(left.looks)).catch(failed).then(() => undefined),
  };
}

export function useColours(s: EditorState, keepWork: () => Promise<void>): Colours {
  const held = useHeld();
  const { table, moves } = held;
  useEffect(() => {
    api.recolour.groups().then((kept) => held.setTable(kept.table)).catch((error: Error) => s.showBanner.error(error));
    api.recolour.looks().then((kept) => held.setLooks(kept.looks)).catch(() => {}); // the tab says so when it has none
  }, []);
  const sorter = useMemo(() => (table ? sorterOf(table) : null), [table]);
  const paint = useMemo(() => (table && sorter ? recolourerOf(table, moves, sorter) : null), [table, moves, sorter]);
  const stamp = useOver(s, held, sorter, paint);
  return {
    ...held, paint, stamp, moved: movedOf(moves), ...useServerActs(s, held, keepWork),
    pick: held.setPicked,
    light: held.setLit,
    move: (id, patch) => {
      held.setMoves((was) => ({ ...was, [id]: patched(was[id], patch) }));
      held.setWorn(null);
    },
    rest: (id) => {
      held.setMoves((was) => (id ? Object.fromEntries(Object.entries(was).filter(([each]) => each !== id)) : {}));
      held.setWorn(null);
    },
    // A look moves by its own groups, so they come with it.
    wear: (look) => {
      held.setTable(look.table);
      held.setMoves(look.groups);
      held.setWorn(look.name);
      held.setPreviewing(true);
    },
    groupOf: (hex) => {
      const place = sorter ? sorter(...hexToRgb(hex)) : -1;
      return place < 0 || !table ? null : table.groups[place].id;
    },
  };
}
