// Everything the board editor (board.tsx) holds, gathered from its hooks: the document and its
// undo (board_doc.ts), the selection, the view (board_view.ts), the verbs (board_edits.ts), the pen
// (board_pen.ts), making (board_making.ts), the other boards (board_others.ts), and the place's own
// few: the picture dialog's point, the list shown or folded, the thing the list's pointer is over,
// a name the list is asked to type, and the menu open.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { pref, setPref } from "../../lib/prefs.js";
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
import type { OnList, Start } from "./board_others.js";
import type { BoardMenu } from "./board_menus.js";

// `tabs` and `workflows` are generate's, for making prompts; `onTabs(answer)` takes a change to the
// tabs, `onOpenTab(id)` opens one on its prompts, `onCatalog(kind, id)` shows a character, an asset or a background in the catalog.
export type PlaceProps = {
  onGenerate?: (() => void) | null;
  handoffNote?: string;
  tabs?: GenerateTabs | null;
  workflows?: ReadonlyArray<Workflow>;
  onTabs?: (answer: GenerateTabs) => void;
  onOpenTab?: (id: string) => void;
  onCatalog?: ((kind: string, id: string) => void) | null;
};

export type BoardEditorProps = PlaceProps & {
  boardId: string;
  list: BoardList;
  onList: OnList;
  start: Start;
  onStarted: () => void;
};

// The list of what is on the board (list.tsx), shown or folded, kept between visits; the thing
// its pointer is over, ringed on the board; a name it is asked to type (F2).
function useListState() {
  const [isListOpen, setListOpen] = useState(() => pref("board.list", true, (value) => typeof value === "boolean"));
  const openList = (isOn: boolean) => { setListOpen(isOn); setPref("board.list", isOn); };
  const [hover, setHover] = useState<string | null>(null);
  const [nameAsk, setNameAsk] = useState<{ id: string } | null>(null);
  return { isListOpen, openList, hover, setHover, nameAsk, setNameAsk };
}

// A start's things, once the board and its size are known: selected and framed.
function useStartFocus(start: Start, docs: DocState, sel: Selection, views: ViewState) {
  const focusRef = useRef(start && typeof start === "object" ? start.select : null);
  useEffect(() => {
    if (!focusRef.current || !docs.doc || !views.size.w) return;
    const ids = new Set(focusRef.current);
    focusRef.current = null;
    const things = docs.doc.items.filter((it) => ids.has(it.id));
    if (!things.length) return;
    sel.setSelection(new Set(things.map((it) => it.id)));
    views.frameThings(things);
  }, [docs.doc, views.size.w]);
}

// The board's chat in its drawer (chat.tsx): open or not, and the chat, read while it is open.
function useTalk(boardId: string) {
  const [isOpen, setOpen] = useState(false);
  const chat = useBoardChat(boardId, isOpen);
  return { isOpen, setOpen, chat };
}

export function useBoardState(props: BoardEditorProps) {
  const { boardId, list, onList, start, onStarted, tabs = null, onTabs, onOpenTab } = props;
  useEffect(() => { if (start) onStarted(); }, []);
  const sel = useSelection();
  const docs = useBoardDoc(boardId, () => sel.setEditing(null));
  const views = useBoardView(boardId, docs.doc !== null);
  const edits = useBoardEdits({ docs, sel, views });
  const pen = useBoardPen(docs, sel);
  const making = useBoardMaking({ docs, sel, views, tabs, isSentenceFirst: start === "sentence", onTabs, onOpenTab });
  const others = useOtherBoards({ boardId, list, onList, docs, sel });
  const [picking, setPicking] = useState<Point | null>(null);
  const [menu, setMenu] = useState<BoardMenu | null>(null);
  const lists = useListState();
  const talk = useTalk(boardId);
  useStartFocus(start, docs, sel, views);
  return { props, docs, sel, views, edits, pen, making, others, picking, setPicking, menu, setMenu, lists, talk };
}

export type BoardState = ReturnType<typeof useBoardState>;
