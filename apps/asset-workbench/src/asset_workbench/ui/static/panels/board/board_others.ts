// The game's other boards, from the board shown (board.tsx, multiple boards canvas 2026-10-26):
// a tab's doings (open, bring back, new, duplicate, rename, remove, export… (asked in
// export_dialog.tsx), import), and what is selected moved or copied to another board, or a new one. The toast's undo
// takes it off there and, moved, puts it back here.

import { useState } from "../../vendor/hooks.module.js";
import { useFileInput } from "../../ui/file_input.js";
import * as api from "../../lib/api.js";
import { saveBlob } from "../../lib/download.js";
import { useBanner, workingWhile } from "../../ui/banner.js";
import { readImageFile } from "../../shared/picker.js";
import { t, tn } from "../../lib/i18n.js";
import { changeBoard, readBoard } from "./ink_model.js";
import type { Op } from "../../lib/sync/ops.js";
import type { BoardDoc } from "./model.js";
import { carried, parcel } from "./boards.js";
import type { BoardList, SendTarget } from "./boards.js";
import { regroup, without } from "./board_model.js";
import type { DocState, Selection } from "./board_doc.js";

const UNDO_MS = 8000;
// A new board; one sent without a name the server names (`board N`), hence the cast.
const newBoard = (body: Partial<BodyOf<"newBoard">>) => api.board.create(body as BodyOf<"newBoard">);

// What a board's export is called after its name, by its format (exports/board/ on the server).
const FILE_OF: Record<string, string> = { smidjaboard: ".smidjaboard", board: ".zip", markdown: "-markdown.zip" };
// The file a board named `name` leaves as, in a format.
export const exportFile = (name: string | undefined, format: string): string =>
  `${(name || "board").replace(/[^\w.-]+/g, "_")}${FILE_OF[format]}`;

// A change to the list: its answer, once it comes; `then` is what a new board starts with.
export type OnList = (answer: Promise<BoardList>, then?: Start) => Promise<BoardList | false>;
// What a board starts with: {select: ids} selects those things and frames them (a character's
// *open on the board*).
export type Start = { select: string[] } | null;

// A question about the boards: rename, remove or export a board (in which format), or send
// things to another.
export type Asking = { what: "rename" | "remove" | "export"; id: string } | { what: "send"; copy: boolean; ids: ReadonlySet<string> };

type OthersOptions = { boardId: string; list: BoardList; onList: OnList; docs: DocState; sel: Selection };

// The things sent put back here (moved, not copied), with their relations to what is still here.
function putBack(doc: BoardDoc, gone: BoardDoc["items"], left: BoardDoc["edges"]): BoardDoc {
  const have = new Set([...doc.items, ...gone].map((it) => it.id));
  return { items: regroup([...doc.items, ...gone]), edges: [...doc.edges, ...left.filter((e) => have.has(e.from) && have.has(e.to))] };
}

type Sent = { to: string; here: BoardDoc; taking: Set<string>; fresh: Set<string>; copy: boolean };

// Things and relations put on a board, after what it holds.
const putsOf = (doc: BoardDoc): Op[] => [
  ...doc.items.map((it): Op => ({ op: "put", coll: "items", id: it.id, entity: it })),
  ...doc.edges.map((e): Op => ({ op: "put", coll: "edges", id: e.id, entity: e })),
];
// Things taken off a board; their relations go with them.
const dropsOf = (ids: Iterable<string>): Op[] => [...ids].map((id) => ({ op: "drop", coll: "items", id }));

// The send's undo: what arrived there taken off, and, moved, put back here (or into this board's
// file when the place has been left).
function useUndoSend({ boardId, onList, docs }: OthersOptions) {
  const showBanner = useBanner();
  return ({ to, here, taking, fresh, copy }: Sent) => () => {
    const gone = here.items.filter((it) => taking.has(it.id));
    const left = here.edges.filter((e) => taking.has(e.from) || taking.has(e.to));
    changeBoard(to, dropsOf(fresh), { items: [], edges: [] })
      .then((): Promise<unknown> | null => {
        if (copy) return null;
        if (docs.isAliveRef.current) { docs.change((doc) => putBack(doc, gone, left)); return null; }
        const back = { items: gone, edges: left };
        return changeBoard(boardId, putsOf(back), back);
      })
      .then(() => api.board.boards()).then((again) => onList(Promise.resolve(again)))
      .catch((e) => showBanner.error(e));
  };
}

