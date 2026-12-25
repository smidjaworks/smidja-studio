// The board place's document and what is selected on it (board.tsx). The board is the server's
// (board_sync.ts sends the page's changes as operations and lands changes made elsewhere); undo
// and redo go back through the changes since it was opened, a change from elsewhere one step.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { createHistory } from "../../lib/history.js";
import { t } from "../../lib/i18n.js";
import { diffOps } from "../../lib/sync/ops.js";
import type { BoardDoc, ChangeOptions, EdgePatch, ItemPatch } from "./model.js";
import { patched, patchedEdge } from "./board_model.js";
import { useBoardSync } from "./board_sync.js";
import { BOARD_SHAPE, changeBoard, readBoard } from "./ink_model.js";

const HISTORY = 100;
// Changes of one key closer together than this are one step back: a name typed, a slow picker's drag.
const MERGE_MS = 1500;

export type { Saving } from "./board_sync.js";

// The steps back and forward, each the board as it was (lib/history.ts).
function useBoardHistory(docRef: { current: BoardDoc | null }, setDoc: (doc: BoardDoc) => void, onStep: () => void) {
  const [history] = useState(() => createHistory<BoardDoc>({ limit: HISTORY, mergeMs: MERGE_MS }));
  const remember = (key: string | null = null) => { if (docRef.current) history.record(docRef.current, key); };
  const step = (move: (present: BoardDoc) => BoardDoc | undefined) => {
    const present = docRef.current;
    const back = present && move(present);
    if (!back) return;
    setDoc(back);
    onStep();
  };
  return {
    remember, topOfPast: () => history.peek(),
    undo: () => step(history.undo), redo: () => step(history.redo),
  };
}

// The board read, kept, and changed: `change(fn)` is one step of undo unless `history: false`.
// `onStep` hears an undo or a redo (what was being written stops).
export function useBoardDoc(boardId: string, onStep: () => void) {
  const [doc, setDocState] = useState<BoardDoc | null>(null);
  const docRef = useRef<BoardDoc | null>(null);
  docRef.current = doc;
  const isAliveRef = useRef(true);
  const [game] = useState(api.addressGame);
  // The ref follows at once, not at the next render: the sync reads it straight after an outside
  // change lands, and a copy from before it would send that change taken back.
  const setDoc = (next: BoardDoc | ((was: BoardDoc | null) => BoardDoc | null)) => {
    const value = typeof next === "function" ? next(docRef.current) : next;
    docRef.current = value;
    setDocState(value);
  };
  const history = useBoardHistory(docRef, setDoc, onStep);
  const sync = useBoardSync(boardId, { docRef, setDoc, ...history }, doc);
  // The board now; the place's handlers only run once it is read.
  const current = (): BoardDoc => docRef.current as BoardDoc;
  const change = (next: (doc: BoardDoc) => BoardDoc, { history: isStep = true, key }: ChangeOptions = {}) => {
    if (isStep) history.remember(key);
    setDocState((was) => (was ? next(was) : was));
  };
  // A change whose answer comes late (a picture described, a writer's link): made on the board shown,
  // or, once it is left, on the board as the server keeps it. That is sent as another writer's, so
  // the board opened again meanwhile hears it.
  const changeKept = async (next: (doc: BoardDoc) => BoardDoc): Promise<void> => {
    if (isAliveRef.current) { change(next); return; }
    if (api.addressGame() !== game) throw new Error(t("another game is open now, so nothing was put on the board"));
    const kept = await readBoard(boardId);
    const after = next(kept);
    const ops = diffOps(kept, after, BOARD_SHAPE);
    if (ops.length) await changeBoard(boardId, ops, after);
  };
  const patchItem = (id: string, patch: ItemPatch, opts?: ChangeOptions) =>
    change((was) => ({ ...was, items: was.items.map((it) => (it.id === id ? patched(it, patch) : it)) }), opts);
  const patchEdge = (id: string, patch: EdgePatch, opts?: ChangeOptions) =>
    change((was) => ({ ...was, edges: was.edges.map((e) => (e.id === id ? patchedEdge(e, patch) : e)) }), opts);
  useAlive(isAliveRef);
  return {
    doc, setDoc, current, failed: sync.failed, retry: sync.retry, saving: sync.saving, changed: sync.changed, flush: sync.flush,
    remember: () => history.remember(), change, changeKept, patchItem, patchEdge, undo: history.undo, redo: history.redo,
  };
}

// Whether the place still shows this board (`changeKept` changes it here only then).
function useAlive(isAliveRef: { current: boolean }) {
  useEffect(() => () => { isAliveRef.current = false; }, []);
}

export type DocState = ReturnType<typeof useBoardDoc>;

// What is selected and being worked on: the things selected, the relation selected, the sticky
// written in place, the page or swatch open in its sheet (page.tsx, swatch.tsx), the relation whose
// note is written, and a tick that asks the bar's name field to take the keys.
export function useSelection() {
  const [selection, setSelection] = useState<ReadonlySet<string>>(new Set());
  const [selEdge, setSelEdge] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [pageOpen, setPageOpen] = useState<string | null>(null);
  const [noteEdit, setNoteEdit] = useState<string | null>(null);
  const [focusTick, setFocusTick] = useState(0);
  return {
    selection, setSelection, selEdge, setSelEdge, editing, setEditing, pageOpen, setPageOpen, noteEdit, setNoteEdit, focusTick,
    focusName: () => setFocusTick((n) => n + 1),
    // These things alone, no relation.
    select: (ids: ReadonlySet<string>) => { setSelection(ids); setSelEdge(null); },
    // This relation alone, no things.
    selectEdge: (id: string | null) => { setSelection(new Set()); setSelEdge(id); },
  };
}

export type Selection = ReturnType<typeof useSelection>;
