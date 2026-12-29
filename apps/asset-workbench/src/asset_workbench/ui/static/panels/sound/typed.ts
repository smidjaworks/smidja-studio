// A field's text while it is typed, kept as the field is left. What the server answers with takes its
// place, but never over something typed since.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";

type Keep = (text: string) => Promise<boolean>;
export type Typing = { text: string; type: (text: string) => void; leave: (text?: string) => Promise<void>; back: () => void };

// `held` is the text kept now, null where several lines differ; a required field left empty goes
// back to it, and so does one that `goesBack` when it could not be kept (a setting, not words).
export function useTyped(held: string | null, keep: Keep, { isRequired = false, goesBack = false } = {}): Typing {
  const [text, setText] = useState(held ?? "");
  const isTyped = useRef(false);
  const now = useRef(held);
  now.current = held;
  // On its way to the server, so Enter and then leaving the field send it once.
  const sent = useRef<string | null>(null);
  useEffect(() => { if (!isTyped.current && sent.current === null) setText(held ?? ""); }, [held]);
  const type = (next: string): void => { isTyped.current = true; setText(next); };
  const back = (): void => { isTyped.current = false; setText(now.current ?? ""); };
  const leave = async (typed = text): Promise<void> => {
    const next = typed.trim();
    isTyped.current = false;
    if (isRequired && !next) return back();
    if (next === (sent.current ?? now.current ?? "")) return;
    sent.current = next;
    const isKept = await keep(next);
    if (sent.current !== next) return;
    sent.current = null;
    if (!isKept && goesBack && !isTyped.current) back();
  };
  return { text, type, leave, back };
}
