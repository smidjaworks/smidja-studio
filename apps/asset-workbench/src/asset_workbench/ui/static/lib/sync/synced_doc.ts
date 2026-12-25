// A document the server alone writes, as one page holds it (docs/spec/sync.md). The page changes
// its own copy as it likes; `push()` sends what differs from what the server last kept (`base`)
// as operations, one batch at a time, so changes arrive in order and none races another. What the
// server answers becomes the base, and the page's copy is rebased onto it: what the page changed
// since is put back on top, so a change made elsewhere meanwhile is kept and so is the page's.
//
// A change from elsewhere (another window, a script, the file edited by hand) is heard on the
// stream (stream.ts); the document is reread and rebased the same way, and `onLocal` says so with
// what changed, for the page's undo and its toast.
//
// A send the server does not answer (offline, 5xx) is sent again, the same batch, with a growing
// pause; the server answers a batch it already applied without applying it twice. A send it
// refuses (a coded 4xx) stops the sending until `reload()`. What is not sent yet is kept in
// localStorage under the game's scope, so a reload puts it back on.

import { ServerError } from "../api.js";
import { readStored, writeStored } from "../stored.js";
import { applyOps, diffOps, same, touched } from "./ops.js";
import type { Doc, Op, Shape } from "./ops.js";
import { CLIENT, listen, nextSeq } from "./stream.js";
import type { SyncEvent } from "./stream.js";

export type SyncStatus = "saved" | "saving" | "offline" | "failed";
// A document as the server keeps it: in the page's form, with its rev and the game's scope.
export type Kept<D> = { doc: D; rev: number; scope: string };
export type Batch = { v: 1; client: string; seq: number; ops: Op[] };
// How a document is read and changed; `send` is given the page's copy too (the board turns a
// drawing's strokes into a vector ref from it).
export type Wire<D> = { read(): Promise<Kept<D>>; send(batch: Batch, local: D): Promise<Kept<D>> };
// A change made elsewhere, as it lands on the page: before and after, and the ids it touched.
export type Outside<D> = { before: D; after: D; changed: Map<string, Set<string>> };

type SyncedOptions<D> = {
  key: string;
  shape: Shape;
  wire: Wire<D>;
  local(): D | null;
  onLocal(next: D, outside: Outside<D> | null): void;
  onStatus(status: SyncStatus): void;
  onError(error: unknown): void;
};

type Sending<D> = { batch: Batch; expected: D; revBefore: number };

const RETRY_MS = [500, 1000, 2000, 4000, 8000, 15000, 30000];

// Whether a failed send may be sent again: no answer at all, or the server's own trouble.
const isTransient = (error: unknown): boolean => !(error instanceof ServerError) || error.status >= 500;

function loadPending(key: string): Op[] {
  const kept = readStored(() => localStorage, key);
  return Array.isArray(kept) ? kept : [];
}

// With storage full or blocked the change is still sent.
const savePending = (key: string, ops: Op[]): void => writeStored(() => localStorage, key, ops.length ? ops : null);

export class SyncedDoc<D extends Doc> {
  private base: D | null = null;
  private rev = 0;
  private scope = "";
  private sending: Sending<D> | null = null;
  private seenRev = 0;
  private tries = 0;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private status: SyncStatus = "saved";
  private refusal: unknown = null;
  private settled: Array<{ resolve: () => void; reject: (refusal: unknown) => void }> = [];
  private readonly stopListening: () => void;

  constructor(private readonly options: SyncedOptions<D>) {
    this.stopListening = listen((event) => this.hear(event));
    addEventListener("pagehide", this.keepUnsent);
  }

  // The document as it is kept, with what this page had not sent yet put back on.
  async start(): Promise<D> {
    const kept = await this.options.wire.read();
    this.adopt(kept);
    const pending = loadPending(this.storeKey());
    return pending.length ? applyOps(kept.doc, pending, this.options.shape).doc : kept.doc;
  }

  // The page's copy changed: it reads as not saved until it is sent.
  noteChange(): void {
    const local = this.options.local();
    if (this.status === "saved" && local && local !== this.base) this.setStatus("saving");
  }

  // What differs from the base, sent; nothing while a batch is out (it is kept for a reload all the
  // same) or after a refusal.
  push(): void {
    const local = this.options.local();
    const ops = this.keepUnsent();
    if (!this.base || !local || !ops || this.sending) return;
    if (!ops.length) { this.settle(); return; }
    const batch: Batch = { v: 1, client: CLIENT, seq: nextSeq(), ops };
    this.sending = { batch, expected: applyOps(this.base, ops, this.options.shape).doc, revBefore: this.rev };
    this.setStatus("saving");
    this.transmit();
  }

