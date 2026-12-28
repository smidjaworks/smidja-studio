// A row typed in place under the head it is for (voices canvas 2026-12-27): a line as the story's
// script is written, `hurt_02 (in pain, angrier than hurt): That will cost you.`, or a sound with how
// long it is, `cart_wheel (2 s): A wooden cart wheel rolls over wet cobbles.` Enter keeps it and leaves
// the row open for the next, Escape or leaving it empty closes it.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { TextField } from "../../ui/fields.js";

// What it is for: its name for a reader, an example, how it is written, and what it lacks when it
// cannot be read as one (null: it can).
export type NewRowWords = { label: string; placeholder: string; hint: string; lacks: (text: string) => string | null };
type NewRowProps = { span: number; words: NewRowWords; onWrite: (text: string) => Promise<boolean>; onLeave: () => void };

export function NewRow({ span, words, onWrite, onLeave }: NewRowProps): JSX.Element {
  const [text, setText] = useState("");
  const [lacks, setLacks] = useState<string | null>(null);
  const keep = (): void => {
    const why = words.lacks(text);
    if (why !== null) { setLacks(why); return; }
    void onWrite(text).then((isKept) => { if (isKept) setText(""); });
  };
  return (
    <tr class="dt-row new-line"><td colSpan={span}><div class="stack gap-4">
      <TextField bare autoFocus className="script-input mono" label={words.label} value={text} placeholder={words.placeholder}
        onInput={(event) => { setText(event.currentTarget.value); setLacks(null); }} onEnter={keep}
        onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); onLeave(); } }} onBlur={() => { if (!text.trim()) onLeave(); }} />
      <span class={lacks ? "hint warn" : "hint"}>{lacks ?? words.hint}</span>
    </div></td></tr>
  );
}
