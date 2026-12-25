// The colour work in hand, wherever it is done (edit's colours tab on the open set, the recolour
// dialog on one picture): the colour groups, what the look in hand does to each group, the group
// picked and the one lit, and the looks the game keeps. Where the groups and the looks are kept is
// the place's (`ColourSource`); colour_panel.tsx draws the work. Nothing here changes a pixel.

import { useEffect, useMemo, useState } from "../vendor/hooks.module.js";
import { hexToRgb, isStill, recolourerOf, sorterOf } from "./colour_math.js";
import type { Move, Moves, Recolourer, Sorter, Table } from "./colour_math.js";

export type Look = Schema<"KeptLook">;
// A look as it is kept: its name, the moves that change something and the groups they are of.
export type LookAsk = { name: string; groups: Moves; table: Table };

// Where a place keeps the work: the groups as last kept (null: never found), found again or kept
// as changed (null: it failed, and the place has said so), and the game's looks.
export type ColourSource = {
  groups: () => Promise<Table | null>;
  find: () => Promise<Table | null>;
  change: (table: Table) => Promise<Table | null>;
  looks: () => Promise<Look[]>;
  keepLook: (look: LookAsk) => Promise<{ look: Look; looks: Look[] } | null>;
  forgetLook: (name: string) => Promise<Look[] | null>;
  failed: (error: unknown) => void;
};

// The groups and what each moves to, as they stood at one time.
export type ColourState = { table: Table | null | undefined; moves: Moves };

type Held = ReturnType<typeof useHeld>;

function useHeld() {
  // undefined until the place has answered; null when the groups were never found.
  const [table, setTable] = useState<Table | null | undefined>(undefined);
  const [moves, setMoves] = useState<Moves>({});
  const [picked, setPicked] = useState<string | null>(null);
  const [lit, setLit] = useState<string | null>(null);
  const [isPreviewing, setPreviewing] = useState(true);
  // The hold key is down: the picture shows as it is.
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

export type ColourWork = Omit<Held, "setTable" | "setMoves" | "setFinding" | "setWorn" | "setPicked" | "setLit" | "setLooks"> & {
  // What sorts a colour into its group; null without groups.
  sorter: Sorter | null;
  // What the moves do to a colour; null when they move nothing.
  paint: Recolourer | null;
  // The moves that change something, as a look carries them.
  moved: Moves;
  find: () => Promise<Table | null>;
  change: (table: Table) => Promise<Table | null>;
  pick: (id: string | null) => void;
  light: (id: string | null) => void;
  move: (id: string, patch: Partial<Move>) => void;
  rest: (id?: string) => void;
  wear: (look: Look) => void;
  // The work as it was at some time before (colour_undo.ts); the place is not asked to keep it.
  putBack: (was: ColourState) => void;
  // Answers the look's name as it was kept, or null when it was not.
  keepLook: (name: string) => Promise<string | null>;
  forgetLook: (name: string) => Promise<void>;
  groupOf: (hex: string) => string | null;
};

// The moves that change something.
function movedOf(moves: Moves): Moves {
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

type Acts = Pick<ColourWork, "find" | "change" | "keepLook" | "forgetLook">;

// What asks the place: the groups found again or kept as changed, a look kept or forgotten.
function useSourceActs(source: ColourSource, held: Held): Acts {
  const failed = (error: unknown): null => {
    source.failed(error);
    return null;
  };
  // The moves of a group the new table no longer has go with it; with none gone they are the same.
  const landed = (table: Table | null): Table | null => {
    if (!table) return null;
    held.setTable(table);
    held.setMoves((was) => {
      const left = Object.entries(was).filter(([id]) => table.groups.some((group) => group.id === id));
      return left.length === Object.keys(was).length ? was : Object.fromEntries(left);
    });
    return table;
  };
  return {
    find: () => {
      held.setFinding(true);
      return source.find().then(landed).catch(failed).finally(() => held.setFinding(false));
    },
    change: (table) => source.change(table).then(landed).catch(failed),
    keepLook: (name) => source
      .keepLook({ name, groups: movedOf(held.moves), table: held.table! }) // offered only with groups
      .then((kept) => {
        if (!kept) return null;
        held.setLooks(kept.looks);
        held.setWorn(kept.look.name);
        return kept.look.name;
      }).catch(failed),
    forgetLook: (name) => source.forgetLook(name)
      .then((left) => { if (left) { held.setLooks(left); held.setWorn(null); } }).catch(failed).then(() => undefined),
  };
}

// The work on `source`'s groups; `keys` (a picture's id, say) reads them again when they change.
export function useColourWork(source: ColourSource, keys: ReadonlyArray<unknown> = []): ColourWork {
  const held = useHeld();
  const { table, moves } = held;
  useEffect(() => {
    source.groups().then((kept) => held.setTable(kept)).catch(source.failed);
    source.looks().then(held.setLooks).catch(() => {}); // the panel says so when it has none
  }, keys);
  const sorter = useMemo(() => (table ? sorterOf(table) : null), [table]);
  const paint = useMemo(() => (table && sorter ? recolourerOf(table, moves, sorter) : null), [table, moves, sorter]);
  return {
    ...held, sorter, paint, moved: movedOf(moves), ...useSourceActs(source, held),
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
    putBack: (was) => { held.setTable(was.table); held.setMoves(was.moves); held.setWorn(null); },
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
