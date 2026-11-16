// Importing into the assets (import canvas 2026-11-15): files chosen, dropped on the place or
// pasted are read and sent in turns, kept at once, and said in a toast; with settings › assets'
// *list the files first* on they are listed in a dialog instead (import_dialog.tsx), which
// imports what it is told to. A turn that fails, or a stop asked from the jobs bar, ends the
// import there: what the turns before it brought in is said and shown all the same. The rules
// and the words are import_model.ts.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { filesOf } from "../../lib/hooks.js";
import { isTyping } from "../../lib/keys.js";
import { t } from "../../lib/i18n.js";
import { beginWork } from "../../state/page_work.js";
import { readImageFile } from "../../shared/picker_disk.js";
import { IMPORT_EVENT, takeImportAsk } from "./import_ask.js";
import { TURN, leftText, refusalOf, saidOf, turnsOf } from "./import_model.js";
import type { ImportedFile, KindId, Sent } from "./import_model.js";
import type { AssetsList } from "./use_assets_list.js";

export type ImportWays = { kinds: KindId[]; listFirst: boolean };
type Upload = BodyOf<"importAssets">["files"][number];
type Send = (files: Upload[]) => Promise<Answer<"importAssets">>;

const unreadable = (file: File): ImportedFile => ({
  name: file.name, outcome: "refused",
  error: { code: "library.upload_unreadable", message: `${file.name} could not be read`, params: { name: file.name }, errors: [] },
});

// One turn: the files read, those that could be sent, and what was said of each, in order.
async function sendTurn(turn: File[], send: Send): Promise<ImportedFile[]> {
  const read = await Promise.all(turn.map((file) => readImageFile(file).catch(() => null)));
  const uploads = read.flatMap((one, at) => (one ? [{ name: turn[at].name, data: one.data }] : []));
  const answered = uploads.length ? (await send(uploads)).files : [];
  let next = 0;
  return turn.map((file, at) => (read[at] ? answered[next++] : unreadable(file)));
}

// `onTurn(done, total)` hears each turn end, counted in files; `isStopped` is asked before each
// turn, and a yes ends the sending there.
type Turns = { onTurn?: (done: number, total: number) => void; isStopped?: () => boolean };

// What became of each of `files`, in order: one that cannot come in is said here without being
// read, the others go to `send` (the import, or its check) a turn at a time. A turn that fails
// ends the sending and is answered, not thrown (`failed`), so what the turns before it were
// told is kept; the files of that turn and of those after it are `left`.
export async function sendTurns(files: File[], on: KindId[], send: Send, { onTurn = () => {}, isStopped = () => false }: Turns = {}): Promise<Sent> {
  const said = new Map<File, ImportedFile>();
  for (const file of files) {
    const error = refusalOf(file, on);
    if (error) said.set(file, { name: file.name, outcome: "refused", error });
  }
  const going = files.filter((file) => !said.has(file));
  const ended = { failed: null as unknown, isStopped: false };
  let done = 0;
  for (const turn of turnsOf(going)) {
    if (isStopped()) { ended.isStopped = true; break; }
    try {
      (await sendTurn(turn, send)).forEach((answer, at) => said.set(turn[at], answer));
    } catch (error) {
      ended.failed = error ?? new Error("the import failed");
      break;
    }
    done += turn.length;
    onTurn(done, going.length);
  }
  return { files: files.flatMap((file) => said.get(file) ?? []), left: going.length - done, ...ended };
}

// The same for a caller that needs every file answered (the list's check): a failed turn is thrown.
export async function sendFiles(files: File[], on: KindId[], send: Send): Promise<ImportedFile[]> {
  const sent = await sendTurns(files, on, send);
  if (sent.failed) throw sent.failed;
  return sent.files;
}

// Anything open over the place, which a paste then belongs to.
const OVER_THE_PLACE = '[role="dialog"], [role="alertdialog"]';

// Files pasted on the place (a copied picture, files copied in the file manager) are taken; a
// paste into a field, into a dialog or one something else took is left alone.
function usePastedFiles(take: (files: File[]) => void): void {
  const latest = useRef(take);
  latest.current = take;
  useEffect(() => {
    const handlePaste = (event: ClipboardEvent) => {
      if (event.defaultPrevented || isTyping(event) || document.querySelector(OVER_THE_PLACE)) return;
      const files = filesOf(event);
      if (!files.length) return;
      event.preventDefault();
      latest.current(files);
    };
    document.addEventListener("paste", handlePaste);
    return () => document.removeEventListener("paste", handlePaste);
  }, []);
}

// The palette's ask (import_ask.ts), taken as the place arrives or while it is open.
function useImportAsk(choose: () => void): void {
  const latest = useRef(choose);
  latest.current = choose;
  useEffect(() => {
    const answer = () => { if (takeImportAsk()) latest.current(); };
    answer();
    window.addEventListener(IMPORT_EVENT, answer);
    return () => window.removeEventListener(IMPORT_EVENT, answer);
  }, []);
}

export function useImport(list: AssetsList, ways: ImportWays) {
  const input = useRef<HTMLInputElement | null>(null);
  const [listing, setListing] = useState<File[] | null>(null);
  const [isBusy, setBusy] = useState(false);
  const { showBanner, address } = list;
  const say = (files: ImportedFile[]): void => {
    const said = saidOf(files);
    if (said.done) showBanner.done(said.done);
    if (said.refused) showBanner.warn(said.refused);
    if (!files.some((file) => file.outcome !== "refused")) return;
    // What came in is kept: the place shows it.
    if (address.state !== "kept" && address.state !== "all") address.setState("kept");
    list.changed();
    list.pages.reload();
  };
  // What came in is said and shown even when the import ended early; then why it did, and how
  // many files it left.
  const tell = (sent: Sent): void => {
    say(sent.files);
    const left = leftText(sent);
    if (left) showBanner.warn(left);
  };
  // The import is the page's own work: the jobs bar lists it while it goes (state/page_work.ts),
  // with a stop when it takes more than one turn (it ends between turns).
  const importNow = (files: File[], tags: string[] = []): Promise<void> => {
    setBusy(true);
    const work = beginWork("import", t("import into assets"), { total: files.length, canStop: files.length > TURN });
    const turns = { onTurn: (done: number, total: number) => work.step(done, total), isStopped: work.isStopped };
    return sendTurns(files, ways.kinds, (read) => api.assets.importFiles(read, tags), turns)
      .then(tell).catch((error) => { list.fail(error); }).finally(() => { work.end(); setBusy(false); });
  };
  const take = (files: File[]): void => {
    if (!files.length || isBusy) return;
    if (ways.listFirst) setListing(files); else void importNow(files);
  };
  const choose = (): void => input.current?.click();
  usePastedFiles(take);
  useImportAsk(choose);
  return { input, ways, listing, isBusy, take, choose, importNow, closeList: () => setListing(null) };
}

export type Import = ReturnType<typeof useImport>;
