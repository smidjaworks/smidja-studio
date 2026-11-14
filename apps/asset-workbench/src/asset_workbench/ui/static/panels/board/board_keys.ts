// The board's knobs (lib/knobs.ts, settings › behaviour) and keys (lib/keymap.ts, settings › keys,
// which lists and rebinds them; the hints and the bar's kbd read them), and what the board editor
// (board.tsx) does with them: each action while the board itself has the keys, the pen's while it
// is held, the palette's commands, and a paste (pictures, or text as a note).

import { useEffect, useRef } from "../../vendor/hooks.module.js";
import { defineKeys, useKeymap } from "../../lib/keymap.js";
import { useCommands } from "../../lib/commands.js";
import { defineKnobs } from "../../lib/knobs.js";
import { t, w } from "../../lib/i18n.js";
import type { BoardItem } from "./model.js";
import { KINDS, isContainer, kindFor } from "./kinds.js";
import { oneSelected } from "./board_actions.js";
import type { BoardActions } from "./board_actions.js";
import type { BoardState } from "./board_state.js";

defineKnobs("board", {
  dblclick: { default: "note", label: w("a double-click on the plane adds"), kind: "choice",
    options: [["note", w("a note")], ["page", w("a page")], ["nothing", w("nothing")]] },
  note_size: { default: [220, 140], label: w("a new note is"), hint: w("width × height, in board units"), kind: "size", min: 80, max: 2000, step: 10, unit: "px" },
  page_size: { default: [520, 420], label: w("a new page is"), kind: "size", min: 80, max: 2000, step: 10, unit: "px" },
  save_after: { default: 500, label: w("save after"), hint: w("the pause after a change before the board is written"), kind: "number", min: 100, max: 5000, step: 100, unit: "ms" },
});

// The board's keys: space (held, the canvas pans) and the two the selection needs are fixed.
defineKeys("board", {
  note: { keys: ["n"], label: w("a note") },
  undo: { keys: ["ctrl+z"], label: w("undo") },
  redo: { keys: ["ctrl+shift+z", "ctrl+y"], label: w("redo"), hint: false },
  group: { keys: ["ctrl+g"], label: w("group") },
  ungroup: { keys: ["ctrl+shift+g"], label: w("ungroup"), hint: false },
  selectAll: { keys: ["ctrl+a"], label: w("select all"), hint: false },
  relate: { keys: ["l"], label: w("relate two"), when: w("two things selected") },
  remove: { keys: ["delete", "backspace"], label: w("remove") },
  write: { keys: ["enter"], label: w("write the note, open the page"), fixed: true, hint: false },
  deselect: { keys: ["escape"], label: w("deselect"), fixed: true, hint: false },
  pan: { keys: ["space"], label: w("pan"), fixed: true },
  fit: { keys: ["f"], label: w("fit") },
  draw: { keys: ["p"], label: w("draw") },
  list: { keys: ["alt+1"], label: w("show or fold the list"), hint: false },
  chat: { keys: ["alt+2"], label: w("show or hide the chat"), hint: false },
  rename: { keys: ["f2"], label: w("rename"), when: w("a picture or a group selected"), hint: false },
});

// The pen's keys while it is held (settings › keys, board pen); Escape puts it down.
defineKeys("board.pen", {
  pen: { keys: ["p"], label: w("pen") },
  marker: { keys: ["m"], label: w("marker") },
  highlighter: { keys: ["h"], label: w("highlighter") },
  eraser: { keys: ["e"], label: w("eraser") },
  thinner: { keys: ["["], label: w("thinner") },
  thicker: { keys: ["]"], label: w("thicker") },
});

const isTyping = (e: Event): boolean => {
  const target = e.target as HTMLElement; // a key or a paste always has an element for its target
  return /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) || target.isContentEditable;
};

type Act = (fn: (one: BoardItem | null) => unknown) => (e: KeyboardEvent) => boolean;

// Each action, when the board itself has the keys (no menu, dialog or page over it); one that
// answers false leaves the key alone.
function actWhenFree(board: BoardState): Act {
  const { docs, picking, menu, others, making, sel } = board;
  return (fn) => (e) => {
    if (!docs.doc || picking || menu || others.tabMenu || making.making || others.asking || sel.pageOpen) return false;
    if (fn(oneSelected(board)) === false) return false;
    e.preventDefault();
    return true;
  };
}

