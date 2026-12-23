// The board shown, kept by the server (docs/spec/sync.md; board sync canvas 2026-11-04, 1B + 2B +
// 3A + 4A): the page's changes go as operations through a SyncedDoc (lib/sync/), a moment after
// the last one; a change made elsewhere lands on the page as one undo step, its things ringed a
// moment (`changed`), with an info toast whose count rises while a burst goes on and whose undo
// takes the burst off. While the server does not answer, the head says so and, after a while, a
// warn toast offers to try now; a change the server refuses is an error toast that rereads the
// board.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { knob } from "../../lib/knobs.js";
import { useBanner } from "../../ui/banner.js";
import type { CloseToast } from "../../ui/banner.js";
import { errorText, t, tn } from "../../lib/i18n.js";
import * as api from "../../lib/api.js";
import { listen } from "../../lib/sync/stream.js";
import { SyncedDoc } from "../../lib/sync/synced_doc.js";
import type { Outside, SyncStatus } from "../../lib/sync/synced_doc.js";
import { BOARD_SHAPE, boardWire } from "./ink_model.js";
import type { BoardDoc } from "./model.js";
import type { BoardList } from "./boards.js";
import type { OnList } from "./board_others.js";

// Changes from elsewhere this close together are one burst: one undo step, one toast.
const BURST_MS = 2000;
// How long the things a change from elsewhere touched stay ringed (the ring fades in
// style.css: bd-changed, 2.2s).
const RING_MS = 2200;
// How long the server may not answer before the warn toast joins the head's word.
const OFFLINE_TOAST_MS = 3000;

export type Saving = SyncStatus;

// What the hook needs of the document: its copy now, setting it, and its undo.
export type DocHooks = {
  docRef: { current: BoardDoc | null };
  setDoc: (doc: BoardDoc) => void;
  remember: () => void;
  topOfPast: () => BoardDoc | undefined;
  undo: () => void;
};

type Burst = { at: number; mark: BoardDoc | undefined; things: Set<string> };

// The ids an outside change touched, items and relations alike: what the toast counts.
const thingsOf = (outside: Outside<BoardDoc>): string[] => [...outside.changed.values()].flatMap((ids) => [...ids]);

// A change from elsewhere: one undo step per burst, the toast's count, and the ring.
function useOutside(boardId: string, hooks: DocHooks) {
  const showBanner = useBanner();
  const burstRef = useRef<Burst | null>(null);
  const [changed, setChanged] = useState<ReadonlySet<string>>(new Set());
  const ringTimer = useRef<ReturnType<typeof setTimeout>>();
  const undoBurst = (mark: BoardDoc | undefined) => () => { if (mark && hooks.topOfPast() === mark) hooks.undo(); };
  const land = (outside: Outside<BoardDoc>) => {
    const burst = burstRef.current;
    const isSameBurst = !!burst && Date.now() - burst.at < BURST_MS && hooks.topOfPast() === burst.mark;
    if (!isSameBurst) hooks.remember();
    const things = new Set([...(isSameBurst && burst ? burst.things : []), ...thingsOf(outside)]);
    burstRef.current = { at: Date.now(), mark: isSameBurst && burst ? burst.mark : hooks.topOfPast(), things };
    hooks.setDoc(outside.after);
    setChanged(new Set(outside.changed.get("items") ?? []));
    clearTimeout(ringTimer.current);
    ringTimer.current = setTimeout(() => setChanged(new Set()), RING_MS);
    showBanner.info(tn(things.size, "{n} thing changed elsewhere", "{n} things changed elsewhere"),
      { key: "board.outside." + boardId, action: { label: t("undo"), onClick: undoBurst(burstRef.current.mark) } });
  };
  useEffect(() => () => clearTimeout(ringTimer.current), []);
  return { changed, land };
}

