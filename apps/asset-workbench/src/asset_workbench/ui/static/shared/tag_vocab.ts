// The open game's tags, read once and shared by every tag editor on the page (the viewer, the
// catalog's forms, a prompt's row): what they offer as a tag is typed, and the old spellings a
// typed tag saves as (`GET /tags.json`). Read again when an editor opens after a while, and
// whenever the tags tab changes the tags (`setVocabulary`). With no game open it stays empty.

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";

export type Vocabulary = Answer<"getTags">;

const FRESH_MS = 15000;
// Module state on purpose: one vocabulary for every editor on the page, across remounts.
let held: Vocabulary | null = null;
let readAt = 0;
let reading: Promise<void> | null = null;
const listeners = new Set<(vocabulary: Vocabulary) => void>();

const tell = (vocabulary: Vocabulary) => { for (const listener of listeners) listener(vocabulary); };

// The tags tab's answers carry the vocabulary as it is now.
export function setVocabulary(vocabulary: Vocabulary): void {
  held = vocabulary;
  readAt = Date.now();
  tell(vocabulary);
}

// The vocabulary read now and shared with every editor; rejects when it cannot be read, for the
// tags tab, which says so.
export function readVocabulary(): Promise<Vocabulary> {
  return api.tags.vocabulary().then((vocabulary) => { setVocabulary(vocabulary); return vocabulary; });
}

function read(): Promise<void> {
  if (!reading) {
    reading = readVocabulary()
      .then(() => undefined)
      // An editor offers the tags it has; one it could not read is asked again when the next opens.
      .catch(() => undefined)
      .finally(() => { reading = null; });
  }
  return reading;
}

// `{tags: [{tag, aliases, catalog, assets, prompts, renders, total, made}], look_alike, aliases}`,
// or null until read.
export function useVocabulary(): Vocabulary | null {
  const [vocabulary, setOwn] = useState<Vocabulary | null>(held);
  useEffect(() => {
    listeners.add(setOwn);
    if (!held || Date.now() - readAt > FRESH_MS) read();
    return () => { listeners.delete(setOwn); };
  }, []);
  return vocabulary;
}

// The game's tags most used first, then `others` (tags the caller knows of) not among them.
export function offeredTags(vocabulary: Vocabulary | null | undefined, others: ReadonlyArray<string> = []): string[] {
  const own = vocabulary ? vocabulary.tags.map((row) => row.tag) : [];
  return [...new Set([...own, ...others])];
}