function useBoardScope(board: BoardState, actions: BoardActions, act: Act) {
  const { docs, sel, views, edits, pen, lists } = board;
  useKeymap("board", {
    undo: act(() => docs.undo()),
    redo: act(() => docs.redo()),
    group: act(() => edits.groupSelected()),
    ungroup: act((one) => (one && isContainer(one) ? edits.ungroup(one.id) : false)),
    selectAll: act(() => sel.setSelection(new Set(docs.current().items.map((it) => it.id)))),
    remove: act(() => edits.removeSelected()),
    deselect: act(() => {
      if (pen.pen) { pen.stopPen(); return true; }
      if (!(sel.selection.size || sel.selEdge)) return false;
      sel.select(new Set()); return true;
    }),
    write: act((one) => {
      if (pen.pen || !one) return false;
      if (kindFor(one).draws) return pen.startPen(one.id);
      return kindFor(one).writes || kindFor(one).opens ? edits.startEdit(one.id) : false;
    }),
    draw: act(() => (pen.pen ? false : pen.startPen())),
    fit: act(() => views.fit(docs.current().items)),
    list: act(() => lists.openList(!lists.isListOpen)),
    rename: act((one) => {
      if (!one || !kindFor(one).named || kindFor(one).nameFixed) return false;
      if (lists.isListOpen) lists.setNameAsk({ id: one.id });
      else sel.focusName();
      return true;
    }),
    relate: act(() => (sel.selection.size === 2 ? actions.action("relate") : false)),
    note: act(() => edits.addNoteInView()),
  });
}

// The chat's key, heard even while typing in its box (so it closes what it opened) and with a page
// open: it opens or closes the drawer, and undocks a pinned column (board_state.ts, `toggle`).
function useChatKey(board: BoardState) {
  useKeymap("board", { chat: () => { board.talk.toggle(); return true; } }, { typing: true });
}

function usePenScope(board: BoardState, act: Act) {
  const { pen } = board;
  useKeymap("board.pen", {
    pen: act(() => pen.penWith({ tool: "pen" })),
    marker: act(() => pen.penWith({ tool: "marker" })),
    highlighter: act(() => pen.penWith({ tool: "highlighter" })),
    eraser: act(() => pen.penWith({ tool: "eraser" })),
    thinner: act(() => pen.widthBy(-1)),
    thicker: act(() => pen.widthBy(1)),
  }, { active: !!pen.pen });
}

// A paste: pictures go on the board in free space near the middle of the view, text becomes a note there.
function usePaste(board: BoardState) {
  const { picking, sel, edits, views } = board;
  const pasteRef = useRef<(e: ClipboardEvent) => void>(() => {});
  pasteRef.current = (e) => {
    if (isTyping(e) || picking || sel.pageOpen || document.querySelector(".dialog-scrim")) return;
    const files = [...(e.clipboardData?.files || [])];
    if (files.length) { e.preventDefault(); edits.upload(files, views.centreOfView(), true); return; }
    const text = e.clipboardData?.getData("text/plain");
    if (text && text.trim()) {
      e.preventDefault();
      edits.add(KINDS.note.create(views.centreOfView(), { w: 240, h: 160, text: text.slice(0, 20000) }), { near: views.centreOfView() });
    }
  };
  useEffect(() => {
    const paste = (e: ClipboardEvent) => pasteRef.current(e);
    window.addEventListener("paste", paste);
    return () => window.removeEventListener("paste", paste);
  }, []);
}

export function useBoardKeys(board: BoardState, actions: BoardActions) {
  const { docs, views, edits, pen } = board;
  const act = actWhenFree(board);
  useBoardScope(board, actions, act);
  useChatKey(board);
  usePenScope(board, act);
  // The palette (ctrl+K) offers the board's own doings, with their keys.
  useCommands(t("on the board"), docs.doc ? [
    { id: "note", label: t("a note"), key: "board.note", run: () => edits.addNoteInView() },
    { id: "page", label: t("a page"), run: () => edits.addNoteInView(true) },
    { id: "draw", label: t("draw"), key: "board.draw", run: () => pen.startPen() },
    { id: "chat", label: t("talk to the board…"), key: "board.chat", feature: "board-chat", run: () => board.talk.toggle() },
    { id: "fit", label: t("fit the board"), key: "board.fit", disabled: !docs.doc.items.length, run: () => views.fit(docs.current().items) },
  ] : []);
  usePaste(board);
}