  // Everything sent and kept (an export waits for it); rejected with the refusal when the server
  // refused a change, until `reload()`.
  flush(): Promise<void> {
    this.push();
    if (this.status === "failed") return Promise.reject(this.refusal);
    if (!this.sending && this.status !== "saving") return Promise.resolve();
    return new Promise((resolve, reject) => this.settled.push({ resolve, reject }));
  }

  // While offline: send the batch now rather than after the pause.
  retryNow(): void {
    if (!this.sending) return;
    clearTimeout(this.timer);
    this.transmit();
  }

  // After a refusal: the document as kept, the page's unsent changes dropped.
  async reload(): Promise<void> {
    clearTimeout(this.timer);
    this.sending = null;
    savePending(this.storeKey(), []);
    const kept = await this.options.wire.read();
    this.adopt(kept);
    this.status = "saved";
    this.options.onLocal(kept.doc, null);
    this.settle();
  }

  // The page lets go: what is not sent yet goes now, and nothing more is heard.
  close(): void {
    this.stopListening();
    removeEventListener("pagehide", this.keepUnsent);
    this.push();
  }

  // ---- inside ----

  private storeKey(): string {
    return `sync.pending.${this.scope}.${this.options.key}`;
  }

  // What the server has not kept yet, a batch on its way included, put by for a reload; null before
  // the first read and after a refusal. Heard as the page goes too, for a change not yet sent.
  private readonly keepUnsent = (): Op[] | null => {
    const local = this.options.local();
    if (!this.base || !local || this.status === "failed") return null;
    const ops = diffOps(this.base, local, this.options.shape);
    savePending(this.storeKey(), ops);
    return ops;
  };

  private setStatus(status: SyncStatus): void {
    this.status = status;
    this.options.onStatus(status);
  }

  private adopt(kept: Kept<D>): void {
    this.base = kept.doc;
    this.rev = kept.rev;
    this.scope = kept.scope;
  }

  private settle(): void {
    if (this.status !== "failed") this.setStatus("saved");
    const waiting = this.settled;
    this.settled = [];
    for (const each of waiting) { if (this.status === "failed") each.reject(this.refusal); else each.resolve(); }
  }

  private transmit(): void {
    const sent = this.sending;
    if (!sent) return;
    const local = this.options.local() ?? sent.expected;
    this.options.wire.send(sent.batch, local).then((kept) => this.landed(sent, kept), (error) => this.missed(sent, error));
  }

  private landed(sent: Sending<D>, kept: Kept<D>): void {
    if (this.sending !== sent) return;
    this.sending = null;
    this.tries = 0;
    // One more than before is this batch alone; more is someone else's change too.
    this.rebase(sent.expected, kept, kept.rev > sent.revBefore + 1);
    if (this.seenRev > this.rev) this.refresh();
    else this.push();
  }

  private missed(sent: Sending<D>, error: unknown): void {
    if (this.sending !== sent) return;
    if (isTransient(error)) {
      this.setStatus("offline");
      const wait = RETRY_MS[Math.min(this.tries, RETRY_MS.length - 1)];
      this.tries += 1;
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.transmit(), wait);
      return;
    }
    this.sending = null;
    this.refusal = error;
    this.setStatus("failed");
    this.options.onError(error);
    this.settle();
  }

  // `kept` becomes the base; the page's copy is what the page changed since `expected`, put on it.
  private rebase(expected: D, kept: Kept<D>, isOutside: boolean): void {
    const local = this.options.local() ?? expected;
    const pending = diffOps(expected, local, this.options.shape);
    this.adopt(kept);
    const next = pending.length ? applyOps(kept.doc, pending, this.options.shape).doc : kept.doc;
    if (same(next, local)) return;
    const changed = touched(diffOps(local, next, this.options.shape));
    this.options.onLocal(next, isOutside ? { before: local, after: next, changed } : null);
  }

  // The document reread and the page's copy rebased onto it; a batch out does it as it lands.
  private refresh(): void {
    const base = this.base;
    if (!base || this.status === "failed") return;
    if (this.sending) { this.seenRev = Math.max(this.seenRev, this.rev + 1); return; }
    this.options.wire.read().then((kept) => {
      if (this.sending || this.base !== base) return;
      if (kept.rev === this.rev) { this.push(); return; }
      this.seenRev = kept.rev;
      this.rebase(base, kept, true);
      this.push();
    }, () => { /* the stream's next hello reads it again */ });
  }

  private hear(event: SyncEvent): void {
    if (event.kind === "hello" || event.kind === "reset") { this.refresh(); return; }
    if (event.kind !== "doc" || event.doc !== this.options.key || event.client === CLIENT) return;
    this.seenRev = Math.max(this.seenRev, event.rev);
    if (event.rev > this.rev) this.refresh();
  }
}
