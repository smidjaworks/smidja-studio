// Everything the board editor (board.tsx) holds, gathered from its hooks: the document and its
// undo (board_doc.ts), the selection, the view (board_view.ts), the verbs (board_edits.ts), the pen
// (board_pen.ts), making (board_making.ts), the other boards (board_others.ts), the chat open or
// pinned, and the place's own few: the picture dialog's point, the list shown or folded, the thing
// the list's pointer is over, a name the list is asked to type, and the menu open.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { pref, setPref, usePref } from "../../lib/prefs.js";
import type { Point } from "./model.js";
import type { BoardList } from "./boards.js";
import type { GenerateTabs } from "./make.js";
import type { Workflow } from "../../shared/pipelines_model.js";
import { useBoardDoc, useSelection } from "./board_doc.js";
import type { DocState, Selection } from "./board_doc.js";
import { useBoardView } from "./board_view.js";
import type { ViewState } from "./board_view.js";
import { useBoardEdits } from "./board_edits.js";
import { useBoardPen } from "./board_pen.js";
import { useBoardMaking } from "./board_making.js";
import { useOtherBoards } from "./board_others.js";
import { useBoardChat } from "./use_board_chat.js";
import { useBoardLive } from "./live.js";
import type { OpenSet } from "./live.js";
import { kindFor } from "./kinds.js";
import type { OnCatalog } from "./kinds.js";
import { hasCards, useBoardCast, useCastLinks, useCastNames } from "./cast.js";
import type { Cast } from "./cast.js";
import type { OnList, Start } from "./board_others.js";
import type { BoardMenu } from "./board_menus.js";

// `tabs` and `workflows` are generate's, for making prompts; `onTabs(answer)` takes a change to the
// tabs, `onOpenTab(id)` opens one on its prompts, `onCatalog(kind, id)` shows a character, an asset or a background in the catalog,
// `onOpenSet(madeOn, step)` opens the frame set a sheet or an animation on the board was saved from.
export type PlaceProps = {
  onGenerate?: (() => void) | null;
  tabs?: GenerateTabs | null;
  workflows?: ReadonlyArray<Workflow>;
  onTabs?: (answer: GenerateTabs) => void;
  onOpenTab?: (id: string) => void;
  onCatalog?: OnCatalog | null;
  onOpenSet?: OpenSet | null;
};

export type BoardEditorProps = PlaceProps & {
  boardId: string;
  list: BoardList;
  onList: OnList;
  start: Start;
  onStarted: () => void;
};

// The list of what is on the board (list.tsx), shown or folded, kept between visits; its width
// dragged to (null: it follows the screen), kept for every game; the thing its pointer is over,
// ringed on the board; a name it is asked to type (F2).
function useListState() {
  const [isListOpen, setListOpen] = useState(() => pref("board.list", true, (value) => typeof value === "boolean"));
  const openList = (isOn: boolean) => { setListOpen(isOn); setPref("board.list", isOn); };
  const [listWidth, setListWidth] = usePref<number | null>("board.list.width", null, { scope: "global", valid: (value) => typeof value === "number" });
  const [hover, setHover] = useState<string | null>(null);
  const [nameAsk, setNameAsk] = useState<{ id: string } | null>(null);
  return { isListOpen, openList, listWidth, setListWidth, hover, setHover, nameAsk, setNameAsk };
}

// A start's things, once the board and its size are known: selected and framed.
function useStartFocus(start: Start, docs: DocState, sel: Selection, views: ViewState) {
  const focusRef = useRef(start && typeof start === "object" ? start.select : null);
  useEffect(() => {
    if (!focusRef.current || !docs.doc || !views.size.width) return;
    const ids = new Set(focusRef.current);
    focusRef.current = null;
    const things = docs.doc.items.filter((it) => ids.has(it.id));
    if (!things.length) return;
    sel.setSelection(new Set(things.map((it) => it.id)));
    views.frameThings(things);
  }, [docs.doc, views.size.width]);
}