// What is selected (a group with what it holds) goes to another board, or a new one, and leaves
// this one unless copied.
function useSend(options: OthersOptions) {
  const { boardId, onList, docs, sel } = options;
  const showBanner = useBanner();
  const undoOf = useUndoSend(options);
  return (target: SendTarget, ids: ReadonlySet<string>, copy: boolean) => {
    const here = docs.current();
    const taking = carried(here.items, ids);
    // A new board is made the active one; this one stays shown until the things are there.
    const madeId = target.id ? Promise.resolve(target.id)
      : newBoard({ name: target.name }).then((next) => api.board.open(boardId).then(() => next.active));
    let to = "";
    let added: BoardDoc = { items: [], edges: [] };
    return madeId.then((id) => { to = id; return readBoard(id); })
      .then((there) => {
        added = parcel(here, taking, there);
        return changeBoard(to, putsOf(added), added);
      })
      .then(() => api.board.boards())
      .then((next) => {
        if (!copy) { docs.change((doc) => without(doc, taking)); sel.setSelection(new Set()); }
        onList(Promise.resolve(next));
        const board = next.boards.find((b) => b.id === to)?.name || t("the board");
        const things = tn(taking.size, "{n} thing", "{n} things");
        const fresh = new Set(added.items.map((it) => it.id));
        showBanner.done((copy ? t("copied {things} to {board}", { things, board }) : t("moved {things} to {board}", { things, board })),
          { ms: UNDO_MS, action: { label: t("undo"), onClick: undoOf({ to, here, taking, fresh, copy }) } });
      });
  };
}

// A board as one file, downloaded (a zip, whatever it is called); this board's change not yet
// sent is kept first. "from a board file…": the .smidjaboard or board zip chosen comes back as a
// new board, the one shown.
function useBoardFiles({ boardId, list, onList, docs }: OthersOptions) {
  const showBanner = useBanner();
  const exportBoard = (id: string, format: string) => {
    const row = list.boards.find((b) => b.id === id);
    const kept = id === boardId ? docs.flush() : Promise.resolve();
    workingWhile(showBanner, t("exporting {name}…", { name: row?.name || t("the board") }), kept.then(() => api.board.exportZip(id, format)))
      .then((blob) => {
        const file = exportFile(row?.name, format);
        saveBlob(blob, file);
        showBanner.done(t("exported {name} as {file}", { name: row?.name || t("the board"), file }));
      })
      .catch((e) => showBanner.error(e));
  };
  const importBoard = (file: File) => {
    const brought = readImageFile(file) // any file: its bytes as base64
      .then(({ name, data }) => onList(api.board.importZip(name, data)));
    workingWhile(showBanner, t("bringing back {name}…", { name: file.name }), brought)
      .then((next) => { if (next) showBanner.done(t("brought back {name}", { name: next.boards.find((b) => b.id === next.active)?.name || t("the board") })); })
      .catch((e) => showBanner.error(e));
  };
  const zip = useFileInput(([file]) => importBoard(file), { accept: ".smidjaboard,.zip,application/zip", label: t("a board file to bring back") });
  return { zipInput: zip.input, chooseZip: zip.choose, exportBoard };
}

export function useOtherBoards(options: OthersOptions) {
  const { boardId, list, onList } = options;
  const [asking, setAsking] = useState<Asking | null>(null);
  const [tabMenu, setTabMenu] = useState<{ id: string; at: { x: number; y: number } } | null>(null);
  const files = useBoardFiles(options);
  const boardRow = (id: string) => list.boards.find((b) => b.id === id);
  const pickBoard = (id: string) => {
    const [what, of] = id.split(":");
    if (what === "open") onList(api.board.open(of));
    else if (what === "back") onList(api.board.bringBack(of));
    else if (what === "new") onList(newBoard({}));
    else if (what === "duplicate") onList(newBoard({ copy_of: of || boardId }));
    else if (what === "rename" || what === "remove" || what === "export") setAsking({ what, id: of });
    else if (what === "import") files.chooseZip();
  };
  return { asking, setAsking, tabMenu, setTabMenu, boardRow, pickBoard, send: useSend(options), ...files };
}

export type OtherBoards = ReturnType<typeof useOtherBoards>;

// A tab's right-click: what can be done to that board.
export const tabItems = (id: string, canRemove: boolean): MenuItem[] => [
  { id: "rename:" + id, label: t("rename…") },
  { id: "duplicate:" + id, label: t("duplicate"), desc: t("its things and relations") },
  { id: "export:" + id, label: t("export…"), desc: t("as a board file, a board zip or markdown") },
  "divider",
  { id: "remove:" + id, label: t("remove…"), danger: true, disabled: !canRemove },
];
