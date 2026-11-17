// The sets on the sheet (canvas C2): other frame sets, or one picture each (M3), joining the open
// set's frames, each bringing an animation named in its row; the open set's own animation name;
// where its frames sit among theirs (O1); and each set's frames in the order dragged on the sheet
// preview (F2a). They are kept with the sheet, not with the knobs, which every set shares: the
// layout reads them through `joining`, and `relayout` asks for it again after each change. The
// sets the saved sheet carries come back with it, so a sheet saved again keeps what it holds.

import { useEffect, useState } from "../../../vendor/hooks.module.js";
import type { RefObject } from "preact";
import { useBanner } from "../../../ui/banner.js";
import { moved } from "../../../lib/collections.js";
import { useFileDrop } from "../../../lib/hooks.js";
import * as api from "../api.js";
import { keepFile } from "./pack_picture.js";
import { A_PICTURE } from "./pack_model.js";
import type { Joining, JoinedRow } from "./pack_model.js";
import { t } from "../../../lib/i18n.js";

// The open set's place among the rows.
export const OWN = { own: true } as const;
export type SetRow = JoinedRow | typeof OWN;
type Offered = { name: string; count: number };
type Kept = { picture: string };
type SavedSets = {
  own: string; own_animation: string | null; own_at: number; own_order?: string[]; own_left_out?: string[];
  joined: (JoinedRow & { order?: string[]; left_out?: string[] })[]; offered: Offered[];
};

type SetsState = {
  joined: JoinedRow[]; setJoined: (rows: JoinedRow[]) => void; setOwn: (name: string) => void; setOwnAt: (at: number) => void;
};

// The sets the saved sheet carries, read once (and the sets that may join, after every save).
function useSavedSets(joining: RefObject<Joining>, relayout: () => void, saves: number, state: SetsState) {
  const [offered, setOffered] = useState<Offered[] | null>(null); // the sets that may join, null until read
  useEffect(() => {
    api.pack.sets()
      .then((data: SavedSets) => {
        setOffered(data.offered);
        if (saves !== 0) return;
        const differs = takeSaved(joining, data);
        const now = joining.current!; // takeSaved just set it
        state.setJoined(now.joined);
        state.setOwn(now.own);
        state.setOwnAt(now.ownAt);
        if (differs) relayout();
      })
      .catch(() => setOffered([]));
  }, [saves]);
  return offered;
}

// Pictures dropped on the sets card: each kept by the server, then added as a row; the first
// that fails stops the rest.
function usePictureDrop(addPicture: (kept: Kept) => void) {
  const showBanner = useBanner();
  return useFileDrop(async (files: File[]) => {
    for (const file of files) {
      try {
        addPicture(await keepFile(file));
      } catch (error) {
        showBanner.error(error as Error);
        return;
      }
    }
  });
}

export function useSheetSets(joining: RefObject<Joining>, relayout: () => void, saves: number) {
  const showBanner = useBanner();
  const [joined, setJoined] = useState<JoinedRow[]>([]);
  const [own, setOwn] = useState("");
  const [ownAt, setOwnAt] = useState(0);
  const [pickingPicture, setPickingPicture] = useState(false);
  const offered = useSavedSets(joining, relayout, saves, { joined, setJoined, setOwn, setOwnAt });
  const now = () => joining.current!; // set on the page's first render
  // A set taken off before the open one moves it up a place; the open set never sits past the last.
  const change = (rows: JoinedRow[], name = now().own, at = Math.min(now().ownAt, rows.length)) => {
    joining.current = { ...now(), joined: rows, own: name, ownAt: at };
    setJoined(rows);
    setOwn(name);
    setOwnAt(at);
    relayout();
  };
  // A picture the server kept goes on the sheet as a row of its own, after the others.
  const addPicture = (kept: Kept) => {
    const rows = now().joined;
    if (rows.some((r) => r.picture === kept.picture)) {
      showBanner.error(t("{name}.png is on this sheet already", { name: kept.picture }));
      return;
    }
    change([...rows, { set: `picture:${kept.picture}`, picture: kept.picture, animation: "", count: 1 }]);
  };
  const [dropOver, drop] = usePictureDrop(addPicture);
  // The rows in the sheet's order, the open set's among them; dragged, the sheet packs in the new order.
  const rows: SetRow[] = [...joined.slice(0, ownAt), OWN, ...joined.slice(ownAt)];
  return {
    joined, own, ownAt, offered, rows, change, addPicture, dropOver, drop, pickingPicture, setPickingPicture,
    available: (offered || []).filter((o) => !joined.some((row) => row.set === o.name)),
    ...rowActions({ joining, relayout, now, change, offered, rows, setPickingPicture }),
  };
}

