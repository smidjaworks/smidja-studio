"use strict";

// The board place: the open game's ideas before anything is made (idea board canvas 2026-10-25:
// R2 + A + N + E). An endless plane of pictures (dropped, pasted, or chosen from the renders, the
// library or the disk), markdown notes (a long one is a page), colour swatches and groups, with
// named relations drawn between them (Fox Girl → favourite weapon → the sword).
//
// A game has one or more boards (multiple boards canvas 2026-10-26, A + D-F), a tab each on a
// strip like generate's (board_boards.js); things are moved or copied between them. A board is
// read once and kept whole as it changes (`PUT /board/boards/{id}.json`, a moment after the last
// change); undo and redo go back through the changes made since it was opened. Where a board is
// looked at from is remembered per board. The canvas (board_canvas.js) draws it and takes
// the pointer; this file holds the document, the menus, the keys and the bar over the selection.
// "on to generate" at its foot goes on to the next place of the flow, as generate's goes to compose.
// A group or a selection is made into things from its right-click menu (board_make.js, canvas M):
// a character, prompts in a generate tab, a tab's palette; each is kept on it as a link.

import { useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { plural } from "../lib/format.js";
import { useKeys } from "../lib/keys.js";
import { pref, setPref } from "../lib/prefs.js";
import { titleOf, toggleTodo } from "../lib/markdown.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { ColorBox, ComboBox, ContextMenu, KeyHints, MenuButton, Segmented, Switch, TextField } from "../ui/components.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { Loading } from "../ui/empty.js";
import { PageHead } from "../ui/page_head.js";
import { IconBoard, IconPlus } from "../ui/icons.js";
import { readImageFile } from "../shared/picker.js";
import { PicturePicker, rememberPicture } from "../shared/picturepicker.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { isSendable, sourceOf } from "../shared/sources.js";
import { BoardCanvas, Minimap, ZOOM_MAX, ZOOM_MIN } from "./board_canvas.js";
import { RELATIONS, bounds, coloursOf, fitted, groupAt, membersOf, nameOf, newId, pictureUrl } from "./board_model.js";
import { CharacterDialog, PromptsDialog, SentenceDialog, describePictures, handPalette, paletteOf, scopeOf } from "./board_make.js";
import { BoardTabs, NameDialog, SendDialog, carried, parcel } from "./board_boards.js";

// The first board's view is `board.view`, as it was before there were several; another's `board.view.<id>`.
const viewPref = (id) => (id === "1" ? "board.view" : `board.view.${id}`);
const UNDO_MS = 8000;
const HISTORY = 100;
const SAVE_AFTER = 500;

const typing = (e) => /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;

// Each item's group, from where it now sits: the smallest group holding its centre.
function regroup(items) {
  return items.map((it) => {
    if (it.kind === "group") return it;
    const g = groupAt(items, it);
    if ((g?.id || null) === (it.group || null)) return it;
    const { group, ...rest } = it;
    return g ? { ...rest, group: g.id } : rest;
  });
}

// The picture dialog: the shared picker; `onPicked(answer)` once the board has the picture.
function BoardPictureDialog({ onPicked, onClose }) {
  const showBanner = useBanner();
  const [picked, setPicked] = useState(null);
  const [busy, setBusy] = useState(false);
  const put = (choice) => {
    if (!choice || busy) return;
    setBusy(true);
    const body = isSendable(choice.kind) ? { [sourceOf(choice).field]: choice.id } : { upload: { name: choice.name, data: choice.data } };
    api.board.picture(body)
      .then((answer) => { rememberPicture(choice); onPicked(answer); })
      .catch((e) => { showBanner.error(e); setBusy(false); });
  };
  return html`<${Dialog} size="large" className="bd-picture" label="a picture for the board" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title="a picture for the board" disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      <${PicturePicker} picked=${picked} onPick=${setPicked} onUse=${(p) => { setPicked(p); put(p); }} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${!picked || busy} onClick=${() => put(picked)}>
        ${busy ? "putting it on…" : "put it on the board"}</button>
    </div>
  <//>`;
}

// What can be done to the one thing selected, or to a relation, in a bar over the board.
function SelectionBar({ doc, selection, selEdge, focusTick, onItem, onEdge, onAction }) {
  // Naming asked for (a new group, a new relation, a double-click on a name): its field takes the keys.
  const field = useRef(null);
  useEffect(() => { if (focusTick > 0) field.current?.querySelector("input")?.focus(); }, [focusTick]);
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  const edge = selEdge ? doc.edges.find((e) => e.id === selEdge) : null;
  if (edge) {
    const from = byId.get(edge.from);
    const to = byId.get(edge.to);
    return html`<div class="bd-bar" onPointerDown=${(e) => e.stopPropagation()}>
      <span class="hint">${nameOf(from, titleOf)} →</span>
      <span class="bd-bar-field" ref=${field}>
        <${ComboBox} label="what it is to it" value=${edge.label} placeholder="name it: favourite weapon, lives in…"
          options=${RELATIONS} onInput=${(e) => onEdge(edge.id, { label: e.currentTarget.value.slice(0, 80) })} />
      </span>
      <span class="hint">→ ${nameOf(to, titleOf)}</span>
      <${Switch} label="loose" title="dashed: reminds me of, left out when making" checked=${!!edge.loose}
        onChange=${() => onEdge(edge.id, { loose: !edge.loose })} />
      <button type="button" class="btn text small" onClick=${() => onAction("reverse")}>reverse</button>
      <button type="button" class="btn text small danger" onClick=${() => onAction("remove")}>remove</button>
    </div>`;
  }
  if (selection.size > 1) {
    const two = selection.size === 2;
    return html`<div class="bd-bar" onPointerDown=${(e) => e.stopPropagation()}>
      <span class="hint">${selection.size} selected</span>
      <button type="button" class="btn tonal small" onClick=${() => onAction("group")}>group them <kbd>ctrl G</kbd></button>
      ${two && html`<button type="button" class="btn tonal small" onClick=${() => onAction("relate")}>relate them <kbd>L</kbd></button>`}
      <button type="button" class="btn text small danger" onClick=${() => onAction("remove")}>remove</button>
    </div>`;
  }
  const it = selection.size === 1 ? byId.get([...selection][0]) : null;
  if (!it) return null;
  const nameField = html`<span class="bd-bar-field" ref=${field}>
    <${TextField} bare ariaLabel="name" value=${it.name || ""} placeholder=${it.kind === "group" ? "name the group" : "name it"}
      maxLength=${120} onInput=${(e) => onItem(it.id, { name: e.currentTarget.value })}
      onEnter=${(e) => e.currentTarget.blur()} /></span>`;
  return html`<div class="bd-bar" onPointerDown=${(e) => e.stopPropagation()}>
    ${it.kind === "group" && html`<span class="hint">group · ${plural(membersOf(doc.items, it.id).length, "thing")}</span>${nameField}`}
    ${it.kind === "picture" && html`<span class="hint">picture</span>${nameField}
      <button type="button" class="btn tonal small" onClick=${() => onAction("colours")}>its colours</button>`}
    ${it.kind === "note" && html`
      <${Segmented} label="note or page" value=${it.page ? "page" : "note"} options=${[["note", "note"], ["page", "page"]]}
        onChange=${(v) => onItem(it.id, { page: v === "page" || undefined, ...(v === "page" && it.w < 420 ? { w: 520, h: 420 } : {}) })} />
      <button type="button" class="btn tonal small" onClick=${() => onAction("edit")}>write <kbd>enter</kbd></button>`}
    ${it.kind === "swatch" && html`<span class="hint">colours</span>
      ${it.colours.map((c, i) => html`<${ColorBox} key=${i} label=${`colour ${i + 1}`} value=${c}
        onInput=${(e) => onItem(it.id, { colours: it.colours.map((x, j) => (j === i ? e.currentTarget.value : x)) })} />`)}
      <button type="button" class="icon-btn" title="add a colour" aria-label="add a colour" disabled=${it.colours.length >= 16}
        onClick=${() => onItem(it.id, { colours: [...it.colours, it.colours[it.colours.length - 1] || "#f08a4b"], w: Math.max(it.w, (it.colours.length + 1) * 30 + 16) })}>
        <${IconPlus} size="md" /></button>
      ${it.colours.length > 0 && html`<button type="button" class="btn text small" onClick=${() => onItem(it.id, { colours: it.colours.slice(0, -1) })}>take the last off</button>`}`}
  </div>`;
}

// The relations of the one thing selected, both ways, in the board's corner.
function Relations({ doc, item, onPick }) {
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  const mine = doc.edges.filter((e) => e.from === item.id || e.to === item.id);
  if (!mine.length) return null;
  return html`<div class="bd-relations" onPointerDown=${(e) => e.stopPropagation()}>
    <div class="bd-relations-head"><b>${nameOf(item, titleOf)}</b> <span class="hint">${plural(mine.length, "relation")}</span></div>
    ${mine.map((e) => {
      const out = e.from === item.id;
      const other = byId.get(out ? e.to : e.from);
      return html`<button type="button" key=${e.id} class=${"bd-relation" + (e.loose ? " loose" : "")} onClick=${() => onPick(e.id)}>
        <span class="hint">${out ? "" : "← "}${e.label || "related"}${out ? " →" : ""}</span><span>${nameOf(other, titleOf)}</span>
      </button>`;
    })}
  </div>`;
}

// `tabs` and `workflows` are generate's, for making prompts; `onTabs(answer)` takes a change to the
// tabs, `onOpenTab(id)` opens one on its prompts, `onCharacter(id)` shows a character in the catalog.
// The place holds the game's boards and shows the active one; a board is opened afresh (its own
// undo, its own view) each time it is switched to.
export function BoardPlace(props) {
  const showBanner = useBanner();
  const [list, setList] = useState(null);
  const [failed, setFailed] = useState(null);
  // What a board just made starts with: "sentence" opens the sentence dialog on it.
  const [start, setStart] = useState(null);
  useEffect(() => { api.board.boards().then(setList).catch((e) => setFailed(e.message)); }, []);
  // A change to the list: its answer, once it comes; `then` is what a new board starts with.
  const onList = (answer, then = null) => answer.then((next) => { setStart(then); setList(next); return next; })
    .catch((e) => { showBanner.error(e); return false; });
  if (failed) return html`<div class="bd-place"><p class="hint">the boards could not be read: ${failed}</p></div>`;
  if (!list) return html`<${Loading} />`;
  return html`<${BoardEditor} key=${list.active} ...${props} boardId=${list.active} list=${list} onList=${onList}
    start=${start} onStarted=${() => setStart(null)} />`;
}

function BoardEditor({ boardId, list, onList, start, onStarted, onGenerate, handoffNote, tabs = null, workflows = [], onTabs, onOpenTab, onCharacter }) {
  const showBanner = useBanner();
  const track = useProgress();
  const [doc, setDoc] = useState(null);
  const [failed, setFailed] = useState(null);
  const [saving, setSaving] = useState("saved");
  const [view, setView] = useState(() => pref(viewPref(boardId), { x: 80, y: 60, zoom: 1 }, (v) => v && typeof v.zoom === "number"));
  const [selection, setSelection] = useState(new Set());
  const [selEdge, setSelEdge] = useState(null);
  const [editing, setEditing] = useState(null);
  const [menu, setMenu] = useState(null);
  const [tabMenu, setTabMenu] = useState(null);
  const [picking, setPicking] = useState(null);
  // A make dialog: { what: "prompts" | "character" | "sentence", scope }.
  const [making, setMaking] = useState(() => (start === "sentence" ? { what: "sentence" } : null));
  // A question about the boards: { what: "rename" | "remove" | "send", copy?, ids? }.
  const [asking, setAsking] = useState(null);
  const [focusTick, setFocusTick] = useState(0);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const docRef = useRef(null);
  docRef.current = doc;
  const past = useRef([]);
  const future = useRef([]);
  const loaded = useRef(false);
  const holder = useRef(null);
  const alive = useRef(true);

  useEffect(() => {
    if (start) onStarted();
    api.board.read(boardId).then((d) => { setDoc(d); }).catch((e) => setFailed(e.message));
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
      api.board.save(boardId, body).then(() => setSaving("saved")).catch((e) => { setSaving("failed"); showBanner.error(e); });
    }, SAVE_AFTER);
    return () => clearTimeout(timer);
  }, [doc]);
  useEffect(() => () => { if (pending.current) api.board.save(boardId, pending.current).catch(() => {}); }, []);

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
  const patchEdge = (id, patch) => change((d) => ({ ...d, edges: d.edges.map((e) => {
    if (e.id !== id) return e;
    const next = { ...e, ...patch };
    if (!next.loose) delete next.loose;
    return next;
  }) }));

  const centreOfView = () => ({ x: (size.w / 2 - view.x) / view.zoom, y: (size.h / 2 - view.y) / view.zoom });
  const add = (item, { select = true } = {}) => {
    change((d) => ({ ...d, items: regroup([...d.items, item]) }));
    if (select) { setSelection(new Set([item.id])); setSelEdge(null); }
  };
  const addNote = (p, page = false) => {
    const item = { id: newId(), kind: "note", x: Math.round(p.x), y: Math.round(p.y), w: page ? 520 : 220, h: page ? 420 : 140, text: "", ...(page ? { page: true } : {}) };
    add(item);
    setEditing(item.id);
  };
  const addPicture = (answer, p) => {
    const { w, h } = fitted(answer.w, answer.h);
    add({ id: newId(), kind: "picture", x: Math.round(p.x - w / 2), y: Math.round(p.y - h / 2), w, h, source: answer.source, name: answer.name || "" });
  };
  const addSwatch = (p, colours = []) => add({ id: newId(), kind: "swatch", x: Math.round(p.x), y: Math.round(p.y),
    w: Math.max(120, colours.length * 30 + 16), h: 46, colours });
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
    const chosen = docRef.current.items.filter((it) => selection.has(it.id) && it.kind !== "group");
    const b = bounds(chosen);
    if (!b) return;
    const item = { id: newId(), kind: "group", x: b.x - 24, y: b.y - 44, w: b.w + 48, h: b.h + 68, name: "" };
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
  const coloursFrom = (item) => coloursOf(pictureUrl(item, 200))
    .then((colours) => addSwatch({ x: item.x, y: item.y + item.h + 16 }, colours))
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
    if (link.kind === "character") showBanner.done(`made ${link.label}; it is in the catalog`);
    else if (thenOpen && onOpenTab) onOpenTab(link.tab);
    else showBanner.done(`wrote ${link.label}; they wait in generate`);
  };
  const giveColours = (scope) => {
    const colours = paletteOf(docRef.current, scope);
    const pictures = scope.things.filter((t) => t.kind === "picture");
    const from = colours.length ? Promise.resolve(colours)
      : Promise.all(pictures.slice(0, 4).map((p) => coloursOf(pictureUrl(p, 200)))).then((all) => [...new Set(all.flat())].slice(0, 16));
    from.then((list) => {
      if (!list.length) { showBanner.error("there are no colours here: add a swatch or a picture"); return; }
      const link = handPalette(tabs, list);
      keepMade(scope.owners, link);
      showBanner(`${list.length} colours are the palette of generate's tab ${link.tab} now, switched on`);
    }).catch((e) => showBanner.error(e));
  };
  // "describe the pictures": what the describe pipeline sees, as a note under each picture.
  const describeAll = (scope) => {
    const pictures = scope.things.filter((t) => t.kind === "picture");
    describePictures(track, pictures).then((said) => {
      const notes = pictures.filter((p) => said[p.id]).map((p) => ({ id: newId(), kind: "note", x: p.x, y: p.y + p.h + 28,
        w: Math.max(220, p.w), h: 140, text: said[p.id] }));
      if (notes.length) change((d) => ({ ...d, items: regroup([...d.items, ...notes]) }));
    }).catch((e) => { if (!e.cancelled) showBanner.error(e); });
  };
  // "start from a sentence": the writer's notes three to a row, its palette under them, all selected.
  const started = ({ notes, colours }) => {
    setMaking(null);
    const p = centreOfView();
    const w = 260;
    const across = Math.min(3, notes.length);
    const left = Math.round(p.x - (across * (w + 24)) / 2);
    const top = Math.round(p.y - 160);
    const placed = notes.map((n, i) => ({ id: newId(), kind: "note", x: left + (i % 3) * (w + 24), y: top + Math.floor(i / 3) * 200,
      w, h: 176, text: (n.title ? `## ${n.title}\n\n` : "") + n.text }));
    const rows = Math.ceil(notes.length / 3);
    const swatch = colours.length ? [{ id: newId(), kind: "swatch", x: left, y: top + rows * 200, w: Math.max(120, colours.length * 30 + 16), h: 46, colours }] : [];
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
    return made.then((id) => { to = id; return api.board.read(id); })
      .then((there) => {
        added = parcel(here, taking, there);
        return api.board.save(to, { items: [...there.items, ...added.items], edges: [...there.edges, ...added.edges] });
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
        const name = next.boards.find((b) => b.id === to)?.name || "the board";
        const fresh = new Set(added.items.map((it) => it.id));
        const undoSend = () => {
          api.board.read(to)
            .then((there) => api.board.save(to, { items: there.items.filter((it) => !fresh.has(it.id)),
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
              return api.board.read(boardId).then((d) => api.board.save(boardId, { items: [...d.items, ...gone], edges: [...d.edges, ...left] }));
            })
            .then(() => api.board.boards()).then((again) => onList(Promise.resolve(again)))
            .catch((e) => showBanner.error(e));
        };
        showBanner.done(`${copy ? "copied" : "moved"} ${plural(taking.size, "thing")} to ${name}`,
          { ms: UNDO_MS, action: { label: "undo", onClick: undoSend } });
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
  };
  // A tab's right-click: what can be done to that board.
  const tabItems = (id) => [
    { id: "rename:" + id, label: "rename…" },
    { id: "duplicate:" + id, label: "duplicate", desc: "its things and relations" },
    "divider",
    { id: "remove:" + id, label: "remove…", danger: true, disabled: list.boards.length < 2 },
  ];
  const asked = asking && (asking.what === "rename" || asking.what === "remove") ? boardRow(asking.id) : null;
  const askedHere = asked && asked.id === boardId;

  const followMade = (item, link) => {
    if (link.kind === "character") { if (onCharacter) onCharacter(link.ref); }
    else if (link.tab && onOpenTab) onOpenTab(link.tab);
  };

  const toFront = (id) => change((d) => {
    const it = d.items.find((x) => x.id === id);
    return { ...d, items: [...d.items.filter((x) => x.id !== id), it] };
  });
  const fit = () => {
    const b = bounds(docRef.current.items);
    if (!b || !size.w) return;
    const zoom = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Math.min((size.w - 80) / b.w, (size.h - 80) / b.h, 1.5)));
    setView({ zoom, x: (size.w - b.w * zoom) / 2 - b.x * zoom, y: (size.h - b.h * zoom) / 2 - b.y * zoom });
  };
  const show = (item) => {
    setSelection(new Set([item.id]));
    setSelEdge(null);
    setView((v) => ({ ...v, x: size.w / 2 - (item.x + item.w / 2) * v.zoom, y: size.h / 2 - (item.y + item.h / 2) * v.zoom }));
  };
  const startEdit = (id) => { if (id) remember(); setEditing(id); };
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
    else if (what === "colours" && one?.kind === "picture") coloursFrom(one);
    else if (what === "edit" && one?.kind === "note") startEdit(one.id);
  };

  // ---- keys, paste, drop ----
  useKeys((e, key) => {
    if (!doc || picking || menu || tabMenu || making || asking) return false;
    const ctrl = e.ctrlKey || e.metaKey;
    const one = selection.size === 1 ? docRef.current.items.find((it) => selection.has(it.id)) : null;
    if (ctrl && key === "z") { if (e.shiftKey) redo(); else undo(); }
    else if (ctrl && key === "y") redo();
    else if (ctrl && key === "g") { if (e.shiftKey) { if (one?.kind === "group") ungroup(one.id); } else groupSelected(); }
    else if (ctrl && key === "a") setSelection(new Set(docRef.current.items.map((it) => it.id)));
    else if (key === "delete" || key === "backspace") removeSelected();
    else if (key === "escape" && (selection.size || selEdge)) { setSelection(new Set()); setSelEdge(null); }
    else if (key === "enter" && one?.kind === "note") startEdit(one.id);
    else if (!ctrl && key === "f") fit();
    else if (!ctrl && key === "l" && selection.size === 2) action("relate");
    else if (!ctrl && key === "n") addNote(centreOfView());
    else return false;
    e.preventDefault();
    return true;
  });
  const pasteRef = useRef(null);
  pasteRef.current = (e) => {
    if (typing(e) || picking || document.querySelector(".dialog-scrim")) return;
    const files = [...(e.clipboardData?.files || [])];
    if (files.length) { e.preventDefault(); upload(files, centreOfView()); return; }
    const text = e.clipboardData?.getData("text/plain");
    if (text && text.trim()) {
      e.preventDefault();
      const p = centreOfView();
      add({ id: newId(), kind: "note", x: Math.round(p.x), y: Math.round(p.y), w: 240, h: 160, text: text.slice(0, 20000) });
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
        { id: "name", label: "name it…" },
        { id: "loose", label: e?.loose ? "make it firm" : "loose (dashed): reminds me of" },
        { id: "reverse", label: "reverse it" },
        "divider",
        { id: "remove", label: "remove the line", key: "del", danger: true },
      ];
    }
    if (menu.kind === "item") {
      const it = doc.items.find((x) => x.id === menu.id);
      if (!it) return [];
      if (selection.size > 1) return [
        ...makeItems(scopeOf(doc.items, selection)),
        { id: "group", label: "group them", key: "ctrl G" },
        ...(selection.size === 2 ? [{ id: "relate", label: "relate them", key: "L" }] : []),
        { id: "move", label: "move to board…" },
        { id: "copy", label: "copy to board…" },
        "divider",
        { id: "remove", label: `remove ${selection.size}`, key: "del", danger: true },
      ];
      return [
        ...makeItems(scopeOf(doc.items, new Set([it.id]))),
        ...(it.kind === "note" ? [{ id: "edit", label: "write", key: "enter" }, { id: "page", label: it.page ? "make it a note" : "make it a page" }] : []),
        ...(it.kind === "group" || it.kind === "picture" ? [{ id: "rename", label: "name it…" }] : []),
        ...(it.kind === "picture" ? [{ id: "colours", label: "its colours, as a swatch" }] : []),
        ...(it.kind === "group" ? [{ id: "ungroup", label: "ungroup", key: "ctrl shift G" }] : []),
        ...(it.kind !== "group" ? [{ id: "front", label: "bring to front" }] : []),
        { id: "move", label: "move to board…" },
        { id: "copy", label: "copy to board…" },
        "divider",
        { id: "remove", label: it.kind === "group" ? "remove the group, keep what is in it" : "remove from the board", key: "del", danger: true },
      ];
    }
    return [
      { id: "note", label: "note here", key: "dbl-click" },
      { id: "page", label: "page here" },
      { id: "pictures", label: "pictures here…" },
      { id: "swatch", label: "colours here" },
      "divider",
      { id: "fit", label: "fit the board", key: "F", disabled: !doc.items.length },
    ];
  };
  // The make section of a thing's or a selection's menu, for what the scope holds.
  const makeItems = (scope) => {
    const has = (kind) => scope.things.some((t) => t.kind === kind);
    const words = has("note") || has("picture") || !!scope.group?.name;
    const items = [
      ...(has("picture") ? [{ id: "make-character", label: "character in the catalog…", desc: "its pictures, one the portrait" }] : []),
      ...(words ? [{ id: "make-prompts", label: "prompts…", desc: "written from it into a generate tab" }] : []),
      ...(has("swatch") || has("picture") ? [{ id: "make-palette", label: "palette for generate", desc: "the active tab's, switched on" }] : []),
      ...(has("picture") ? [{ id: "describe", label: "describe the pictures", desc: "a note under each" }] : []),
    ];
    return items.length ? [...items, "divider"] : [];
  };
  const pickMenu = (id) => {
    const m = menu;
    setMenu(null);
    if (id.startsWith("make-") || id === "describe") {
      const scope = scopeOf(docRef.current.items, selection.size > 1 ? selection : new Set([m.id]));
      if (id === "make-prompts") setMaking({ what: "prompts", scope });
      else if (id === "make-character") setMaking({ what: "character", scope });
      else if (id === "make-palette") giveColours(scope);
      else describeAll(scope);
      return;
    }
    if (m.kind === "edge") {
      if (id === "name") setFocusTick((n) => n + 1);
      else if (id === "loose") patchEdge(m.id, { loose: !doc.edges.find((e) => e.id === m.id)?.loose });
      else action(id);
      return;
    }
    if (m.kind === "item") {
      const it = doc.items.find((x) => x.id === m.id);
      if (id === "move" || id === "copy") setAsking({ what: "send", copy: id === "copy", ids: selection.size > 1 ? selection : new Set([m.id]) });
      else if (id === "edit") startEdit(m.id);
      else if (id === "page") patchItem(m.id, { page: it.page ? undefined : true, ...(!it.page && it.w < 420 ? { w: 520, h: 420 } : {}) });
      else if (id === "rename") setFocusTick((n) => n + 1);
      else if (id === "ungroup") ungroup(m.id);
      else if (id === "front") toFront(m.id);
      else action(id);
      return;
    }
    if (id === "note") addNote(m.point);
    else if (id === "page") addNote(m.point, true);
    else if (id === "pictures") setPicking(m.point);
    else if (id === "swatch") addSwatch(m.point, ["#f08a4b"]);
    else if (id === "fit") fit();
  };
  const addItems = [
    { id: "note", label: "note", desc: "markdown; double-click the board" },
    { id: "page", label: "page", desc: "a long note: the design doc" },
    { id: "pictures", label: "pictures…", desc: "renders, the library or a file; or drop or paste them" },
    { id: "swatch", label: "colours", desc: "a swatch of colours" },
  ];
  const pickAdd = (id) => {
    const p = centreOfView();
    if (id === "note") addNote(p);
    else if (id === "page") addNote(p, true);
    else if (id === "pictures") setPicking(p);
    else if (id === "swatch") addSwatch(p, ["#f08a4b"]);
  };

  // ---- links from notes ----
  const named = useMemo(() => {
    const map = new Map();
    for (const it of doc?.items || []) {
      const name = nameOf(it, titleOf).trim().toLowerCase();
      if (name && it.kind !== "swatch" && !map.has(name)) map.set(name, it);
    }
    return map;
  }, [doc]);
  const mdFor = (item) => ({
    onToggle: (line) => patchItem(item.id, { text: toggleTodo(item.text, line) }),
    link: (name) => {
      const found = named.get(name.toLowerCase());
      return found && found.id !== item.id ? { title: `show ${name} on the board`, onOpen: () => show(found) } : null;
    },
  });

  if (failed) return html`<div class="bd-place"><p class="hint">the board could not be read: ${failed}</p></div>`;
  if (!doc) return html`<${Loading} />`;
  const one = selection.size === 1 ? doc.items.find((it) => selection.has(it.id)) : null;
  // What the board itself made waits in generate: "10 prompts from 2 groups wait there".
  const promptLinks = doc.items.filter((it) => (it.made || []).some((m) => m.kind === "prompts"));
  const madeCount = promptLinks.flatMap((it) => it.made.filter((m) => m.kind === "prompts"))
    .reduce((n, m) => n + (parseInt(m.label, 10) || 0), 0);
  const handoff = madeCount
    ? `${plural(madeCount, "prompt")} from ${plural(promptLinks.length, promptLinks.every((it) => it.kind === "group") ? "group" : "thing")} wait there`
    : handoffNote;
  const groupsCount = doc.items.filter((it) => it.kind === "group").length;

  return html`<div class="bd-place">
    <${BoardTabs} list=${list} onPick=${pickBoard} onMenu=${(id, at) => setTabMenu({ id, at })} />
    <${PageHead} title="board" count=${doc.items.length ? `${plural(doc.items.length - groupsCount, "thing")} · ${plural(groupsCount, "group")}` : "empty"}
      hint=${doc.edges.length ? plural(doc.edges.length, "relation") : "the game's ideas, before anything is made"}>
      <${MenuButton} label="+ add" caret title="add to the board"
        items=${addItems} onPick=${pickAdd} />
      <span class="grow"></span>
      <span class=${"hint bd-saved" + (saving === "failed" ? " failed" : "")}>${saving === "saving" ? "saving…" : saving === "failed" ? "not saved" : "saved"}</span>
      <div class="bd-zoom" role="group" aria-label="zoom">
        <button type="button" class="btn tonal small" aria-label="zoom out" onClick=${() => zoomBy(1 / 1.25)}>−</button>
        <span class="mono">${Math.round(view.zoom * 100)}%</span>
        <button type="button" class="btn tonal small" aria-label="zoom in" onClick=${() => zoomBy(1.25)}>+</button>
        <button type="button" class="btn tonal small" disabled=${!doc.items.length} onClick=${fit}>fit</button>
      </div>
    <//>
    <div class="bd-holder" ref=${holder} onDragOver=${(e) => { if ([...(e.dataTransfer?.types || [])].includes("Files")) e.preventDefault(); }} onDrop=${drop}>
      <${BoardCanvas} doc=${doc} view=${view} onView=${setView} selection=${selection} selEdge=${selEdge}
        onSelect=${(ids, edge) => { setSelection(ids); setSelEdge(edge); if (editing && !ids.has(editing)) setEditing(null); }}
        editing=${editing} onEdit=${startEdit} mdFor=${mdFor}
        onNoteText=${(id, text) => patchItem(id, { text: text.slice(0, 20000) }, { history: false })}
        onBegin=${remember}
        onItems=${(map) => setDoc((d) => ({ ...d, items: d.items.map((it) => (map[it.id] ? { ...it, ...map[it.id] } : it)) }))}
        onDone=${() => setDoc((d) => ({ ...d, items: regroup(d.items) }))}
        onRelate=${relate} onMenu=${setMenu} onAddNote=${(p) => addNote(p)}
        onRename=${(id) => { setSelection(new Set([id])); setSelEdge(null); setFocusTick((n) => n + 1); }}
        onEdgeLabel=${(id) => { setSelection(new Set()); setSelEdge(id); setFocusTick((n) => n + 1); }}
        onMade=${followMade} />
      ${!doc.items.length && html`<div class="bd-empty">
        <${IconBoard} size=${20} />
        <b>What is the game about?</b>
        <span class="hint">Drop pictures here, paste one, or double-click anywhere to write a note.<br />
          Nothing here is a prompt yet; any of it can become one later.</span>
        <span class="bd-empty-actions">
          <button type="button" class="btn tonal" onClick=${() => setPicking(centreOfView())}>+ pictures…</button>
          <button type="button" class="btn tonal" onClick=${() => addNote(centreOfView())}>+ note</button>
          <button type="button" class="btn tonal" onClick=${() => addNote(centreOfView(), true)}>+ page</button>
          <button type="button" class="btn filled" onClick=${() => setMaking({ what: "sentence" })}>start from a sentence…</button>
        </span>
        <span class="hint">start from a sentence: the writer turns one line into a few notes and a palette to begin with</span>
      </div>`}
      <${SelectionBar} doc=${doc} selection=${selection} selEdge=${selEdge} focusTick=${focusTick}
        onItem=${(id, patch) => patchItem(id, patch)} onEdge=${patchEdge} onAction=${action} />
      ${one && html`<${Relations} doc=${doc} item=${one} onPick=${(id) => { setSelection(new Set()); setSelEdge(id); }} />`}
      <${Minimap} doc=${doc} view=${view} size=${size} onView=${setView} />
      ${onGenerate && html`<button type="button" class="bd-handoff" onClick=${onGenerate} title="go on to generate">
        <span class="bd-handoff-title">on to generate →</span><span class="hint">${handoff}</span>
      </button>`}
    </div>
    <${KeyHints} keys=${[["dbl-click", "note"], ["ctrl V", "paste"], ["ctrl G", "group"], ["L", "relate two"], ["drag ●", "relate"],
      ["del", "remove"], ["ctrl Z", "undo"], ["space", "pan"], ["F", "fit"]]} />
    ${menu && html`<${ContextMenu} at=${menu.at} label="the board" items=${menuItems()} onPick=${pickMenu} onClose=${() => setMenu(null)} />`}
    ${making?.what === "prompts" && html`<${PromptsDialog} doc=${doc} scope=${making.scope} tabs=${tabs} workflows=${workflows}
      onMade=${made(making.scope)} onClose=${() => setMaking(null)} />`}
    ${making?.what === "character" && html`<${CharacterDialog} doc=${doc} scope=${making.scope}
      onMade=${made(making.scope)} onClose=${() => setMaking(null)} />`}
    ${making?.what === "sentence" && html`<${SentenceDialog} onStarted=${started} onClose=${() => setMaking(null)} />`}
    ${tabMenu && html`<${ContextMenu} at=${tabMenu.at} label=${`the board ${boardRow(tabMenu.id)?.name || ""}`}
      items=${tabItems(tabMenu.id)} onPick=${pickBoard} onClose=${() => setTabMenu(null)} />`}
    ${asked && asking.what === "rename" && html`<${NameDialog} title=${`rename ${asked.name}`} value=${asked.name} yes="rename"
      onYes=${(name) => onList(api.board.rename(asked.id, name))} onClose=${() => setAsking(null)} />`}
    ${asked && asking.what === "remove" && html`<${RemoveDialog} what=${`the board ${asked.name}`} kind="board"
      goes=${askedHere
        ? (doc.items.length ? [["things", doc.items.length], ["relations", doc.edges.length]].filter(([, n]) => n) : undefined)
        : (asked.things ? [["things", asked.things]] : undefined)}
      stays="Its pictures stay on disk until the disk place prunes them; library pictures, and what was made from it, stay."
      undone="It can be brought back from the + new board menu."
      onConfirm=${() => onList(api.board.remove(asked.id))} onClose=${() => setAsking(null)} />`}
    ${asking?.what === "send" && html`<${SendDialog} list=${list} count=${carried(doc.items, asking.ids).size} copy=${asking.copy}
      onPick=${(target) => send(target, asking.ids, asking.copy)} onClose=${() => setAsking(null)} />`}
    ${picking && html`<${BoardPictureDialog} onClose=${() => setPicking(null)}
      onPicked=${(answer) => { addPicture(answer, picking); setPicking(null); }} />`}
  </div>`;
}
