// A line of no dialog, written in place under its character (voices canvas 2026-12-27), as the
// story's script is written: `hurt_02 (in pain, angrier than hurt): That will cost you.` Enter keeps
// it and leaves the row open for the next, Escape or leaving it empty closes it.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { t } from "../../../lib/i18n.js";
import { TextField } from "../../../ui/fields.js";
import { typedLine } from "./model.js";

type NewLineProps = { span: number; onWrite: (text: string) => Promise<boolean>; onLeave: () => void };

export function NewLine({ span, onWrite, onLeave }: NewLineProps): JSX.Element {
  const [text, setText] = useState("");
  const [isUnread, setUnread] = useState(false);
  const keep = (): void => {
    if (!typedLine(text)) { setUnread(true); return; }
    void onWrite(text).then((isKept) => { if (isKept) setText(""); });
  };
  return (
    <tr class="dt-row new-line"><td colSpan={span}><div class="stack gap-4">
      <TextField bare autoFocus className="script-input mono" label={t("a new line")} value={text} placeholder={t("hurt (in pain, wants it to stop): Not the ribs again.")}
        onInput={(event) => { setText(event.currentTarget.value); setUnread(false); }} onEnter={keep}
        onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); onLeave(); } }} onBlur={() => { if (!text.trim()) onLeave(); }} />
      <span class={isUnread ? "hint warn" : "hint"}>{isUnread ? t("it needs a name, a colon and the words") : t("the name the game calls it, (emotion, intent), a colon, the words")}</span>
    </div></td></tr>
  );
}
