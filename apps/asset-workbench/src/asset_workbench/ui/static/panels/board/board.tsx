// The board place: the open game's ideas before anything is made (idea board canvas 2026-10-25:
// R2 + A + N + E). An endless plane of pictures (dropped, pasted, or put on from the shelf beside
// it, shelf.tsx), markdown notes (a long one is a page), colour swatches and groups, with
// named relations drawn between them (Fox Girl → favourite weapon → the sword).
//
// A game has one or more boards (multiple boards canvas 2026-10-26, A + D-F), a tab each on a
// strip like generate's (boards.tsx); things are moved or copied between them (board_others.ts). A
// board is read once and kept whole as it changes, with undo and redo (board_doc.ts). Where a board
// is looked at from is remembered per board (board_view.ts). The canvas (canvas.tsx) draws it and
// takes the pointer; the verbs are board_edits.ts's, the menus board_menus.ts's, what the controls
// do board_actions.ts's and the keys board_keys.ts's; the bar over the selection is selection_bar.tsx.
// What can be put on it, and the zoom, are in the dock at its foot (dock.tsx); while the pen is
// held (board_pen.ts) the dock is the pen's bar, and what is drawn becomes drawings (ink.tsx).
// The dashed button at its foot (handoff.tsx) carries the board on to generate: make… from the
// selection or the whole board, then the prompts that wait there.
// A group or a selection is made into things from its right-click menu (board_making.ts, make.tsx,
// canvas M): a character, prompts in a generate tab, a tab's palette; each is kept on it as a link.
// The board's chat (chat.tsx), from the head's button or alt+2, is a sheet rising at the left of
// the canvas' foot, or pinned, a band under the canvas; with ask first on, what its model
// proposes is drawn on the canvas as ghosts until it is applied (use_board_chat.ts).
// A picture that points at a library animation or sheet plays (live.tsx), on one clock for the
// board, which the head's *animate* switch stops.
// This file wires them together; the editor's parts are board_parts.tsx.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { refusedBy, useBanner } from "../../ui/banner.js";
import { CouldNotLoad, Loading } from "../../ui/empty.js";
import { errorText, t } from "../../lib/i18n.js";
import { EDGE_NOTE_MAX, NAME_MAX, TEXT_MAX } from "./model.js";
import type { BoardDoc } from "./model.js";
import { BoardCanvas } from "./canvas.js";
import { Minimap } from "../../shared/minimap.js";
import { BoardDock } from "./dock.js";
import { kindFor, nameOf, reading } from "./kinds.js";
import { PageEditor } from "./page.js";
import { SwatchSheet } from "./swatch.js";
import { boardColours } from "./swatch_model.js";
import { PenBar } from "./ink.js";
import { ChatPanel } from "./chat.js";
import { proposedOf } from "./use_board_chat.js";
import type { BoardList as BoardListAnswer } from "./boards.js";
import { Relations, BoardSelectionBar } from "./selection_bar.js";
import { BoardShelf } from "./shelf.js";
import { BoardList } from "./list.js";
import { LiveProvider } from "./live.js";
import { CastProvider } from "./character.js";
import { openPageOf, regroup } from "./board_model.js";
import { BoardHandoff } from "./handoff.js";
import type { OnList, Start } from "./board_others.js";
import { useBoardState } from "./board_state.js";
import type { BoardEditorProps, BoardState, PlaceProps } from "./board_state.js";
import { oneSelected, putInView, useBoardActions } from "./board_actions.js";
import { useBoardKeys } from "./board_keys.js";
import { useFollowedList } from "./board_sync.js";
import { BoardDialogs, BoardEmpty, BoardHead, BoardHints, addOnDoubleClick, allowDrop, dropOn, savingText } from "./board_parts.js";
import type { PartProps } from "./board_parts.js";

// Set where the catalog opens a character's board, so the place opens on it with its things selected.
let wanted: { boardId: string; ids: string[] } | null = null;
export const showOnBoard = (boardId: string, ids: string[]): void => { wanted = { boardId, ids }; };

// The place holds the game's boards and shows the active one; a board is opened afresh (its own
// undo, its own view) each time it is switched to.
export function BoardPlace(props: PlaceProps): JSX.Element {
  const showBanner = useBanner();
  const [list, setList] = useState<BoardListAnswer | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  // What a board starts with: {select: ids} selects those things and frames them (a character's
  // *open on the board*).
  const [start, setStart] = useState<Start>(() => (wanted ? { select: wanted.ids } : null));
  const read = (): void => {
    const opening = wanted;
    wanted = null;
    setFailed(null);
    (opening ? api.board.open(opening.boardId) : api.board.boards()).then(setList).catch((e) => setFailed(errorText(e)));
  };
  useEffect(read, []);
  // A change to the list: its answer, once it comes; `then` is what a new board starts with.
  const onOwnList: OnList = (answer, then = null) => answer.then((next) => { setStart(then); setList(next); return next; })
    .catch(refusedBy(showBanner));
  const onList = useFollowedList({ list, setList, onList: onOwnList });
  if (failed) return <CouldNotLoad title={t("the boards could not be read")} onRetry={read}>{failed}</CouldNotLoad>;
  if (!list) return <Loading>{t("reading the boards…")}</Loading>;
  return <BoardEditor key={list.active} {...props} boardId={list.active} list={list} onList={onList}
    start={start} onStarted={() => setStart(null)} />;
}

