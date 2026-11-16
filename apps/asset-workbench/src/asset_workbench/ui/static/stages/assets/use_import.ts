// Importing into the assets (import canvas 2026-11-15): files chosen, dropped on the place or
// pasted are read and sent in turns, kept at once, and said in a toast; with settings › assets'
// *list the files first* on they are listed in a dialog instead (import_dialog.tsx), which
// imports what it is told to. The rules and the words are import_model.ts.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { filesOf } from "../../lib/hooks.js";
import { isTyping } from "../../lib/keys.js";
import { t } from "../../lib/i18n.js";
import { beginWork } from "../../state/page_work.js";
import { readImageFile } from "../../shared/picker_disk.js";
import { IMPORT_EVENT, takeImportAsk } from "./import_ask.js";
import { refusalOf, saidOf, turnsOf } from "./import_model.js";
import type { ImportedFile, KindId } from "./import_model.js";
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

// What became of each of `files`, in order: one that cannot come in is said here without being
// read, the others go to `send` (the import, or its check) a turn at a time.
// `onTurn(done, total)` hears each turn end, counted in files.
export async function sendFiles(files: File[], on: KindId[], send: Send, onTurn: (done: number, total: number) => void = () => {}): Promise<ImportedFile[]> {
  const said = new Map<File, ImportedFile>();
  for (const file of files) {
    const error = refusalOf(file, on);
    if (error) said.set(file, { name: file.name, outcome: "refused", error });
  }
  const going = files.filter((file) => !said.has(file));
  let done = 0;
  for (const turn of turnsOf(going)) {
    (await sendTurn(turn, send)).forEach((answer, at) => said.set(turn[at], answer));
    done += turn.length;
    onTurn(done, going.length);
  }
  return files.flatMap((file) => said.get(file) ?? []);
}

// Anything open over the place, which a paste then belongs to.
const OVER_THE_PLACE = '[role="dialog"], [role="alertdialog"], .shell.in-settings';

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
  // The import is the page's own work: the jobs bar lists it while it goes (state/page_work.ts).
  const importNow = (files: File[], tags: string[] = []): Promise<void> => {
    setBusy(true);
    const work = beginWork("import", t("import into assets"), { total: files.length });
    return sendFiles(files, ways.kinds, (read) => api.assets.importFiles(read, tags), (done, total) => work.step(done, total))
      .then(say).catch((error) => { list.fail(error); }).finally(() => { work.end(); setBusy(false); });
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
