"use strict";

// The board place: the open game's ideas before anything is made (idea board canvas 2026-10-25:
// R2 + A + N + E). An endless plane of pictures (dropped, pasted, or chosen from the renders, the
// library or the disk), markdown notes (a long one is a page), colour swatches and groups, with
// named relations drawn between them (Fox Girl → favourite weapon → the sword).
//
// A game has one or more boards (multiple boards canvas 2026-10-26, A + D-F), a tab each on a
// strip like generate's (boards.js); things are moved or copied between them. A board is
// read once and kept whole as it changes (`PUT /board/boards/{id}.json`, a moment after the last
// change); undo and redo go back through the changes made since it was opened. Where a board is
// looked at from is remembered per board. The canvas (canvas.js) draws it and takes
// the pointer; this file holds the document, the menus and the keys; the bar over the selection
// is selection_bar.js.
// What can be put on it, and the zoom, are in the dock at its foot (dock.js); while the pen is
// held the dock is the pen's bar, and what is drawn becomes drawings (ink.js).
// "on to generate" at its foot goes on to the next place of the flow, as generate's goes to compose.
// A group or a selection is made into things from its right-click menu (make.js, canvas M):
// a character, prompts in a generate tab, a tab's palette; each is kept on it as a link.

import { useEffect, useMemo, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import * as api from "../../lib/api.js";
import { defineKeys, keyOf, useKeymap } from "../../lib/keymap.js";
import { useCommands } from "../../lib/commands.js";
import { defineKnobs, knob } from "../../lib/knobs.js";
import { pref, setPref } from "../../lib/prefs.js";
import { toggleTodo } from "../../lib/markdown.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { KeyHints } from "../../ui/key_hints.js";
import { ContextMenu } from "../../ui/menus.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { PageHead } from "../../ui/page_head.js";
import { IconBoard } from "../../ui/icons.js";
import { readImageFile } from "../../shared/picker.js";
import { saveBlob } from "../../lib/download.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { BoardCanvas, Minimap, ZOOM_MAX, ZOOM_MIN } from "./canvas.js";
import { bounds, coloursOf, fitted, groupAt } from "./model.js";
import { AddButtons, BoardDock } from "./dock.js";
import { ADDS, KINDS, isContainer, kindFor, nameOf, newId, pictureUrl, reading } from "./kinds.js";
import { PageEditor } from "./page.js";
import { SwatchSheet, boardColours } from "./swatch.js";
import { PenBar, SIZES, erase, putStroke, readBoard, saveBoard } from "./ink.js";
import { CatalogDialog, PromptsDialog, SentenceDialog, describePictures, handPalette, paletteOf, scopeOf } from "./make.js";
import { BoardTabs, SendDialog, carried, parcel } from "./boards.js";
import { BoardPictureDialog } from "./picture_dialog.js";
import { Relations, SelectionBar } from "./selection_bar.js";
import { BoardList } from "./list.js";
import { NameDialog } from "../../shared/name_dialog.js";
import { errorText, t, tn, tw, w } from "../../lib/i18n.js";

// The first board's view is `board.view`, as it was before there were several; another's `board.view.<id>`.
const viewPref = (id) => (id === "1" ? "board.view" : `board.view.${id}`);
const UNDO_MS = 8000;
const HISTORY = 100;
// What a make leaves in the catalog: its chip opens it there.
const IN_CATALOG = new Set(["character", "asset", "background"]);

// The board's knobs (lib/knobs.js, settings › behaviour).
defineKnobs("board", {
  dblclick: { default: "note", label: w("a double-click on the plane adds"), kind: "choice",
    options: [["note", w("a note")], ["page", w("a page")], ["nothing", w("nothing")]] },
  note_size: { default: [220, 140], label: w("a new note is"), hint: w("width × height, in board units"), kind: "size", min: 80, max: 2000, step: 10, unit: "px" },
  page_size: { default: [520, 420], label: w("a new page is"), kind: "size", min: 80, max: 2000, step: 10, unit: "px" },
  save_after: { default: 500, label: w("save after"), hint: w("the pause after a change before the board is written"), kind: "number", min: 100, max: 5000, step: 100, unit: "ms" },
});

const typing = (e) => /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;

// The board's keys (lib/keymap.js): settings › keys lists and rebinds them; the hints and the
// bar's kbd read them. Space (held, the canvas pans) and the two the selection needs are fixed.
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
// What the pen was last held as: its tool, colour and width (0-2), kept between visits.
const PEN = { tool: "pen", colour: "#e8e2d6", size: 1 };
const penPref = () => pref("board.pen", PEN,
  (v) => v && (v.tool === "eraser" || !!SIZES[v.tool]) && typeof v.colour === "string" && [0, 1, 2].includes(v.size));

// Each item's group, from where it now sits: the smallest group holding its centre.
function regroup(items) {
  return items.map((it) => {
    if (isContainer(it)) return it;
    const g = groupAt(items, it);
    if ((g?.id || null) === (it.group || null)) return it;
    const { group, ...rest } = it;
    return g ? { ...rest, group: g.id } : rest;
  });
}


// Set where the catalog opens a character's board, so the place opens on it with its things selected.
let wanted = null;
export const showOnBoard = (boardId, ids) => { wanted = { boardId, ids }; };

// `tabs` and `workflows` are generate's, for making prompts; `onTabs(answer)` takes a change to the
// tabs, `onOpenTab(id)` opens one on its prompts, `onCatalog(kind, id)` shows a character, an asset or a background in the catalog.
// The place holds the game's boards and shows the active one; a board is opened afresh (its own
// undo, its own view) each time it is switched to.
// What a board's export is called after its name, by its format (exports/board/ on the server).
const FILE_OF = { smidjaboard: ".smidjaboard", board: ".zip", markdown: "-markdown.zip" };

export function BoardPlace(props) {
  const showBanner = useBanner();
  const [list, setList] = useState(null);
  const [failed, setFailed] = useState(null);
  // What a board starts with: "sentence" opens the sentence dialog on a board just made,
  // {select: ids} selects those things and frames them (a character's *open on the board*).
  const [start, setStart] = useState(() => (wanted ? { select: wanted.ids } : null));
  useEffect(() => {
    const opening = wanted;
    wanted = null;
    (opening ? api.board.open(opening.boardId) : api.board.boards()).then(setList).catch((e) => setFailed(errorText(e)));
  }, []);
  // A change to the list: its answer, once it comes; `then` is what a new board starts with.
  const onList = (answer, then = null) => answer.then((next) => { setStart(then); setList(next); return next; })
    .catch((e) => { showBanner.error(e); return false; });
  if (failed) return html`<div class="bd-place"><p class="hint">${t("the boards could not be read: {why}", { why: failed })}</p></div>`;
  if (!list) return html`<${Loading}>${t("reading the boards…")}<//>`;
  return html`<${BoardEditor} key=${list.active} ...${props} boardId=${list.active} list=${list} onList=${onList}
    start=${start} onStarted=${() => setStart(null)} />`;
}

function BoardEditor({ boardId, list, onList, start, onStarted, onGenerate, handoffNote, tabs = null, workflows = [], onTabs, onOpenTab, onCatalog }) {
  const showBanner = useBanner();
  const track = useProgress();
  const [doc, setDoc] = useState(null);
  const [failed, setFailed] = useState(null);
  const [saving, setSaving] = useState("saved");
  const [view, setView] = useState(() => pref(viewPref(boardId), { x: 80, y: 60, zoom: 1 }, (v) => v && typeof v.zoom === "number"));
  const [selection, setSelection] = useState(new Set());
  const [selEdge, setSelEdge] = useState(null);
  const [editing, setEditing] = useState(null);
  // The page or swatch open in its sheet (page.js, swatch.js), or null; a sticky is
  // `editing` in place instead.
  const [pageOpen, setPageOpen] = useState(null);
  // The relation whose note is being written, or null.
  const [noteEdit, setNoteEdit] = useState(null);
  // The pen while it is held: {tool, colour, size, into, forced}; `into` the drawing its strokes
  // go to (`forced` when chosen with *draw into*, else while they land near it), or null.
  const [pen, setPen] = useState(null);
  const erasing = useRef(false);
  const [menu, setMenu] = useState(null);
  const [tabMenu, setTabMenu] = useState(null);
  const [picking, setPicking] = useState(null);
  // A make dialog: { what: "prompts" | "character", scope }, or { what: "sentence", reads, picking }:
  // the ids the writer reads, and whether they are being ticked on the board (the dialog folded).
  const [making, setMaking] = useState(() => (start === "sentence" ? { what: "sentence", reads: new Set(), picking: false } : null));
  // A question about the boards: { what: "rename" | "remove" | "send", copy?, ids? }.
  const [asking, setAsking] = useState(null);
  const [focusTick, setFocusTick] = useState(0);
  const [size, setSize] = useState({ w: 0, h: 0 });
  // The list of what is on the board (list.js), shown or folded, kept between visits; the thing
  // its pointer is over, ringed on the board; a name it is asked to type (F2).
  const [listOpen, setListOpen] = useState(() => pref("board.list", true, (v) => typeof v === "boolean"));
  const openList = (on) => { setListOpen(on); setPref("board.list", on); };
  const [hover, setHover] = useState(null);
  const [nameAsk, setNameAsk] = useState(null);
  const docRef = useRef(null);
  docRef.current = doc;
  const past = useRef([]);
  const future = useRef([]);
  const loaded = useRef(false);
  const holder = useRef(null);
  const alive = useRef(true);

  useEffect(() => {
    if (start) onStarted();
    readBoard(boardId).then((d) => { setDoc(d); }).catch((e) => setFailed(errorText(e)));
    return () => { alive.current = false; };
  }, []);

  // Kept a moment after the last change, and when the place is left with a change not yet sent.
  const pending = useRef(null);
  useEffect(() => {
    if (!doc) return undefined;
    if (!loaded.current) { loaded.current = true; return undefined; }
    setSaving("saving");
    const body = doc;
    pending.current = body;
    const timer = setTimeout(() => {
      pending.current = null;
      saveBoard(boardId, body).then(() => setSaving("saved")).catch((e) => { setSaving("failed"); showBanner.error(e); });
    }, knob("board", "save_after"));
    return () => clearTimeout(timer);
  }, [doc]);
  useEffect(() => () => { if (pending.current) saveBoard(boardId, pending.current).catch(() => {}); }, []);

  // Where the board is looked at from, kept a moment after it stops moving.
  useEffect(() => {
    const timer = setTimeout(() => setPref(viewPref(boardId), view), 600);
    return () => clearTimeout(timer);
  }, [view]);

  useEffect(() => {
    const el = holder.current;
    if (!el) return undefined;
    const seen = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    seen.observe(el);
    return () => seen.disconnect();
  }, [doc !== null]);

  // ---- changing the document ----
  const remember = () => {
    past.current.push(docRef.current);
    if (past.current.length > HISTORY) past.current.shift();
    future.current = [];
  };
  const change = (fn, { history = true } = {}) => {
    if (history) remember();
    setDoc((d) => fn(d));
  };
  const undo = () => {
    if (!past.current.length) return;
    future.current.push(docRef.current);
    setDoc(past.current.pop());
    setEditing(null);
  };
  const redo = () => {
    if (!future.current.length) return;
    past.current.push(docRef.current);
    setDoc(future.current.pop());
    setEditing(null);
  };
  const patchItem = (id, patch, opts) => change((d) => ({ ...d, items: d.items.map((it) => {
    if (it.id !== id) return it;
    const next = { ...it, ...patch };
    for (const k of Object.keys(patch)) if (patch[k] === undefined) delete next[k];
    return next;
  }) }), opts);
  const patchEdge = (id, patch, opts) => change((d) => ({ ...d, edges: d.edges.map((e) => {
    if (e.id !== id) return e;
    const next = { ...e, ...patch };
    if (!next.loose) delete next.loose;
    if (!next.note?.trim()) delete next.note;
    return next;
  }) }), opts);
  // Writing a relation's note is one step of undo, as writing a note is.
  const startEdgeNote = (id) => { if (id) { remember(); setSelection(new Set()); setSelEdge(id); } setNoteEdit(id); };

  const centreOfView = () => ({ x: (size.w / 2 - view.x) / view.zoom, y: (size.h / 2 - view.y) / view.zoom });
  // `write`: the new thing is written at once (a note in place, a page in its drawer).
  const add = (item, { select = true, write = false } = {}) => {
    change((d) => ({ ...d, items: regroup([...d.items, item]) }));
    if (select) { setSelection(new Set([item.id])); setSelEdge(null); }
    if (write) { if (item.page) setPageOpen(item.id); else setEditing(item.id); }
  };
  const addNote = (p, page = false) => add(KINDS.note.create(p, { page }), { write: true });
  const addPicture = (answer, p) => add(KINDS.picture.create(p, { ...fitted(answer.w, answer.h), source: answer.source, name: answer.name || "", file: answer.file }));
  // What the dock, the empty board and the board's menu put at a point (kinds.js, `adds`).
  const putAt = (id, p) => ADDS.find((a) => a.id === id)?.put(p, { add, pick: setPicking, draw: () => startPen() });
  const upload = (files, p) => {
    files.filter((f) => f.type.startsWith("image/")).forEach((file, i) => {
      readImageFile(file)
        .then((f) => api.board.picture({ upload: { name: f.name, data: f.data } }))
        .then((answer) => addPicture(answer, { x: p.x + i * 30, y: p.y + i * 30 }))
        .catch((e) => showBanner.error(e));
    });
  };

  const removeSelected = () => {
    if (selEdge) {
      change((d) => ({ ...d, edges: d.edges.filter((e) => e.id !== selEdge) }));
      setSelEdge(null);
      return;
    }
    if (!selection.size) return;
    const gone = selection;
    change((d) => ({
      items: regroup(d.items.filter((it) => !gone.has(it.id))),
      edges: d.edges.filter((e) => !gone.has(e.from) && !gone.has(e.to)),
    }));
    setSelection(new Set());
  };

  const groupSelected = () => {
    const chosen = docRef.current.items.filter((it) => selection.has(it.id) && !isContainer(it));
    const b = bounds(chosen);
    if (!b) return;
    const item = KINDS.group.create(b);
    change((d) => ({ ...d, items: regroup([item, ...d.items]) }));
    setSelection(new Set([item.id]));
    setFocusTick((n) => n + 1);
  };
  const ungroup = (id) => {
    change((d) => ({ ...d, items: d.items.filter((it) => it.id !== id).map((it) => {
      if (it.group !== id) return it;
      const { group, ...rest } = it;
      return rest;
    }), edges: d.edges.filter((e) => e.from !== id && e.to !== id) }));
    setSelection(new Set());
  };
  const relate = (from, to) => {
    const there = docRef.current.edges.find((e) => e.from === from && e.to === to);
    if (there) { setSelection(new Set()); setSelEdge(there.id); return; }
    const edge = { id: newId(), from, to, label: "" };
    change((d) => ({ ...d, edges: [...d.edges, edge] }));
    setSelection(new Set());
    setSelEdge(edge.id);
    setFocusTick((n) => n + 1);
  };
  const reverse = (id) => change((d) => ({ ...d, edges: d.edges.map((e) => (e.id === id ? { ...e, from: e.to, to: e.from } : e)) }));
  const pictureColours = (item) => coloursOf(pictureUrl(item, 200));
  const coloursFrom = (item) => pictureColours(item)
    .then((colours) => add(KINDS.swatch.create({ x: item.x, y: item.y + item.h + 16 }, { colours })))
    .catch((e) => showBanner.error(e));
  // ---- making ----
  const keepMade = (owners, link) => {
    const ids = new Set(owners.map((o) => o.id));
    change((d) => ({ ...d, items: d.items.map((it) => (ids.has(it.id) ? { ...it, made: [...(it.made || []), link].slice(-12) } : it)) }));
  };
  const made = (scope) => (link, answer, thenOpen) => {
    setMaking(null);
    keepMade(scope.owners, link);
    if (answer && onTabs) onTabs(answer);
    if (IN_CATALOG.has(link.kind)) showBanner.done(t("made {name}; it is in the catalog", { name: link.name }));
    else if (thenOpen && onOpenTab) onOpenTab(link.tab);
    else showBanner.done(t("wrote {what}; they wait in generate", { what: link.label }));
  };
  const giveColours = (scope) => {
    const colours = paletteOf(docRef.current, scope);
    const pictures = reading(scope.things, "pictures");
    const from = colours.length ? Promise.resolve(colours)
      : Promise.all(pictures.slice(0, 4).map((p) => coloursOf(pictureUrl(p, 200)))).then((all) => [...new Set(all.flat())].slice(0, 16));
    from.then((list) => {
      if (!list.length) { showBanner.error(t("there are no colours here: add a swatch or a picture")); return; }
      const link = handPalette(tabs, list);
      keepMade(scope.owners, link);
      showBanner(t("{n} colours are the palette of generate's tab {tab} now, switched on", { n: list.length, tab: link.tab }));
    }).catch((e) => showBanner.error(e));
  };
  // "describe the pictures": what the describe pipeline sees, as a note under each picture.
  const describeAll = (scope) => {
    const pictures = reading(scope.things, "pictures");
    describePictures(track, pictures).then((said) => {
      const notes = pictures.filter((p) => said[p.id])
        .map((p) => KINDS.note.create({ x: p.x, y: p.y + p.h + 28 }, { w: Math.max(220, p.w), h: 140, text: said[p.id] }));
      if (notes.length) change((d) => ({ ...d, items: regroup([...d.items, ...notes]) }));
    }).catch((e) => { if (!e.cancelled) showBanner.error(e); });
  };
  // "start from a sentence…": the writer reads what is selected, unless it is changed in the dialog.
  const startSentence = () => setMaking({ what: "sentence", reads: new Set(selection), picking: false });
  const sentenceReads = (reads) => setMaking((m) => (m?.what === "sentence" ? { ...m, reads } : m));
  const sentencePicking = (picking) => setMaking((m) => (m?.what === "sentence" ? { ...m, picking } : m));
  // "start from a sentence": the writer's notes three to a row, its palette under them, all selected.
  const started = ({ notes, colours }) => {
    setMaking(null);
    const p = centreOfView();
    const w = 260;
    const across = Math.min(3, notes.length);
    const left = Math.round(p.x - (across * (w + 24)) / 2);
    const top = Math.round(p.y - 160);
    const placed = notes.map((n, i) => KINDS.note.create({ x: left + (i % 3) * (w + 24), y: top + Math.floor(i / 3) * 200 },
      { w, h: 176, text: (n.title ? `## ${n.title}\n\n` : "") + n.text }));
    const rows = Math.ceil(notes.length / 3);
    const swatch = colours.length ? [KINDS.swatch.create({ x: left, y: top + rows * 200 }, { colours })] : [];
    change((d) => ({ ...d, items: regroup([...d.items, ...placed, ...swatch]) }));
    setSelection(new Set([...placed, ...swatch].map((it) => it.id)));
    setSelEdge(null);
  };
  // ---- other boards ----
  // What is selected (a group with what it holds) goes to another board, or a new one, and leaves
  // this one unless copied. The toast's undo takes it off there and, moved, puts it back here.
  const send = (target, ids, copy) => {
    const here = docRef.current;
    const taking = carried(here.items, ids);
    // A new board is made the active one; this one stays shown until the things are there.
    const made = target.id ? Promise.resolve(target.id)
      : api.board.create({ name: target.name }).then((next) => api.board.open(boardId).then(() => next.active));
    let to = null;
    let added = null;
    return made.then((id) => { to = id; return readBoard(id); })
      .then((there) => {
        added = parcel(here, taking, there);
        return saveBoard(to, { items: [...there.items, ...added.items], edges: [...there.edges, ...added.edges] });
      })
      .then(() => api.board.boards())
      .then((next) => {
        const left = here.edges.filter((e) => taking.has(e.from) || taking.has(e.to));
        const gone = here.items.filter((it) => taking.has(it.id));
        if (!copy) {
          change((d) => ({ items: regroup(d.items.filter((it) => !taking.has(it.id))),
            edges: d.edges.filter((e) => !taking.has(e.from) && !taking.has(e.to)) }));
          setSelection(new Set());
        }
        onList(Promise.resolve(next));
        const name = next.boards.find((b) => b.id === to)?.name || t("the board");
        const fresh = new Set(added.items.map((it) => it.id));
        const undoSend = () => {
          readBoard(to)
            .then((there) => saveBoard(to, { items: there.items.filter((it) => !fresh.has(it.id)),
              edges: there.edges.filter((e) => !fresh.has(e.from) && !fresh.has(e.to)) }))
            .then(() => {
              if (copy) return null;
              if (alive.current) {
                change((d) => {
                  const have = new Set([...d.items, ...gone].map((it) => it.id));
                  return { items: regroup([...d.items, ...gone]), edges: [...d.edges, ...left.filter((e) => have.has(e.from) && have.has(e.to))] };
                });
                return null;
              }
              return readBoard(boardId).then((d) => saveBoard(boardId, { items: [...d.items, ...gone], edges: [...d.edges, ...left] }));
            })
            .then(() => api.board.boards()).then((again) => onList(Promise.resolve(again)))
            .catch((e) => showBanner.error(e));
        };
        showBanner.done((copy ? t("copied {things} to {board}", { things: tn(taking.size, "{n} thing", "{n} things"), board: name })
          : t("moved {things} to {board}", { things: tn(taking.size, "{n} thing", "{n} things"), board: name })),
          { ms: UNDO_MS, action: { label: t("undo"), onClick: undoSend } });
      });
  };
  const boardRow = (id) => list.boards.find((b) => b.id === id);
  const pickBoard = (id) => {
    const [what, of] = id.split(":");
    if (what === "open") onList(api.board.open(of));
    else if (what === "back") onList(api.board.bringBack(of));
    else if (what === "new") onList(api.board.create({}));
    else if (what === "sentence") onList(api.board.create({}), "sentence");
    else if (what === "duplicate") onList(api.board.create({ copy_of: of || boardId }));
    else if (what === "rename" || what === "remove") setAsking({ what, id: of });
    else if (what in FILE_OF) exportBoard(of, what);
    else if (what === "import") zipInput.current?.click();
  };
  // A board as one file, downloaded (a zip, whatever it is called); this board's change not yet
  // sent is kept first.
  const exportBoard = (id, format) => {
    const row = boardRow(id);
    const kept = id === boardId && pending.current ? saveBoard(boardId, pending.current) : Promise.resolve();
    kept.then(() => api.board.exportZip(id, format))
      .then((blob) => {
        const file = `${(row?.name || "board").replace(/[^\w.-]+/g, "_")}${FILE_OF[format]}`;
        saveBlob(blob, file);
        showBanner.done(t("exported {name} as {file}", { name: row?.name || t("the board"), file }));
      })
      .catch((e) => showBanner.error(e));
  };
  // "from a board file…": the .smidjaboard or board zip chosen comes back as a new board, the one shown.
  const zipInput = useRef(null);
  const importBoard = (file) => {
    if (!file) return;
    readImageFile(file)  // any file: its bytes as base64
      .then(({ name, data }) => onList(api.board.importZip(name, data)))
      .then((next) => { if (next) showBanner.done(t("brought back {name}", { name: next.boards.find((b) => b.id === next.active)?.name || t("the board") })); })
      .catch((e) => showBanner.error(e));
  };
  // A tab's right-click: what can be done to that board.
  const tabItems = (id) => [
    { id: "rename:" + id, label: t("rename…") },
    { id: "duplicate:" + id, label: t("duplicate"), desc: t("its things and relations") },
    { id: "smidjaboard:" + id, label: t("export as a board file"), desc: t(".smidjaboard: its pictures too, under their own names; it can be brought back") },
    { id: "board:" + id, label: t("export as a board zip"), desc: t("the same, as a .zip") },
    { id: "markdown:" + id, label: t("export as markdown"), desc: t("board.md and its pictures, to read anywhere") },
    "divider",
    { id: "remove:" + id, label: t("remove…"), danger: true, disabled: list.boards.length < 2 },
  ];
  const asked = asking && (asking.what === "rename" || asking.what === "remove") ? boardRow(asking.id) : null;
  const askedHere = asked && asked.id === boardId;

  const followMade = (item, link) => {
    if (IN_CATALOG.has(link.kind)) { if (onCatalog) onCatalog(link.kind, link.ref); }
    else if (link.tab && onOpenTab) onOpenTab(link.tab);
  };

  const toFront = (id) => change((d) => {
    const it = d.items.find((x) => x.id === id);
    return { ...d, items: [...d.items.filter((x) => x.id !== id), it] };
  });
  const toBack = (id) => change((d) => {
    const it = d.items.find((x) => x.id === id);
    return { ...d, items: [it, ...d.items.filter((x) => x.id !== id)] };
  });
  const fit = () => {
    const b = bounds(docRef.current.items);
    if (!b || !size.w) return;
    const zoom = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Math.min((size.w - 80) / b.w, (size.h - 80) / b.h, 1.5)));
    setView({ zoom, x: (size.w - b.w * zoom) / 2 - b.x * zoom, y: (size.h - b.h * zoom) / 2 - b.y * zoom });
  };
  // A start's things, once the board and its size are known: selected and framed.
  const focus = useRef(start?.select || null);
  useEffect(() => {
    if (!focus.current || !doc || !size.w) return;
    const ids = new Set(focus.current);
    focus.current = null;
    const things = doc.items.filter((it) => ids.has(it.id));
    if (!things.length) return;
    setSelection(new Set(things.map((it) => it.id)));
    frameThings(things);
  }, [doc, size.w]);
  // The view fitted to these things, at most at full size.
  function frameThings(things) {
    const b = bounds(things);
    if (!b || !size.w) return;
    const zoom = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Math.min((size.w - 160) / b.w, (size.h - 160) / b.h, 1)));
    setView({ zoom, x: (size.w - b.w * zoom) / 2 - b.x * zoom, y: (size.h - b.h * zoom) / 2 - b.y * zoom });
  }
  const show = (item) => {
    setSelection(new Set([item.id]));
    setSelEdge(null);
    setView((v) => ({ ...v, x: size.w / 2 - (item.x + item.w / 2) * v.zoom, y: size.h / 2 - (item.y + item.h / 2) * v.zoom }));
  };
  // ---- the list ----
  // A row picked: the thing selected (shift or ctrl: added or taken off) and, when it is off
  // screen, brought into view at the same zoom. While the writer's things are ticked, it ticks.
  const pickRow = (id, e) => {
    if (making?.what === "sentence" && making.picking) {
      const next = new Set(making.reads);
      if (next.has(id)) next.delete(id); else next.add(id);
      sentenceReads(next);
      return;
    }
    if (pen) return;
    setSelEdge(null);
    setNoteEdit(null);
    if (e.shiftKey || e.ctrlKey || e.metaKey) {
      setSelection((was) => { const next = new Set(was); if (next.has(id)) next.delete(id); else next.add(id); return next; });
      return;
    }
    setSelection(new Set([id]));
    if (editing && editing !== id) setEditing(null);
    const it = docRef.current.items.find((x) => x.id === id);
    const left = view.x + it.x * view.zoom;
    const top = view.y + it.y * view.zoom;
    const away = left > size.w || top > size.h || left + it.w * view.zoom < 0 || top + it.h * view.zoom < 0;
    if (away) show(it);
  };
  // A double-click on a row that has no name to type: the view framed on it (a group with what it holds).
  const frameRow = (id) => {
    const it = docRef.current.items.find((x) => x.id === id);
    if (!it) return;
    setSelection(new Set([id]));
    setSelEdge(null);
    frameThings(isContainer(it) ? [it, ...docRef.current.items.filter((x) => x.group === id)] : [it]);
  };
  // A thing put into a group from the list: into its frame, under what it holds (the group grows
  // to take it); out of its group: to the right of everything on the board, at the same height.
  const moveInto = (id, groupId) => change((d) => {
    const it = d.items.find((x) => x.id === id);
    if (!it || isContainer(it) || (it.group || null) === groupId) return d;
    let at;
    let grown = null;
    if (groupId) {
      const g = d.items.find((x) => x.id === groupId);
      if (!g) return d;
      const held = bounds(d.items.filter((x) => x.group === groupId && x.id !== id));
      at = { x: g.x + 24, y: held ? held.y + held.h + 24 : g.y + 44 };
      grown = { ...g, w: Math.max(g.w, at.x + it.w + 24 - g.x), h: Math.max(g.h, at.y + it.h + 24 - g.y) };
    } else {
      const all = bounds(d.items.filter((x) => x.id !== id));
      at = { x: all ? all.x + all.w + 40 : it.x, y: it.y };
    }
    const items = d.items.map((x) => (x.id === id ? { ...x, x: Math.round(at.x), y: Math.round(at.y) } : grown && x.id === grown.id ? grown : x));
    return { ...d, items: regroup(items) };
  });
  // Writing is one step of undo. A page or a swatch opens in its sheet, selected; a sticky is written
  // in place.
  const startEdit = (id) => {
    if (!id) { setEditing(null); return; }
    remember();
    const it = docRef.current.items.find((x) => x.id === id);
    if (it?.page || kindFor(it).opens) { setSelection(new Set([id])); setSelEdge(null); setPageOpen(id); }
    // A swatch stays in sight above its sheet. The sheet is as tall as its colours, so this keeps
    // clear of the most it can be (style.css: .bd-swatch-drawer, max-height min(60%, 520px)).
    if (kindFor(it).opens) {
      const room = size.h - Math.min(size.h * 0.6, 520) - 16;
      setView((v) => {
        const foot = v.y + (it.y + it.h) * v.zoom;
        return foot > room ? { ...v, y: v.y - (foot - room) } : v;
      });
    }
    else setEditing(id);
  };
  // ---- the pen ----
  const startPen = (into = null) => {
    setPen({ ...penPref(), into, forced: !!into });
    setSelection(new Set()); setSelEdge(null); setEditing(null); setPageOpen(null); setNoteEdit(null);
  };
  // Put down, the drawing last drawn into is left selected.
  const stopPen = () => {
    const last = pen?.into && docRef.current.items.find((it) => it.id === pen.into);
    setPen(null);
    if (last) setSelection(new Set([last.id]));
  };
  const penWith = (patch) => setPen((p) => {
    const next = { ...p, ...patch };
    setPref("board.pen", { tool: next.tool, colour: next.colour, size: next.size });
    return next;
  });
  const widthBy = (d) => penWith({ size: Math.max(0, Math.min(2, pen.size + d)) });
  const drawn = (points, pressure) => {
    const tool = pen.tool === "eraser" ? "pen" : pen.tool;
    const stroke = { pen: tool, colour: pen.colour, size: SIZES[tool][pen.size], points, ...(pressure ? { pressure } : {}) };
    const put = putStroke(docRef.current.items, stroke, pen.into, pen.forced);
    if (!put) { showBanner.warn(t("the board holds all the drawing it can; remove a drawing to draw more")); return; }
    remember();
    setDoc((d) => ({ ...d, items: regroup(put.items) }));
    setPen((p) => p && { ...p, into: put.into });
  };
  // One sweep of the eraser is one step of undo, taken when it first takes something off.
  const rubbed = (p, r, cut, first) => {
    if (first) erasing.current = true;
    if (erasing.current && erase(docRef.current.items, p, r, cut) !== docRef.current.items) { remember(); erasing.current = false; }
    setDoc((d) => {
      const items = erase(d.items, p, r, cut);
      if (items === d.items) return d;
      const left = new Set(items.map((it) => it.id));
      return { ...d, items, edges: d.edges.filter((e) => left.has(e.from) && left.has(e.to)) };
    });
  };
  // The colours the pen is offered: the swatches', then those drawn with already.
  const penColours = () => [...new Set([...boardColours(docRef.current.items).map((c) => c.hex),
    ...docRef.current.items.flatMap((it) => (it.kind === "ink" ? it.strokes.map((s) => s.colour) : []))])].slice(0, 16);

  const zoomBy = (f) => setView((v) => {
    const zoom = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, v.zoom * f));
    return { zoom, x: size.w / 2 - ((size.w / 2 - v.x) * zoom) / v.zoom, y: size.h / 2 - ((size.h / 2 - v.y) * zoom) / v.zoom };
  });

  const action = (what) => {
    const one = selection.size === 1 ? docRef.current.items.find((it) => selection.has(it.id)) : null;
    if (what === "remove") removeSelected();
    else if (what === "group") groupSelected();
    else if (what === "relate" && selection.size === 2) { const [a, b] = [...selection]; relate(a, b); }
    else if (what === "reverse" && selEdge) reverse(selEdge);
    else if (what === "note" && selEdge) startEdgeNote(selEdge);
    else if (what === "colours" && kindFor(one).reads === "pictures") coloursFrom(one);
    else if (what === "edit" && (kindFor(one).writes || kindFor(one).opens)) startEdit(one.id);
    else if (what === "draw" && kindFor(one).draws) startPen(one.id);
  };

  // ---- keys, paste, drop ----
  // Each action, when the board itself has the keys (no menu, dialog or page over it); one that
  // answers false leaves the key alone.
  const act = (fn) => (e) => {
    if (!doc || picking || menu || tabMenu || making || asking || pageOpen) return false;
    const one = selection.size === 1 ? docRef.current.items.find((it) => selection.has(it.id)) : null;
    if (fn(one) === false) return false;
    e.preventDefault();
    return true;
  };
  useKeymap("board", {
    undo: act(() => undo()),
    redo: act(() => redo()),
    group: act(() => groupSelected()),
    ungroup: act((one) => (isContainer(one) ? ungroup(one.id) : false)),
    selectAll: act(() => setSelection(new Set(docRef.current.items.map((it) => it.id)))),
    remove: act(() => removeSelected()),
    deselect: act(() => {
      if (pen) { stopPen(); return true; }
      if (!(selection.size || selEdge)) return false;
      setSelection(new Set()); setSelEdge(null); return true;
    }),
    write: act((one) => {
      if (pen) return false;
      if (kindFor(one).draws) return startPen(one.id);
      return kindFor(one).writes || kindFor(one).opens ? startEdit(one.id) : false;
    }),
    draw: act(() => (pen ? false : startPen())),
    fit: act(() => fit()),
    list: act(() => openList(!listOpen)),
    rename: act((one) => {
      if (!one || !kindFor(one).named) return false;
      if (listOpen) setNameAsk({ id: one.id });
      else setFocusTick((n) => n + 1);
      return true;
    }),
    relate: act(() => (selection.size === 2 ? action("relate") : false)),
    note: act(() => addNote(centreOfView())),
  });
  useKeymap("board.pen", {
    pen: act(() => penWith({ tool: "pen" })),
    marker: act(() => penWith({ tool: "marker" })),
    highlighter: act(() => penWith({ tool: "highlighter" })),
    eraser: act(() => penWith({ tool: "eraser" })),
    thinner: act(() => widthBy(-1)),
    thicker: act(() => widthBy(1)),
  }, { active: !!pen });
  // The palette (ctrl+K) offers the board's own doings, with their keys.
  useCommands(t("on the board"), doc ? [
    { id: "note", label: t("a note"), key: "board.note", run: () => addNote(centreOfView()) },
    { id: "page", label: t("a page"), run: () => addNote(centreOfView(), true) },
    { id: "draw", label: t("draw"), key: "board.draw", run: () => startPen() },
    { id: "sentence", label: t("start from a sentence…"), run: () => startSentence() },
    { id: "fit", label: t("fit the board"), key: "board.fit", disabled: !doc.items.length, run: fit },
  ] : []);
  const pasteRef = useRef(null);
  pasteRef.current = (e) => {
    if (typing(e) || picking || pageOpen || document.querySelector(".dialog-scrim")) return;
    const files = [...(e.clipboardData?.files || [])];
    if (files.length) { e.preventDefault(); upload(files, centreOfView()); return; }
    const text = e.clipboardData?.getData("text/plain");
    if (text && text.trim()) {
      e.preventDefault();
      const p = centreOfView();
      add(KINDS.note.create(p, { w: 240, h: 160, text: text.slice(0, 20000) }));
    }
  };
  useEffect(() => {
    const paste = (e) => pasteRef.current(e);
    window.addEventListener("paste", paste);
    return () => window.removeEventListener("paste", paste);
  }, []);
  const drop = (e) => {
    const files = [...(e.dataTransfer?.files || [])];
    if (!files.length) return;
    e.preventDefault();
    const r = holder.current.getBoundingClientRect();
    upload(files, { x: (e.clientX - r.left - view.x) / view.zoom, y: (e.clientY - r.top - view.y) / view.zoom });
  };

  // ---- menus ----
  const menuItems = () => {
    if (!menu) return [];
    if (menu.kind === "edge") {
      const e = doc.edges.find((x) => x.id === menu.id);
      return [
        { id: "name", label: t("name it…") },
        { id: "note", label: e?.note ? t("edit the note…") : t("write a note…"), desc: t("why the two are related, in markdown") },
        { id: "loose", label: e?.loose ? t("make it firm") : t("loose (dashed): reminds me of") },
        { id: "reverse", label: t("reverse it") },
        "divider",
        { id: "remove", label: t("remove the line"), key: keyOf("board", "remove"), danger: true },
      ];
    }
    if (menu.kind === "item") {
      const it = doc.items.find((x) => x.id === menu.id);
      if (!it) return [];
      if (selection.size > 1) return [
        ...makeItems(scopeOf(doc.items, selection)),
        { id: "group", label: t("group them"), key: keyOf("board", "group") },
        ...(selection.size === 2 ? [{ id: "relate", label: t("relate them"), key: keyOf("board", "relate") }] : []),
        { id: "move", label: t("move to board…") },
        { id: "copy", label: t("copy to board…") },
        "divider",
        { id: "remove", label: t("remove {n}", { n: selection.size }), key: keyOf("board", "remove"), danger: true },
      ];
      const kind = kindFor(it);
      const group = it.group && doc.items.find((x) => x.id === it.group);
      return [
        ...(menu.fromList ? [{ id: "show", label: t("show on the board"), key: "dbl-click" }] : []),
        ...makeItems(scopeOf(doc.items, new Set([it.id]))),
        ...(kind.writes ? [{ id: "edit", label: it.page ? t("open") : t("write"), key: keyOf("board", "write") }] : []),
        ...(kind.opens ? [{ id: "edit", label: t("colours…"), key: keyOf("board", "write") }] : []),
        ...(kind.named ? [{ id: "rename", label: t("name it…") }] : []),
        ...(kind.menu ? kind.menu(it) : []),
        ...(kind.container ? [{ id: "ungroup", label: t("ungroup"), key: keyOf("board", "ungroup") }]
          : [{ id: "front", label: t("bring to front") }, { id: "back", label: t("send to back") }]),
        ...(group ? [{ id: "out", label: t("take out of {name}", { name: nameOf(group) }) }] : []),
        { id: "move", label: t("move to board…") },
        { id: "copy", label: t("copy to board…") },
        "divider",
        { id: "remove", label: kind.container ? t("remove the {kind}, keep what is in it", { kind: tw(kind.label) }) : t("remove from the board"), key: keyOf("board", "remove"), danger: true },
      ];
    }
    return [
      ...ADDS.map((a) => ({ id: a.id, label: tw(a.here), ...(a.key ? { key: a.key } : {}) })),
      "divider",
      { id: "fit", label: t("fit the board"), key: keyOf("board", "fit"), disabled: !doc.items.length },
    ];
  };
  // The make section of a thing's or a selection's menu, for what the scope holds.
  const makeItems = (scope) => {
    const has = (what) => reading(scope.things, what).length > 0;
    const words = has("notes") || has("pictures") || !!scope.group?.name;
    const items = [
      ...(has("pictures") ? [{ id: "make-catalog", label: t("add to the catalog…"), desc: t("a character, an asset or a background") }] : []),
      ...(words ? [{ id: "make-prompts", label: t("prompts…"), desc: t("written from it into a generate tab") }] : []),
      ...(has("colours") || has("pictures") ? [{ id: "make-palette", label: t("palette for generate"), desc: t("the active tab's, switched on") }] : []),
      ...(has("pictures") ? [{ id: "describe", label: t("describe the pictures"), desc: t("a note under each") }] : []),
    ];
    return items.length ? [...items, "divider"] : [];
  };
  const pickMenu = (id) => {
    const m = menu;
    setMenu(null);
    if (id.startsWith("make-") || id === "describe") {
      const scope = scopeOf(docRef.current.items, selection.size > 1 ? selection : new Set([m.id]));
      if (id === "make-prompts") setMaking({ what: "prompts", scope });
      else if (id === "make-catalog") setMaking({ what: "catalog", scope });
      else if (id === "make-palette") giveColours(scope);
      else describeAll(scope);
      return;
    }
    if (m.kind === "edge") {
      if (id === "name") setFocusTick((n) => n + 1);
      else if (id === "note") startEdgeNote(m.id);
      else if (id === "loose") patchEdge(m.id, { loose: !doc.edges.find((e) => e.id === m.id)?.loose });
      else action(id);
      return;
    }
    if (m.kind === "item") {
      const it = doc.items.find((x) => x.id === m.id);
      if (kindFor(it).act?.(id, it, { patch: (patch) => patchItem(m.id, patch), coloursFrom: () => coloursFrom(it), draw: () => startPen(m.id) })) return;
      if (id === "move" || id === "copy") setAsking({ what: "send", copy: id === "copy", ids: selection.size > 1 ? selection : new Set([m.id]) });
      else if (id === "edit") startEdit(m.id);
      else if (id === "rename") { if (m.fromList && listOpen) setNameAsk({ id: m.id }); else setFocusTick((n) => n + 1); }
      else if (id === "ungroup") ungroup(m.id);
      else if (id === "front") toFront(m.id);
      else if (id === "back") toBack(m.id);
      else if (id === "out") moveInto(m.id, null);
      else if (id === "show") frameRow(m.id);
      else action(id);
      return;
    }
    if (id === "fit") fit();
    else putAt(id, m.point);
  };

  // ---- links from notes ----
  const named = useMemo(() => {
    const map = new Map();
    for (const it of doc?.items || []) {
      const kind = kindFor(it);
      const name = nameOf(it).trim().toLowerCase();
      if (name && (kind.named || kind.writes) && !map.has(name)) map.set(name, it);
    }
    return map;
  }, [doc]);
  const mdFor = (item) => ({
    onToggle: (line) => patchItem(item.id, { text: toggleTodo(item.text, line) }),
    link: (name) => {
      const found = named.get(name.toLowerCase());
      return found && found.id !== item.id ? { title: t("show {name} on the board", { name }), onOpen: () => show(found) } : null;
    },
  });

  if (failed) return html`<div class="bd-place"><p class="hint">${t("the board could not be read: {why}", { why: failed })}</p></div>`;
  if (!doc) return html`<${Loading}>${t("reading the board…")}<//>`;
  const one = selection.size === 1 ? doc.items.find((it) => selection.has(it.id)) : null;
  // Things are being ticked for the sentence writer: the board's own clicks, bar and menus wait.
  const ticking = making?.what === "sentence" && making.picking;
  // The page open in its drawer, while it is still a page on this board (undo or "make it a note" closes it).
  const openPage = pageOpen ? doc.items.find((it) => it.id === pageOpen && it.page) : null;
  const openSwatch = pageOpen ? doc.items.find((it) => it.id === pageOpen && kindFor(it).opens) : null;
  const saidSaving = saving === "saving" ? t("saving…") : saving === "failed" ? t("not saved") : t("saved");
  // What the board itself made waits in generate: "10 prompts from 2 groups wait there".
  const promptLinks = doc.items.filter((it) => (it.made || []).some((m) => m.kind === "prompts"));
  const madeCount = promptLinks.flatMap((it) => it.made.filter((m) => m.kind === "prompts"))
    .reduce((n, m) => n + (parseInt(m.label, 10) || 0), 0);
  const handoff = madeCount
    ? t("{prompts} from {things} wait there", { prompts: tn(madeCount, "{n} prompt", "{n} prompts"),
      things: promptLinks.every(isContainer) ? tn(promptLinks.length, "{n} group", "{n} groups") : tn(promptLinks.length, "{n} thing", "{n} things") })
    : handoffNote;
  const groupsCount = doc.items.filter(isContainer).length;

  return html`<div class="bd-place">
    <${BoardTabs} list=${list} onPick=${pickBoard} onMenu=${(id, at) => setTabMenu({ id, at })} />
    <input type="file" ref=${zipInput} hidden accept=".smidjaboard,.zip,application/zip" aria-label=${t("a board file to bring back")}
      onChange=${(e) => { importBoard(e.currentTarget.files?.[0]); e.currentTarget.value = ""; }} />
    <${PageHead} title=${t("board")} count=${doc.items.length ? `${tn(doc.items.length - groupsCount, "{n} thing", "{n} things")} · ${tn(groupsCount, "{n} group", "{n} groups")}` : t("empty")}
      hint=${doc.edges.length ? tn(doc.edges.length, "{n} relation", "{n} relations") : t("the game's ideas, before anything is made")}
      aside=${html`<span class=${"hint bd-saved" + (saving === "failed" ? " failed" : "")}>${saving === "saving" ? t("saving…") : saving === "failed" ? t("not saved") : t("saved")}</span>`} />
    <div class="bd-body">
    ${html`<${BoardList} doc=${doc} selection=${ticking ? making.reads : selection} open=${listOpen} onOpen=${openList}
      onPick=${pickRow} onShow=${frameRow} onHover=${setHover} nameAsk=${nameAsk} waiting=${!!pen}
      onRename=${(id, name) => patchItem(id, { name: name.slice(0, 120) })}
      onMenu=${(id, at) => {
        if (ticking || pen) return;
        if (!selection.has(id)) { setSelection(new Set([id])); setSelEdge(null); }
        setMenu({ kind: "item", id, at, fromList: true });
      }}
      onMoveInto=${moveInto} onRelation=${(id) => { setSelection(new Set()); setSelEdge(id); }} />`}
    <div class="bd-holder" ref=${holder} onDragOver=${(e) => { if ([...(e.dataTransfer?.types || [])].includes("Files")) e.preventDefault(); }} onDrop=${drop}>
      <${BoardCanvas} doc=${doc} view=${view} onView=${setView} selection=${ticking ? making.reads : selection} selEdge=${ticking ? null : selEdge}
        hover=${hover}
        ticking=${ticking}
        onSelect=${(ids, edge) => {
          if (ticking) { if (!edge) sentenceReads(ids); return; }
          setSelection(ids); setSelEdge(edge); if (editing && !ids.has(editing)) setEditing(null);
          if (noteEdit && edge !== noteEdit) setNoteEdit(null); }}
        editing=${editing} onEdit=${startEdit} mdFor=${mdFor}
        onNoteText=${(id, text) => patchItem(id, { text: text.slice(0, 20000) }, { history: false })}
        onBegin=${remember}
        onItems=${(map) => setDoc((d) => ({ ...d, items: d.items.map((it) => (map[it.id] ? { ...it, ...map[it.id] } : it)) }))}
        onDone=${() => setDoc((d) => ({ ...d, items: regroup(d.items) }))}
        onRelate=${relate} onMenu=${setMenu}
        onAddNote=${(p) => { const what = knob("board", "dblclick"); if (what !== "nothing") addNote(p, what === "page"); }}
        onRename=${(id) => { setSelection(new Set([id])); setSelEdge(null); setFocusTick((n) => n + 1); }}
        onEdgeLabel=${(id) => { setSelection(new Set()); setSelEdge(id); setFocusTick((n) => n + 1); }}
        noteEdit=${noteEdit} onNoteEdit=${startEdgeNote}
        onEdgeNote=${(id, note) => patchEdge(id, { note: note.slice(0, 4000) }, { history: false })}
        onMade=${followMade}
        pen=${pen} onStroke=${drawn} onErase=${rubbed} onDraw=${(id) => startPen(id)} />
      ${!doc.items.length && html`<${EmptyState} className="bd-empty" icon=${IconBoard} title=${t("What is the game about?")}
        action=${html`<${AddButtons} onAdd=${(id) => putAt(id, centreOfView())} onSentence=${() => startSentence()} />
          <span class="hint">${t("start from a sentence: the writer turns one line into a few notes and a palette to begin with")}</span>`}>
        ${t("Drop pictures here, paste one, or double-click anywhere to write a note.")}<br />
        ${t("Nothing here is a prompt yet; any of it can become one later.")}<//>`}
      ${!ticking && !pen && html`<${SelectionBar} doc=${doc} selection=${selection} selEdge=${selEdge} focusTick=${focusTick}
        onItem=${(id, patch, opts) => patchItem(id, patch, opts)} onEdge=${patchEdge} onAction=${action}
        boardColours=${penColours} />`}
      ${one && !ticking && !pen && !listOpen && html`<${Relations} doc=${doc} item=${one} onPick=${(id) => { setSelection(new Set()); setSelEdge(id); }} />`}
      ${pen
        ? html`<${PenBar} pen=${pen} colours=${penColours} onPen=${penWith} onDone=${stopPen} />`
        : html`<${BoardDock} onAdd=${(id) => putAt(id, centreOfView())} onSentence=${() => startSentence()}
          zoom=${view.zoom} onZoom=${zoomBy} onFit=${fit} canFit=${doc.items.length > 0} />`}
      <${Minimap} doc=${doc} view=${view} size=${size} onView=${setView} />
      ${openPage && html`<${PageEditor} item=${openPage} mdOpts=${mdFor(openPage)} where=${boardRow(boardId)?.name || ""}
        names=${[...named.values()].filter((it) => it.id !== openPage.id).map((it) => nameOf(it).trim())}
        colours=${boardColours(doc.items)} saving=${saidSaving}
        onText=${(text) => patchItem(openPage.id, { text: text.slice(0, 20000) }, { history: false })} onClose=${() => setPageOpen(null)} />`}
      ${openSwatch && html`<${SwatchSheet} key=${openSwatch.id} item=${openSwatch} pictures=${reading(doc.items, "pictures")}
        coloursOf=${pictureColours} saving=${saidSaving}
        onPatch=${(patch) => patchItem(openSwatch.id, patch, { history: false })} onClose=${() => setPageOpen(null)} />`}
      ${making?.what === "sentence" && html`<${SentenceDialog} doc=${doc} reads=${making.reads} onReads=${sentenceReads}
        picking=${making.picking} onPicking=${sentencePicking} onStarted=${started} onClose=${() => setMaking(null)} />`}
      ${onGenerate && html`<button type="button" class="bd-handoff" onClick=${onGenerate} title=${t("go on to generate")}>
        <span class="bd-handoff-title">${t("on to generate →")}</span><span class="hint">${handoff}</span>
      </button>`}
    </div>
    </div>
    ${pen
      ? html`<${KeyHints} scope="board.pen" lead=${[["drag", t("draw")], ["shift drag", t("a straight line")], ["alt drag", t("the eraser cuts")]]}
          keys=${[["space", t("pan")], [keyOf("board", "undo"), t("undo")], ["esc", t("done")]]} />`
      : html`<${KeyHints} scope="board" lead=${[["dbl-click", t("note")], ["ctrl V", t("paste")]]} keys=${[["drag ●", t("relate")]]} />`}
    ${menu && html`<${ContextMenu} at=${menu.at} label=${t("the board")} items=${menuItems()} onPick=${pickMenu} onClose=${() => setMenu(null)} />`}
    ${making?.what === "prompts" && html`<${PromptsDialog} doc=${doc} scope=${making.scope} tabs=${tabs} workflows=${workflows}
      onMade=${made(making.scope)} onClose=${() => setMaking(null)} />`}
    ${making?.what === "catalog" && html`<${CatalogDialog} doc=${doc} scope=${making.scope} boardId=${boardId}
      onMade=${made(making.scope)} onClose=${() => setMaking(null)} />`}
    ${tabMenu && html`<${ContextMenu} at=${tabMenu.at} label=${t("the board {name}", { name: boardRow(tabMenu.id)?.name || "" })}
      items=${tabItems(tabMenu.id)} onPick=${pickBoard} onClose=${() => setTabMenu(null)} />`}
    ${asked && asking.what === "rename" && html`<${NameDialog} title=${t("rename {name}", { name: asked.name })} value=${asked.name} yes=${t("rename")}
      onYes=${(name) => onList(api.board.rename(asked.id, name))} onClose=${() => setAsking(null)} />`}
    ${asked && asking.what === "remove" && html`<${RemoveDialog} what=${t("the board {name}", { name: asked.name })} kind=${t("board")}
      goes=${askedHere
        ? (doc.items.length ? [[t("things"), doc.items.length], [t("relations"), doc.edges.length]].filter(([, n]) => n) : undefined)
        : (asked.things ? [[t("things"), asked.things]] : undefined)}
      stays=${t("Its pictures stay on disk until the disk place prunes them; kept pictures, and what was made from it, stay.")}
      undone=${t("It can be brought back from the + new board menu.")}
      onConfirm=${() => onList(api.board.remove(asked.id))} onClose=${() => setAsking(null)} />`}
    ${asking?.what === "send" && html`<${SendDialog} list=${list} count=${carried(doc.items, asking.ids).size} copy=${asking.copy}
      onPick=${(target) => send(target, asking.ids, asking.copy)} onClose=${() => setAsking(null)} />`}
    ${picking && html`<${BoardPictureDialog} onClose=${() => setPicking(null)}
      onPicked=${(answer) => { addPicture(answer, picking); setPicking(null); }} />`}
  </div>`;
}