type RowAsk = {
  joining: RefObject<Joining>; relayout: () => void; now: () => Joining; offered: Offered[] | null; rows: SetRow[];
  change: (rows: JoinedRow[], name?: string, at?: number) => void; setPickingPicture: (on: boolean) => void;
};

// What the sets card does to the rows: a set's frames reordered, a set added, taken off, moved.
function rowActions({ joining, relayout, now, change, offered, rows, setPickingPicture }: RowAsk) {
  return {
    // A set's frames in the order dragged on the sheet (F2a); none given puts every set back in its
    // files' order. The layout it brings back redraws the page.
    changeOrder: (order: Record<string, string[]>) => {
      joining.current = { ...now(), order };
      relayout();
    },
    // A frame taken off the sheet (it stays in its set); none given brings every one back.
    leaveOut: (set: string | null, file?: string) => {
      const leftOut = now().leftOut;
      const next = set === null || file === undefined ? {} : { ...leftOut, [set]: [...(leftOut[set] || []), file] };
      joining.current = { ...now(), leftOut: next };
      relayout();
    },
    add: (name: string) => {
      if (name === A_PICTURE) { setPickingPicture(true); return; }
      const found = (offered || []).find((o) => o.name === name);
      if (found) change([...now().joined, { set: name, animation: "", count: found.count }]);
    },
    takeOff: (name: string) => {
      const list = now().joined;
      const gone = list.findIndex((r) => r.set === name);
      const at = now().ownAt;
      change(list.filter((r) => r.set !== name), now().own, gone >= 0 && gone < at ? at - 1 : at);
    },
    move: (from: number, to: number) => {
      const next = moved(rows, from, to);
      change(next.filter((r): r is JoinedRow => r !== OWN), now().own, next.indexOf(OWN));
    },
  };
}

// The sets the saved sheet carries, put in `joining`; true when the layout must be asked again
// with them (some joined, or a set's frames in an order of their own).
function takeSaved(joining: RefObject<Joining>, data: SavedSets): boolean {
  const counts = new Map(data.offered.map((o) => [o.name, o.count]));
  // The order the saved sheet has each set's frames in, when it is not the files' own.
  const pairs: [string, string[]][] = [[data.own, data.own_order || []], ...data.joined.map((row): [string, string[]] => [row.set, row.order || []])];
  const order = Object.fromEntries(pairs.filter(([, files]) => files.length));
  const offPairs: [string, string[]][] = [[data.own, data.own_left_out || []], ...data.joined.map((row): [string, string[]] => [row.set, row.left_out || []])];
  const leftOut = Object.fromEntries(offPairs.filter(([, files]) => files.length));
  joining.current = {
    joined: data.joined.map((row) => ({ set: row.set, picture: row.picture, animation: row.animation,
      count: row.picture ? 1 : counts.get(row.set) ?? row.count })),
    own: data.own_animation || "",
    ownAt: data.own_at || 0,
    order,
    leftOut,
  };
  return data.joined.length > 0 || Object.keys(order).length > 0 || Object.keys(leftOut).length > 0;
}
