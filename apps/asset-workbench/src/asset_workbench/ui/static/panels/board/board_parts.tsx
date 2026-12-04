// The board editor's parts (board.tsx): its head (the boards' tabs, the file input a board comes
// back from, the page head with what it holds and whether it is saved), the canvas with what floats
// over it, the key hints, and the menus and dialogs it opens.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { keyOf } from "../../lib/keymap.js";
import { knob } from "../../lib/knobs.js";
import { dragsFiles } from "../../lib/hooks.js";
import { usePlaceStatus } from "../../lib/place_status.js";
import { KeyHints } from "../../ui/key_hints.js";
import { ContextMenu } from "../../ui/menus.js";
import { EmptyState } from "../../ui/empty.js";
import { PageHead } from "../../ui/page_head.js";
import { IconBoard } from "../../ui/icons.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { NameDialog } from "../../shared/name_dialog.js";
import { SavePaletteDialog } from "../../shared/saved_palettes.js";
import { namedColoursOf, scopeName } from "./making.js";
import { t, tn, tw } from "../../lib/i18n.js";
import type { BoardDoc } from "./model.js";
import { isContainer } from "./kinds.js";
import { BoardTabs, SendDialog, carried } from "./boards.js";
import { AddButtons } from "./dock.js";
import { CatalogDialog } from "./make.js";
import { LiveSwitch } from "./live.js";
import { ADDS } from "./kinds.js";
import { menuItems } from "./board_menus.js";
import { showChat, putInView } from "./board_actions.js";
import type { BoardActions } from "./board_actions.js";
import { tabItems } from "./board_others.js";
import { leavesLine } from "./board_model.js";
import { BoardExportDialog } from "./export_dialog.js";
import type { BoardState } from "./board_state.js";

export type PartProps = { board: BoardState; actions: BoardActions; doc: BoardDoc };

// What the board's save says: saved, saving…, offline (the changes kept, sent again), not saved.
export function savingText(board: BoardState): string {
  const { saving } = board.docs;
  if (saving === "saving") return t("saving…");
  if (saving === "offline") return t("offline · kept, retrying");
  return saving === "failed" ? t("not saved") : t("saved");
}

export function BoardHead({ board, doc }: PartProps): JSX.Element {
  const { others, docs, props } = board;
  const groups = doc.items.filter(isContainer).length;
  const selected = board.sel.selection.size;
  usePlaceStatus([tn(doc.items.length - groups, "{n} thing", "{n} things"), selected > 0 && tn(selected, "{n} selected", "{n} selected")]);
  return (
    <>
      <BoardTabs list={props.list} onPick={others.pickBoard} onMenu={(id, at) => others.setTabMenu({ id, at })} />
      {others.zipInput}
      <PageHead title={t("board")} count={doc.items.length ? `${tn(doc.items.length - groups, "{n} thing", "{n} things")} · ${tn(groups, "{n} group", "{n} groups")}` : t("empty")}
        hint={doc.edges.length ? tn(doc.edges.length, "{n} relation", "{n} relations") : t("the game's ideas, before anything is made")}
        aside={<>
          <LiveSwitch live={board.live} />
          <button type="button" class="btn text small" title={t("this board as one file: a board file, a board zip or markdown")}
            onClick={() => others.setAsking({ what: "export", id: props.boardId })}>{t("export…")}</button>
          <span class={"hint bd-saved" + (docs.saving === "failed" || docs.saving === "offline" ? " " + docs.saving : "")}>{savingText(board)}</span>
        </>} />
    </>
  );
}

// The empty board: what it is about, the adds, and the chat while it is on.
export function BoardEmpty({ board }: PartProps): JSX.Element {
  return (
    <EmptyState className="bd-empty" icon={IconBoard} title={t("what is the game about?")}
      action={<>
        <AddButtons onAdd={(id) => putInView(board, id)} onChat={() => showChat(board)} />
      </>}>
      {t("Drop pictures here, paste one, or double-click anywhere to write a note.")}<br />
      {t("Nothing here is a prompt yet; any of it can become one later.")}
    </EmptyState>
  );
}

// A drop of files on the board: pictures where they were let go.
export function dropOn(board: BoardState, e: DragEvent): void {
  const files = [...(e.dataTransfer?.files || [])];
  if (!files.length) return;
  e.preventDefault();
  board.edits.upload(files, board.views.pointAt(e.clientX, e.clientY));
}

export const allowDrop = (e: DragEvent): void => { if (dragsFiles(e)) e.preventDefault(); };

// A double-click on the plane adds what settings › behaviour says: a note, a page or nothing.
export function addOnDoubleClick(board: BoardState, point: { x: number; y: number }): void {
  const what = knob<string>("board", "dblclick");
  if (what !== "nothing") board.edits.addNote(point, what === "page");
}

