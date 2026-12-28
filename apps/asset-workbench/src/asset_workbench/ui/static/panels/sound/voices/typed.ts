// A field's text while it is typed, kept as the field is left. What the server answers with takes its
// place, but never over something typed since.

import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";

type Keep = (text: string) => Promise<boolean>;
export type Typing = { text: string; type: (text: string) => void; leave: (text?: string) => void };

// `held` is the text kept now, null where several lines differ; a required field left empty goes
// back to it.
export function useTyped(held: string | null, keep: Keep, { isRequired = false } = {}): Typing {
  const [text, setText] = useState(held ?? "");
  const isTyped = useRef(false);
  // On its way to the server, so Enter and then leaving the field send it once.
  const sent = useRef<string | null>(null);
  useEffect(() => { if (!isTyped.current) setText(held ?? ""); }, [held]);
  const type = (next: string): void => { isTyped.current = true; setText(next); };
  const leave = (typed = text): void => {
    const next = typed.trim();
    isTyped.current = false;
    if (isRequired && !next) setText(held ?? "");
    else if (next !== (sent.current ?? held ?? "")) {
      sent.current = next;
      void keep(next).then(() => { if (sent.current === next) sent.current = null; });
    }
  };
  return { text, type, leave };
}
