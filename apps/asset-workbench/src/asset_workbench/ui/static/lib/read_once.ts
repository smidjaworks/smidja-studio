// A file the page reads once and keeps for every part that asks (the guide's help lines and its
// search index): the first ask reads it, the rest share that read. A failed read is forgotten,
// so the next ask tries again, and meanwhile the parts get `empty` and are told it failed.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { getJson } from "./api.js";

export type OnceRead<T> = { value: T; isFailed: boolean };

// The read of `url`, shared; `empty` stands for it while it fails.
export function readOnce<T>(url: string, empty: T): () => Promise<OnceRead<T>> {
  let reading: Promise<OnceRead<T>> | null = null;
  return () => {
    reading ??= getJson<T>(url).then((value) => ({ value, isFailed: false })).catch(() => {
      reading = null;
      return { value: empty, isFailed: true };
    });
    return reading;
  };
}

// What `read` (a readOnce) answers, `empty` until it has.
export function useOnce<T>(read: () => Promise<OnceRead<T>>, empty: T): OnceRead<T> {
  const [answer, setAnswer] = useState<OnceRead<T>>({ value: empty, isFailed: false });
  useEffect(() => {
    let isLive = true;
    read().then((answered) => { if (isLive) setAnswer(answered); });
    return () => { isLive = false; };
  }, [read]);
  return answer;
}