export function BoardHints({ board }: { board: BoardState }): JSX.Element {
  return board.pen.pen
    ? <KeyHints scope="board.pen" lead={[["drag", t("draw")], ["shift drag", t("a straight line")], ["alt drag", t("the eraser cuts")]]}
      keys={[["space", t("pan")], [keyOf("board", "undo"), t("undo")], ["esc", t("done")]]} />
    : <KeyHints scope="board" lead={[["dbl-click", t("note")], ["ctrl V", t("paste")]]} keys={[["drag ●", t("relate")]]} />;
}

// The board's questions: rename or remove a board (one there is in the list).
function BoardQuestions({ board, doc }: PartProps): JSX.Element | null {
  const { others, props } = board;
  const asking = others.asking;
  const asked = asking && (asking.what === "rename" || asking.what === "remove") ? others.boardRow(asking.id) : null;
  if (!asking || !asked) return null;
  const isHere = asked.id === props.boardId;
  if (asking.what === "rename") {
    return <NameDialog title={t("rename {name}", { name: asked.name })} value={asked.name} yes={t("rename")}
      onYes={(name) => props.onList(api.board.rename(asked.id, name))} onClose={() => others.setAsking(null)} />;
  }
  const here: [string, number][] = [[t("things"), doc.items.length], [t("relations"), doc.edges.length]];
  const goes: [string, number][] | undefined = isHere
    ? (doc.items.length ? here.filter(([, n]) => n) : undefined)
    : (asked.things ? [[t("things"), asked.things]] : undefined);
  return <RemoveDialog what={t("the board {name}", { name: asked.name })} kind={t("board")} goes={goes}
    stays={t("Its pictures stay on disk until the disk place prunes them; kept pictures, and what was made from it, stay.")}
    undone={t("It can be brought back from the + new board menu.")}
    onConfirm={() => props.onList(api.board.remove(asked.id))} onClose={() => others.setAsking(null)} />;
}

// "export the board", for the board shown or another tab's: of another the page knows only how
// many things it holds.
function BoardExport({ board, doc }: PartProps): JSX.Element | null {
  const { others, props } = board;
  const asking = others.asking;
  const asked = asking?.what === "export" ? others.boardRow(asking.id) : null;
  if (!asked) return null;
  const leaves = asked.id === props.boardId ? leavesLine(doc) : tn(asked.things, "{n} thing", "{n} things");
  return <BoardExportDialog name={asked.name} leaves={leaves} onExport={(format) => others.exportBoard(asked.id, format)}
    onClose={() => others.setAsking(null)} />;
}

// The menus and dialogs over the board: its context menu, the make dialogs, a tab's menu, the
// boards' questions, where things are sent, the picture dialog.
export function BoardDialogs({ board, actions, doc }: PartProps): JSX.Element {
  const { props, sel, menu, setMenu, making, others, picking, setPicking, edits } = board;
  const asking = others.asking;
  const opened = making.making;
  const Picker = picking && ADDS.find((add) => add.id === picking.id)?.Dialog;
  return (
    <>
      {menu && <ContextMenu at={menu.at} label={t("the board")} items={menuItems(menu, doc, sel.selection, board.cast)} onPick={actions.pickMenu} onClose={() => setMenu(null)} />}
      {opened?.what === "catalog" && <CatalogDialog doc={doc} scope={opened.scope} boardId={props.boardId}
        onMade={making.made(opened.scope)} onClose={() => making.setMaking(null)} />}
      {opened?.what === "saved-palette" && <SavePaletteDialog colours={namedColoursOf(opened.scope, board.cast)} madeFrom="board swatches"
        value={scopeName(opened.scope)} onClose={() => making.setMaking(null)} />}
      {others.tabMenu && <ContextMenu at={others.tabMenu.at} label={t("the board {name}", { name: others.boardRow(others.tabMenu.id)?.name || "" })}
        items={tabItems(others.tabMenu.id, props.list.boards.length >= 2)} onPick={others.pickBoard} onClose={() => others.setTabMenu(null)} />}
      <BoardQuestions board={board} actions={actions} doc={doc} />
      <BoardExport board={board} actions={actions} doc={doc} />
      {asking?.what === "send" && <SendDialog list={props.list} count={carried(doc.items, asking.ids).size} copy={asking.copy}
        onPick={(target) => others.send(target, asking.ids, asking.copy)} onClose={() => others.setAsking(null)} />}
      {picking && Picker && <Picker at={picking.at} things={doc.items} cast={board.cast} onClose={() => setPicking(null)}
        onPut={(item) => { edits.add(item, picking.isFree ? { near: picking.at } : {}); setPicking(null); }} />}
    </>
  );
}