function BoardEditor(props: BoardEditorProps): JSX.Element {
  const board = useBoardState(props);
  const actions = useBoardActions(board);
  useBoardKeys(board, actions);
  const { doc, failed } = board.docs;
  if (failed) return <CouldNotLoad title={t("the board could not be read")} onRetry={board.docs.retry}>{failed}</CouldNotLoad>;
  if (!doc) return <Loading>{t("reading the board…")}</Loading>;
  return (
    <LiveProvider value={board.live}><CastProvider value={board.cast}>
      <div class="bd-place">
        <BoardHead board={board} doc={doc} />
        <div class="bd-body">
          <BoardRows board={board} actions={actions} doc={doc} />
          <div class="bd-main">
            <div class={"bd-holder" + (board.talk.isOpen && !board.talk.isPinned ? " bd-chat-up" : "")} ref={board.views.holderRef}
              onDragOver={allowDrop} onDrop={(e) => dropOn(board, e)}>
              <BoardPlane board={board} actions={actions} doc={doc} />
              {!doc.items.length && <BoardEmpty board={board} />}
              <BoardOver board={board} actions={actions} doc={doc} />
              <BoardSheets board={board} actions={actions} doc={doc} />
            </div>
            {board.talk.isPinned && <BoardChat board={board} doc={doc} docked />}
          </div>
          <BoardShelf board={board} doc={doc} />
        </div>
        <BoardHints board={board} />
        <BoardDialogs board={board} actions={actions} doc={doc} />
      </div>
    </CastProvider></LiveProvider>
  );
}

// The list of what is on the board, beside it.
function BoardRows({ board, actions, doc }: PartProps): JSX.Element {
  const { sel, docs, lists, pen, edits, setMenu } = board;
  const handleMenu = (id: string, at: { x: number; y: number }) => {
    if (pen.pen) return;
    if (!sel.selection.has(id)) sel.select(new Set([id]));
    setMenu({ kind: "item", id, at, fromList: true });
  };
  return (
    <BoardList doc={doc} selection={sel.selection} open={lists.isListOpen} onOpen={lists.openList}
      width={lists.listWidth} onWidth={lists.setListWidth}
      onPick={actions.pickRow} onShow={actions.frameRow} onHover={lists.setHover} nameAsk={lists.nameAsk} waiting={!!pen.pen}
      onRename={(id, name) => docs.patchItem(id, { name: name.slice(0, NAME_MAX) })} onMenu={handleMenu}
      onMoveInto={edits.moveInto} onRelation={sel.selectEdge} />
  );
}

// The canvas, with what each of its gestures does to the board.
function BoardPlane({ board, actions, doc }: PartProps): JSX.Element {
  const { sel, docs, views, edits, pen, lists, talk, setMenu } = board;
  const shown = proposedOf(doc, board.props.boardId, talk.chat.changes, talk.chat.off);
  const handleSelect = (ids: ReadonlySet<string>, edge: string | null) => {
    sel.setSelection(ids); sel.setSelEdge(edge);
    if (sel.editing && !ids.has(sel.editing)) sel.setEditing(null);
    if (sel.noteEdit && edge !== sel.noteEdit) sel.setNoteEdit(null);
  };
  return (
    <BoardCanvas doc={shown.doc} proposed={shown.ghosts} view={views.view} onView={views.setView} selection={sel.selection} selEdge={sel.selEdge}
      cast={board.cast} hover={lists.hover} changed={docs.changed} onSelect={handleSelect}
      editing={sel.editing} onEdit={edits.startEdit} mdFor={actions.mdFor}
      onNoteText={(id, text) => docs.patchItem(id, { text: text.slice(0, TEXT_MAX) }, { history: false })}
      onBegin={docs.remember}
      onItems={(frames) => docs.setDoc((was) => (was ? { ...was, items: was.items.map((it) => (frames[it.id] ? { ...it, ...frames[it.id] } : it)) } : was))}
      onDone={() => docs.setDoc((was) => (was ? { ...was, items: regroup(was.items) } : was))}
      onRelate={edits.relate} onMenu={setMenu} onAddNote={(p) => addOnDoubleClick(board, p)}
      onRename={(id) => { sel.select(new Set([id])); sel.focusName(); }}
      onEdgeLabel={(id) => { sel.selectEdge(id); sel.focusName(); }}
      noteEdit={sel.noteEdit} onNoteEdit={edits.startEdgeNote}
      onEdgeNote={(id, note) => docs.patchEdge(id, { note: note.slice(0, EDGE_NOTE_MAX) }, { history: false })}
      onMade={actions.followMade}
      pen={pen.pen} onStroke={pen.drawn} onErase={pen.rubbed} onDraw={(id) => pen.startPen(id)} />
  );
}

