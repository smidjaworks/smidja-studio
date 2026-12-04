// The board place's document and what is selected on it (board.tsx). The board is the server's
// (board_sync.ts sends the page's changes as operations and lands changes made elsewhere); undo
// and redo go back through the changes since it was opened, a change from elsewhere one step.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import type { BoardDoc, ChangeOptions, EdgePatch, ItemPatch } from "./model.js";
import { patched, patchedEdge } from "./board_model.js";
import { useBoardSync } from "./board_sync.js";

const HISTORY = 100;

export type { Saving } from "./board_sync.js";

// The steps back and forward, each the board as it was.
function useHistory(docRef: { current: BoardDoc | null }, setDoc: (doc: BoardDoc) => void, onStep: () => void) {
  const pastRef = useRef<BoardDoc[]>([]);
  const futureRef = useRef<BoardDoc[]>([]);
  const remember = () => {
    if (!docRef.current) return;
    pastRef.current.push(docRef.current);
    if (pastRef.current.length > HISTORY) pastRef.current.shift();
    futureRef.current = [];
  };
  const step = (from: { current: BoardDoc[] }, to: { current: BoardDoc[] }) => {
    const back = from.current.pop();
    if (!back || !docRef.current) return;
    to.current.push(docRef.current);
    setDoc(back);
    onStep();
  };
  return {
    remember, topOfPast: () => pastRef.current[pastRef.current.length - 1],
    undo: () => step(pastRef, futureRef), redo: () => step(futureRef, pastRef),
  };
}

// The board read, kept, and changed: `change(fn)` is one step of undo unless `history: false`.
// `onStep` hears an undo or a redo (what was being written stops).
export function useBoardDoc(boardId: string, onStep: () => void) {
  const [doc, setDocState] = useState<BoardDoc | null>(null);
  const docRef = useRef<BoardDoc | null>(null);
  docRef.current = doc;
  const isAliveRef = useRef(true);
  // The ref follows at once, not at the next render: the sync reads it straight after an outside
  // change lands, and a copy from before it would send that change taken back.
  const setDoc = (next: BoardDoc | ((was: BoardDoc | null) => BoardDoc | null)) => {
    const value = typeof next === "function" ? next(docRef.current) : next;
    docRef.current = value;
    setDocState(value);
  };
  const history = useHistory(docRef, setDoc, onStep);
  const sync = useBoardSync(boardId, { docRef, setDoc, ...history }, doc);
  // The board now; the place's handlers only run once it is read.
  const current = (): BoardDoc => docRef.current as BoardDoc;
  const change = (next: (doc: BoardDoc) => BoardDoc, { history: isStep = true }: ChangeOptions = {}) => {
    if (isStep) history.remember();
    setDocState((was) => (was ? next(was) : was));
  };
  const patchItem = (id: string, patch: ItemPatch, opts?: ChangeOptions) =>
    change((was) => ({ ...was, items: was.items.map((it) => (it.id === id ? patched(it, patch) : it)) }), opts);
  const patchEdge = (id: string, patch: EdgePatch, opts?: ChangeOptions) =>
    change((was) => ({ ...was, edges: was.edges.map((e) => (e.id === id ? patchedEdge(e, patch) : e)) }), opts);
  useAlive(isAliveRef);
  return {
    doc, setDoc, current, failed: sync.failed, retry: sync.retry, saving: sync.saving, changed: sync.changed, flush: sync.flush,
    isAliveRef, remember: history.remember, change, patchItem, patchEdge, undo: history.undo, redo: history.redo,
  };
}

// Whether the place still shows this board (a send's undo puts things back here only then).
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
