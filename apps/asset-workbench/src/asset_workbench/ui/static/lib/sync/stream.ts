// What changed on the server, live (docs/spec/sync.md): one EventSource on the game's /sync/stream
// for the whole page (lib/api.ts builds its address), opened while anything listens, and opened
// again under the new game's prefix when the page opens another game. The browser reconnects by itself and sends the last
// event's id back (and when it gives up, the page opens it again); when the server cannot go on from there (it restarted, too much was missed) it
// says `reset` and every listener rereads what it shows.
//
//   const stop = listen((event) => { if (event.kind === "doc" && event.doc === "board/2") … });

import { onShownGame, syncStream } from "../api.js";

// A change the server told of: a document (`doc`, like "board/2", at `rev`, by `client`'s batch),
// a list of things (`list`: "boards"); or `hello` (the stream is connected: what changed before it
// was may have been missed) and `reset` (it was: reread).
export type SyncEvent =
  | { kind: "doc"; doc: string; rev: number; client: string; batch: number; seq: number; epoch: string }
  | { kind: "list"; list: string; seq: number; epoch: string }
  | { kind: "hello" | "reset"; seq: number; epoch: string };
export type Listener = (event: SyncEvent) => void;

// This page load, as a writer: the server tells its own changes back with it, so they are known.
export const CLIENT = "page-" + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);

// The same page as the writer of a document it does not show: a page that opened the document
// meanwhile hears the change as any other writer's, instead of taking it for one it holds.
export const CLIENT_ELSEWHERE = CLIENT + "-elsewhere";

// The page load's count of batches, for every document it writes: the server answers a batch it
// has seen (this client, this seq) without applying it again, so a seq is never used twice.
let lastSeq = 0;
export const nextSeq = (): number => { lastSeq += 1; return lastSeq; };

const KINDS = ["hello", "doc", "list", "reset"] as const;
const listeners = new Set<Listener>();
let source: EventSource | null = null;

function tell(kind: string, message: MessageEvent): void {
  let data: Record<string, unknown>;
  try { data = JSON.parse(message.data); } catch { return; }
  const event = { ...data, kind } as SyncEvent;
  for (const listener of [...listeners]) listener(event);
}

// How long after the stream gave up the page opens it again.
const REOPEN_MS = 5000;

function open(): void {
  if (source || typeof EventSource === "undefined") return;
  const opened = syncStream();
  source = opened;
  for (const kind of KINDS) opened.addEventListener(kind, (message) => tell(kind, message as MessageEvent));
  opened.addEventListener("error", () => reopenIfGivenUp(opened));
}

// The browser reconnects by itself after a dropped connection (a sleep, a network blip); only an
// answer it cannot read (an error status while the server restarts) makes it give up for good.
// Then the page opens a new one a little later, while anything still listens; `hello` then tells
// each listener to reread.
function reopenIfGivenUp(opened: EventSource): void {
  if (opened.readyState !== EventSource.CLOSED || source !== opened) return;
  source = null;
  setTimeout(() => { if (listeners.size) open(); }, REOPEN_MS);
}

function closeIfQuiet(): void {
  if (listeners.size || !source) return;
  source.close();
  source = null;
}

// Another game shown: the stream of the one before is closed, and the new game's opened (its
// `hello` tells every listener to reread).
onShownGame(() => {
  if (!source) return;
  source.close();
  source = null;
  if (listeners.size) open();
});

// Hear every change from now on; answers how to stop.
export function listen(listener: Listener): () => void {
  listeners.add(listener);
  open();
  return () => { listeners.delete(listener); closeIfQuiet(); };
}
