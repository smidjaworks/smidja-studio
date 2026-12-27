// The prompts step's batch and how it reaches the server (prompts.tsx). The list is saved as it
// is edited: a moment after a change the kept rows go to the server, which keeps them in the
// tab's prompts.json; leaving sends what is still unsent, so nothing typed is lost.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useSendOnLeaving } from "../../lib/send_soon.js";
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
// of `tab`, the generate tab the step was drawn for (left out while the tabs are not read yet)
const sendEdit = (rows: ReadonlyArray<BatchRow>, picture: SourcePicture | null, tab: string | undefined, leaving?: api.Leaving) =>
  api.prompts.edit(keptPlain(rows) as Array<Record<string, unknown>>, picture, tab, leaving);

// What the server holds, as the page last sent or read it (null before the first read), and the
// one way the step sends its list. Counted as sent while it is on its way (no second send of the
// same); a failure takes that back, so leaving the page or the next change sends it again.
function useSender(tab: string | undefined) {
  const synced = useRef<string | null>(null);
  const onItsWay = useRef(0); // sends not answered yet; one may still wait for the one before it
  const send = (rows: ReadonlyArray<BatchRow>, picture: SourcePicture | null, leaving?: api.Leaving) => {
    const before = synced.current;
    const sent = snapshot(rows, picture);
    synced.current = sent;
    onItsWay.current += 1;
    return sendEdit(rows, picture, tab, leaving).catch((error) => {
      if (synced.current === sent) synced.current = before;
      throw error;
    }).finally(() => { onItsWay.current -= 1; });
  };
  return { synced, onItsWay, send };
}

// What leaving sends (the step, the page, or the game before another opens): what is still unsent,
// unless the writer writes now. It goes to the step's own `tab`: the server may already be on the
// next one.
function useSaveOnLeave({ rows, reference }: BatchRows, { synced, onItsWay, send }: ReturnType<typeof useSender>, isWriting: boolean): void {
  const showBanner = useBanner();
  const project = useRef(api.addressGame());
  const sendUnsent = async (leaving: api.Leaving): Promise<void> => {
    // Another project's address by now (the browser's back): this list is not that one's.
    if (api.addressGame() !== project.current) return;
    if (isWriting || synced.current === null) return;
    // A page going away cannot count on a send that has not been answered: that one goes again.
    const isSent = snapshot(rows, reference) === synced.current && !(leaving.keepalive && onItsWay.current);
    if (isSent) return;
    await send(rows, reference, leaving).catch((error) => showBanner.error(error)); // the step is gone; the toast is not
  };
  useSendOnLeaving({ flush: () => sendUnsent({}), leave: () => void sendUnsent({ keepalive: true }) });
}

type UseBatchSyncOptions = {
  // The generate tab the step is drawn for; undefined until the tabs are read.
  tab: string | undefined;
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
export function useBatchSync(batch: BatchRows, { tab, isWriting, onChanged, onRead, offered }: UseBatchSyncOptions) {
  const showBanner = useBanner();
  const sender = useSender(tab);
  const { synced, send } = sender;
  const { rows, setRows, reference } = batch;
  useSaveOnLeave(batch, sender, isWriting);
  useLiveOffer(batch, () => synced.current !== null, offered);

  useEffect(() => {
    api.prompts.read(tab).then((state) => {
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
      if (now === synced.current) return; // sent at once meanwhile (`apply`)
      send(rows, reference).then(() => onChanged && onChanged()).catch((error) => showBanner.error(error));
    }, SAVE_MS);
    return () => clearTimeout(timer);
  }, [rows, reference, isWriting]);

  // Only the kept prompts are committed; a culled one stays in the list until the page drops it
  // (a render, refine or download), so a review is reversible until then. A failed save rejects:
  // the caller goes no further on the old list, and says why.
  const apply = () => send(rows, reference).then((answer) => {
    // The rows take the server's fields, so what it answered is what is held; unless a newer list
    // was sent meanwhile.
    if (synced.current === snapshot(rows, reference)) synced.current = snapshot(asRows(answer.prompts), reference);
    setRows((now) => resynced(now, rows, asRows(answer.prompts)));
    onChanged && onChanged();
  });
  // These rows, on the page and to the server at once.
  const saveNow = (next: BatchRow[]) => {
    setRows(next);
    send(next, reference).catch((error) => showBanner.error(error));
  };
  return { apply, saveNow };
}