// The board's chat (chat.tsx): a sheet rising at the canvas' foot, closed on each visit, or pinned,
// a band under the canvas, kept between visits (every game, as the activity rail's pin is). The
// chat itself is read each time it shows.
const CHAT_PIN_PREF = "board.chat.pinned";

function useTalk(boardId: string) {
  const [isOpen, setOpen] = useState(false);
  const [isPinned, setPinned] = useState(() => pref(CHAT_PIN_PREF, false, (value) => typeof value === "boolean"));
  const isShown = isPinned || isOpen;
  const chat = useBoardChat(boardId, isShown);
  const setPin = (next: boolean) => { setPinned(next); setPref(CHAT_PIN_PREF, next, { scope: "global" }); };
  return {
    isOpen, isPinned, isShown, chat, setOpen,
    // The head's button and its key: pinned, they undock and close it; else they open or close the drawer.
    toggle: () => { if (isPinned) { setPin(false); setOpen(false); } else setOpen(!isOpen); },
    // Its ×: the column unpins back to a closed drawer; the drawer closes.
    close: () => { if (isPinned) setPin(false); else setOpen(false); },
    // Its pin: the drawer docks; the column becomes a drawer again, closed.
    flipPin: () => { setPin(!isPinned); setOpen(false); },
  };
}

// A thing as tall as its content (kinds.tsx, `tall`: a character's card) keeps that height in
// the document, so its outline, its relations, a group round it, the minimap and an export all
// see it as it is drawn. Set quietly (no step of undo) whenever the things or the catalog change.
function useContentHeights(docs: DocState, cast: Cast) {
  const items = docs.doc?.items;
  useEffect(() => {
    for (const it of items ?? []) {
      const h = kindFor(it).tall?.(it, cast);
      if (h != null && h !== it.h) docs.patchItem(it.id, { h }, { history: false });
    }
  }, [items, cast.data, cast.matrix]);
}

export function useBoardState(props: BoardEditorProps) {
  const { boardId, list, onList, start, onStarted, tabs = null, onTabs, onOpenTab } = props;
  useEffect(() => { if (start) onStarted(); }, []);
  const sel = useSelection();
  const docs = useBoardDoc(boardId, () => sel.setEditing(null));
  const views = useBoardView(boardId, docs.doc !== null);
  const edits = useBoardEdits({ docs, sel, views });
  const pen = useBoardPen(docs, sel);
  // The catalog, read while the board holds a character's card (cast.ts), before what reads it.
  const cast = useBoardCast(hasCards(docs.doc?.items));
  const making = useBoardMaking({ boardId, workflows: props.workflows ?? [], docs, cast, tabs, onTabs, onOpenTab });
  const others = useOtherBoards({ boardId, list, onList, docs, sel });
  // An add's dialog (kinds.tsx, `Dialog`: the picture dialog, the sounds), open for a point: the
  // board menu's, or (`isFree`) the middle of the view, from the dock. `id` is the add's.
  const [picking, setPicking] = useState<{ id: string; at: Point; isFree: boolean } | null>(null);
  const [menu, setMenu] = useState<BoardMenu | null>(null);
  const lists = useListState();
  const talk = useTalk(boardId);
  // What plays on the board (live.tsx): one clock, the head's switch.
  const live = useBoardLive(!!docs.doc?.items.some((it) => kindFor(it).plays?.(it)), props.onOpenSet ?? null);
  // The cards' names and the catalog's links to this board follow the catalog.
  useCastNames(docs.doc?.items, cast, docs.patchItem);
  useCastLinks(boardId, docs.doc?.items, cast);
  useContentHeights(docs, cast);
  useStartFocus(start, docs, sel, views);
  return { props, docs, sel, views, edits, pen, making, others, picking, setPicking, menu, setMenu, lists, talk, live, cast };
}

export type BoardState = ReturnType<typeof useBoardState>;
