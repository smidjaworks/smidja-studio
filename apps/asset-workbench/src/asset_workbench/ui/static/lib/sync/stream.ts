// What changed on the server, live (docs/spec/sync.md): one EventSource on /sync/stream for the
// whole page, opened while anything listens. The browser reconnects by itself and sends the last
// event's id back; when the server cannot go on from there (it restarted, too much was missed) it
// says `reset` and every listener rereads what it shows.
//
//   const stop = listen((event) => { if (event.kind === "doc" && event.doc === "board/2") … });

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

function open(): void {
  if (source || typeof EventSource === "undefined") return;
  source = new EventSource("/sync/stream");
  for (const kind of KINDS) source.addEventListener(kind, (message) => tell(kind, message as MessageEvent));
}

function closeIfQuiet(): void {
  if (listeners.size || !source) return;
  source.close();
  source = null;
}

// Hear every change from now on; answers how to stop.
export function listen(listener: Listener): () => void {
  listeners.add(listener);
  open();
  return () => { listeners.delete(listener); closeIfQuiet(); };
}
