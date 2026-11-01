"use strict";

// The open game's tags, read once and shared by every tag editor on the page (the viewer, the
// catalog's forms, a prompt's row): what they offer as a tag is typed, and the old spellings a
// typed tag saves as (`GET /tags.json`). Read again when an editor opens after a while, and
// whenever the tags tab changes the tags (`setVocabulary`). With no game open it stays empty.

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";

const FRESH_MS = 15000;
let held = null;
let readAt = 0;
let reading = null;
const listeners = new Set();

const tell = (vocabulary) => { for (const listener of listeners) listener(vocabulary); };

// The tags tab's answers carry the vocabulary as it is now.
export function setVocabulary(vocabulary) {
  held = vocabulary;
  readAt = Date.now();
  tell(vocabulary);
}

function read() {
  if (!reading) {
    reading = api.tags.vocabulary()
      .then((vocabulary) => setVocabulary(vocabulary))
      .catch(() => {})
      .finally(() => { reading = null; });
  }
  return reading;
}

// `{tags: [{tag, aliases, catalog, assets, prompts, renders, total, made}], look_alike, aliases}`,
// or null until read.
export function useVocabulary() {
  const [vocabulary, setOwn] = useState(held);
  useEffect(() => {
    listeners.add(setOwn);
    if (!held || Date.now() - readAt > FRESH_MS) read();
    return () => { listeners.delete(setOwn); };
  }, []);
  return vocabulary;
}

// The game's tags most used first, then `others` (tags the caller knows of) not among them.
export function offeredTags(vocabulary, others = []) {
  const own = vocabulary ? vocabulary.tags.map((row) => row.tag) : [];
  return [...new Set([...own, ...others])];
}
