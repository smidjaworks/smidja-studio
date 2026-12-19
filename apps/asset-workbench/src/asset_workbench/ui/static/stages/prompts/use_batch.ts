// The prompts step's batch and how it reaches the server (prompts.tsx). The list is saved as it
// is edited: a moment after a change the kept rows go to the server, which keeps them in the
// tab's prompts.json; leaving sends what is still unsent, so nothing typed is lost.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { onPromptOffer, takeOfferedPrompts } from "../../state/prompt_offer.js";
import type { Offered } from "./use_offer.js";
import { keptPlain, snapshot } from "./prompts_model.js";
import type { BatchRow, SourcePicture } from "./prompts_model.js";
import { loadedRows, resynced, withOffer } from "./rows_model.js";

// How long the list rests after a change before it is saved.
const SAVE_MS = 600;
let rowSeq = 0;

type PromptsState = Answer<"getPrompts">;

// The rows, the picture they were made from, and the page's id on every row.
export function useBatchRows() {
  const [rows, setRows] = useState<BatchRow[]>([]);
  const [reference, setReference] = useState<SourcePicture | null>(null);
  const [isReferenceGone, setReferenceGone] = useState(false);
  // Every row has a stable `rid` for the page's own bookkeeping; it is not sent to the server.
  useEffect(() => {
    if (rows.some((row) => !row.rid)) setRows((now) => now.map((row) => (row.rid ? row : { ...row, rid: `r${++rowSeq}` })));
  }, [rows]);
  return { rows, setRows, reference, setReference, isReferenceGone, setReferenceGone };
}

export type BatchRows = ReturnType<typeof useBatchRows>;

// the server's rows are typed by the schema; the page's carry more, all optional
const asRows = (prompts: ReadonlyArray<Schema<"Prompt">>): BatchRow[] => prompts as BatchRow[];
// what is sent: the plain rows and the picture, as the edit route takes them
const sendEdit = (rows: ReadonlyArray<BatchRow>, picture: SourcePicture | null) =>
  api.prompts.edit(keptPlain(rows) as Array<Record<string, unknown>>, picture);

// What leaving sends: what is still unsent, unless the page left for another project or writes now.
function useSaveOnLeave(batch: BatchRows, synced: { current: string | null }, isWriting: boolean): void {
  const showBanner = useBanner();
  const latest = useRef({ rows: batch.rows, reference: batch.reference, isWriting });
  const project = useRef(api.projects.opened());
  latest.current = { rows: batch.rows, reference: batch.reference, isWriting };
  useEffect(() => () => {
    const { rows, reference, isWriting: isWritingNow } = latest.current;
    // Left for another project: the server already writes to that one, so this list stays unsent.
    if (api.projects.opened() !== project.current) return;
    if (isWritingNow || synced.current === null || snapshot(rows, reference) === synced.current) return;
    sendEdit(rows, reference).catch((error) => showBanner.error(error)); // the page is gone; the toast is not
  }, []);
}

type UseBatchSyncOptions = {
  isWriting: boolean;
  onChanged?: (() => void) | null;
  onRead: (state: PromptsState) => void;
  // Hears the rows handed to the step (the assets' "more like this", a variant) and which row the first became.
  offered: { current: Offered | null };
};

// Prompts handed over while the step is up join the list at once; those handed before are taken
// by the first read. `isRead` says whether that read has answered.
function useLiveOffer(batch: BatchRows, isRead: () => boolean, offered: UseBatchSyncOptions["offered"]): void {
  const count = useRef(0);
  count.current = batch.rows.length;
  useEffect(() => onPromptOffer(() => {
    if (!isRead()) return;
    const offers = takeOfferedPrompts();
    if (!offers.length) return;
    const at = count.current;
    batch.setRows((now) => withOffer(now, offers));
    offered.current?.(offers, at);
  }), []);
}

// Reads the batch once, saves it a rest after each change, and sends it at once when asked
// (`apply`, before a render or the refine panel, and `saveNow`).
export function useBatchSync(batch: BatchRows, { isWriting, onChanged, onRead, offered }: UseBatchSyncOptions) {
  const showBanner = useBanner();
  // What the server holds, as the page last sent or read it.
  const synced = useRef<string | null>(null);
  const { rows, setRows, reference } = batch;
  useSaveOnLeave(batch, synced, isWriting);
  useLiveOffer(batch, () => synced.current !== null, offered);

  useEffect(() => {
    api.prompts.read().then((state) => {
      synced.current = snapshot(asRows(state.prompts), state.request?.image);
      // Prompts sent from the assets join the list as the person's own.
      const offers = takeOfferedPrompts();
      const held = withOffer(asRows(state.prompts), offers);
      setRows((early) => loadedRows(held, early));
      if (offers.length) offered.current?.(offers, held.length - offers.length);
      onRead(state);
    }).catch((error) => showBanner.error(error));
  }, []);

  // Saved as edited: a rest after the last change, while the writer is not writing.
  useEffect(() => {
    if (synced.current === null || isWriting || rows.some((row) => !row.rid)) return undefined;
    const now = snapshot(rows, reference);
    if (now === synced.current) return undefined;
    const timer = setTimeout(() => {
      // Counted as sent while it is on its way (no second send of the same); a failure takes that
      // back, so leaving the page or the next change sends it again.
      const before = synced.current;
      synced.current = now;
      sendEdit(rows, reference).then(() => onChanged && onChanged()).catch((error) => {
        if (synced.current === now) synced.current = before;
        showBanner.error(error);
      });
    }, SAVE_MS);
    return () => clearTimeout(timer);
  }, [rows, reference, isWriting]);

  // Only the kept prompts are committed; a culled one stays in the list until the page drops it
  // (a render, refine or download), so a review is reversible until then.
  const apply = () => sendEdit(rows, reference)
    // The server keeps the order, so each row gets back the tags and the identity it had.
    .then((answer) => {
      synced.current = snapshot(asRows(answer.prompts), reference);
      setRows(resynced(asRows(answer.prompts), rows.filter((row) => !row.culled)));
      onChanged && onChanged();
    })
    .catch((error) => showBanner.error(error));
  // These rows, on the page and to the server at once.
  const saveNow = (next: BatchRow[]) => {
    setRows(next);
    synced.current = snapshot(next, reference);
    sendEdit(next, reference).catch((error) => showBanner.error(error));
  };
  return { apply, saveNow };
}