// What floats over the canvas: the selection's bar and relations, the dock or the pen's bar, and the map,
// which folds away while the shelf stands beside the board.
function BoardOver({ board, actions, doc }: PartProps): JSX.Element {
  const { sel, docs, views, pen, lists } = board;
  const isFree = !pen.pen;
  const one = oneSelected(board);
  return (
    <>
      {isFree && <BoardSelectionBar doc={doc} selection={sel.selection} selEdge={sel.selEdge} focusTick={sel.focusTick}
        onItem={docs.patchItem} onEdge={docs.patchEdge} onAction={actions.action} boardColours={pen.penColours}
        onPut={board.edits.addAll} onMake={actions.make} onCatalog={board.props.onCatalog} />}
      {one && isFree && !lists.isListOpen && <Relations doc={doc} item={one} onPick={sel.selectEdge} />}
      {pen.pen
        ? <PenBar pen={pen.pen} colours={pen.penColours} onPen={pen.penWith} onDone={pen.stopPen} />
        : <BoardDock onAdd={(id) => putInView(board, id)} chat={{ isShown: board.talk.isShown, onToggle: board.talk.toggle }}
          zoom={views.view.zoom} onZoom={views.zoomBy} onFit={() => views.fit(doc.items)} canFit={doc.items.length > 0} isShelfOpen={board.shelf.isOpen} />}
      {!board.shelf.isOpen && <Minimap frames={doc.items} view={views.view} size={views.size} label={t("the whole board")} onView={views.setView} />}
    </>
  );
}

// What opens over the board: the chat's sheet (unpinned; hidden while a page or a swatch is open),
// a page in its drawer, a swatch in its sheet, and the hand-off at the foot (handoff.tsx).
function BoardSheets({ board, actions, doc }: PartProps): JSX.Element {
  const { talk, sel } = board;
  return (
    <>
      {!talk.isPinned && <BoardChat board={board} doc={doc} open={talk.isOpen && !sel.pageOpen} />}
      <OpenSheet board={board} actions={actions} doc={doc} />
      <BoardHandoff board={board} actions={actions} doc={doc} />
    </>
  );
}

type BoardChatProps = { board: BoardState; doc: BoardDoc; open?: boolean; docked?: boolean };

// The chat, a sheet shown while `open` or the pinned band under the canvas (`docked`), reading the
// board as its proposal would leave it.
function BoardChat({ board, doc, open, docked }: BoardChatProps): JSX.Element {
  const { props, talk, sel, lists } = board;
  return <ChatPanel chat={talk.chat} open={open} docked={docked} isPinned={talk.isPinned} onPin={talk.flipPin} onClose={talk.close}
    doc={proposedOf(doc, props.boardId, talk.chat.changes, talk.chat.off).doc} selection={sel.selection} onSelection={sel.setSelection} onHover={lists.setHover} />;
}

// The page open in its drawer, or the swatch open in its sheet, while it is still one on this board
// (undo or "make it a note" closes it).
function OpenSheet({ board, actions, doc }: PartProps): JSX.Element | null {
  const { sel, docs, edits, others, props } = board;
  const close = () => sel.setPageOpen(null);
  const page = openPageOf(doc, sel.pageOpen);
  if (page) {
    return <PageEditor item={page} mdOpts={actions.mdFor(page)} where={others.boardRow(props.boardId)?.name || ""}
      names={[...actions.named.values()].filter((it) => it.id !== page.id).map((it) => nameOf(it).trim())}
      colours={boardColours(doc.items)} saving={savingText(board)}
      onText={(text) => docs.patchItem(page.id, { text: text.slice(0, TEXT_MAX) }, { history: false })} onClose={close} />;
  }
  const swatch = swatchOf(doc, sel.pageOpen);
  if (!swatch) return null;
  return <SwatchSheet key={swatch.id} item={swatch} pictures={reading(doc.items, "pictures", board.cast)} coloursOf={edits.pictureColours}
    saving={savingText(board)} onPatch={(patch) => docs.patchItem(swatch.id, patch, { history: false })} onClose={close} />;
}

// The swatch `id` names, when it opens in a sheet.
function swatchOf(doc: BoardDoc, id: string | null) {
  const found = id ? doc.items.find((it) => it.id === id && kindFor(it).opens) : undefined;
  return found?.kind === "swatch" ? found : undefined;
}