// The head's word, and the warn toast once the server has not answered a while.
function useOfflineToast(saving: Saving, retryNow: () => void) {
  const showBanner = useBanner();
  useEffect(() => {
    if (saving !== "offline") return undefined;
    let close: CloseToast | null = null;
    const timer = setTimeout(() => {
      close = showBanner.warn(t("could not reach the server to save the board; the changes are kept and sent once it answers"),
        { key: "board.offline", sticky: true, action: { label: t("retry now"), onClick: retryNow } });
    }, OFFLINE_TOAST_MS);
    return () => { clearTimeout(timer); close?.(); };
  }, [saving]);
}

// The board's SyncedDoc: read once, then each change sent a moment after the last.
export function useBoardSync(boardId: string, hooks: DocHooks, doc: BoardDoc | null) {
  const showBanner = useBanner();
  const [saving, setSaving] = useState<Saving>("saved");
  const [failed, setFailed] = useState<string | null>(null);
  const outside = useOutside(boardId, hooks);
  const syncRef = useRef<SyncedDoc<BoardDoc> | null>(null);
  useEffect(() => {
    const sync = new SyncedDoc<BoardDoc>({
      key: "board/" + boardId, shape: BOARD_SHAPE, wire: boardWire(boardId), local: () => hooks.docRef.current,
      onLocal: (next, from) => (from ? outside.land(from) : hooks.setDoc(next)),
      onStatus: setSaving,
      onError: (e) => showBanner.error(e instanceof Error ? e : String(e), { action: { label: t("reload the board"), onClick: () => { sync.reload(); } } }),
    });
    syncRef.current = sync;
    sync.start().then(hooks.setDoc).catch((e) => setFailed(errorText(e)));
    return () => sync.close();
  }, []);
  // The first read failed: asked again (the place shows why meanwhile).
  const retry = (): void => {
    setFailed(null);
    syncRef.current?.start().then(hooks.setDoc).catch((e) => setFailed(errorText(e)));
  };
  useEffect(() => {
    const sync = syncRef.current;
    if (!doc || !sync) return undefined;
    sync.noteChange();
    const timer = setTimeout(() => sync.push(), knob<number>("board", "save_after"));
    return () => clearTimeout(timer);
  }, [doc]);
  const retryNow = () => syncRef.current?.retryNow();
  useOfflineToast(saving, retryNow);
  const flush = (): Promise<void> => syncRef.current?.flush() ?? Promise.resolve();
  return { saving, failed, retry, changed: outside.changed, flush };
}

type ListOptions = {
  list: BoardList | null;
  setList: (list: BoardList) => void;
  onList: OnList;
};

// The board shown, unless another window removed it: then the active one, and a warn toast that
// brings it back.
function useListLanding({ list, setList, onList }: ListOptions) {
  const showBanner = useBanner();
  const listRef = useRef(list);
  listRef.current = list;
  return (next: BoardList) => {
    const shown = listRef.current?.boards.find((b) => b.id === listRef.current?.active);
    if (!shown || next.boards.some((b) => b.id === shown.id)) { setList({ ...next, active: shown?.id ?? next.active }); return; }
    setList(next);
    const other = next.boards.find((b) => b.id === next.active)?.name ?? "";
    showBanner.warn(t("{name} was removed in another window; showing {other}", { name: shown.name, other }),
      { action: { label: t("bring it back"), onClick: () => { onList(api.board.bringBack(shown.id)); } } });
  };
}

// The game's boards as another window changes them (a tab added, renamed, removed): reread when
// told, the board shown kept. A change this page asked for is its own answer's, so while one is
// out what is heard waits for it. Answers `onList` wrapped to count them.
export function useFollowedList(options: ListOptions): OnList {
  const land = useListLanding(options);
  const ownRef = useRef(0);
  const missedRef = useRef(false);
  const reread = () => { api.board.boards().then(land).catch(() => { /* the next change rereads */ }); };
  useEffect(() => listen((event) => {
    if (event.kind !== "list" && event.kind !== "reset") return;
    if (ownRef.current) missedRef.current = true; else reread();
  }), []);
  return (answer, then) => {
    ownRef.current += 1;
    return options.onList(answer, then).finally(() => {
      ownRef.current -= 1;
      if (!ownRef.current && missedRef.current) { missedRef.current = false; reread(); }
    });
  };
}
