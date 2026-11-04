// The board place's document and what is selected on it (board.tsx). A board is read once and kept
// whole as it changes (`PUT /board/boards/{id}.json`, a moment after the last change, and when the
// place is left with a change not yet sent); undo and redo go back through the changes made since
// it was opened.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { knob } from "../../lib/knobs.js";
import { useBanner } from "../../ui/banner.js";
import { errorText } from "../../lib/i18n.js";
import { readBoard, saveBoard } from "./ink_model.js";
import type { BoardDoc, ChangeOptions, EdgePatch, ItemPatch } from "./model.js";
import { patched, patchedEdge } from "./board_model.js";

const HISTORY = 100;

export type Saving = "saved" | "saving" | "failed";

// Kept a moment after the last change, and when the place is left with a change not yet sent.
function useAutosave(boardId: string, doc: BoardDoc | null, setSaving: (saving: Saving) => void) {
  const showBanner = useBanner();
  const pendingRef = useRef<BoardDoc | null>(null);
  const isLoadedRef = useRef(false);
  useEffect(() => {
    if (!doc) return undefined;
    if (!isLoadedRef.current) { isLoadedRef.current = true; return undefined; }
    setSaving("saving");
    const body = doc;
    pendingRef.current = body;
    const timer = setTimeout(() => {
      pendingRef.current = null;
      saveBoard(boardId, body).then(() => setSaving("saved")).catch((e) => { setSaving("failed"); showBanner.error(e); });
    }, knob<number>("board", "save_after"));
    return () => clearTimeout(timer);
  }, [doc]);
  useEffect(() => () => { if (pendingRef.current) saveBoard(boardId, pendingRef.current).catch(() => {}); }, []);
  return pendingRef;
}

// The board read, kept, and changed: `change(fn)` is one step of undo unless `history: false`.
// `onStep` hears an undo or a redo (what was being written stops).
export function useBoardDoc(boardId: string, onStep: () => void) {
  const [doc, setDoc] = useState<BoardDoc | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [saving, setSaving] = useState<Saving>("saved");
  const docRef = useRef<BoardDoc | null>(null);
  docRef.current = doc;
  const pastRef = useRef<BoardDoc[]>([]);
  const futureRef = useRef<BoardDoc[]>([]);
  const isAliveRef = useRef(true);
  useEffect(() => {
    readBoard(boardId).then((read) => { setDoc(read); }).catch((e) => setFailed(errorText(e)));
    return () => { isAliveRef.current = false; };
  }, []);
  const pendingRef = useAutosave(boardId, doc, setSaving);
  // The board now; the place's handlers only run once it is read.
  const current = (): BoardDoc => docRef.current as BoardDoc;
  const remember = () => {
    pastRef.current.push(current());
    if (pastRef.current.length > HISTORY) pastRef.current.shift();
    futureRef.current = [];
  };
  const change = (next: (doc: BoardDoc) => BoardDoc, { history = true }: ChangeOptions = {}) => {
    if (history) remember();
    setDoc((was) => (was ? next(was) : was));
  };
  const step = (from: { current: BoardDoc[] }, to: { current: BoardDoc[] }) => {
    const back = from.current.pop();
    if (!back) return;
    to.current.push(current());
    setDoc(back);
    onStep();
  };
  const patchItem = (id: string, patch: ItemPatch, opts?: ChangeOptions) =>
    change((was) => ({ ...was, items: was.items.map((it) => (it.id === id ? patched(it, patch) : it)) }), opts);
  const patchEdge = (id: string, patch: EdgePatch, opts?: ChangeOptions) =>
    change((was) => ({ ...was, edges: was.edges.map((e) => (e.id === id ? patchedEdge(e, patch) : e)) }), opts);
  return {
    doc, setDoc, current, failed, saving, pendingRef, isAliveRef, remember, change, patchItem, patchEdge,
    undo: () => step(pastRef, futureRef), redo: () => step(futureRef, pastRef),
  };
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
