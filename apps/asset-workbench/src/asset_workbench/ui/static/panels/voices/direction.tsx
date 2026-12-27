// How a line is said: its emotion (typed, or one of those offered) and its intent, what the speaker
// wants from whoever listens. Both in English, whatever the line's own language, since that is what
// the voice model reads best. Kept when the field is left or on Enter.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { t } from "../../lib/i18n.js";
import { Captioned, TextArea } from "../../ui/fields.js";
import { ComboBox } from "../../ui/select.js";
import { EMOTIONS } from "./model.js";
import type { Line } from "./model.js";

const MOST_EMOTION = 60;
export const MOST_INTENT = 160;

type DirectionProps = {
  lines: ReadonlyArray<Line>;
  onKeep: (change: { emotion?: string; intent?: string }) => void;
};

// What all of them have, or null where they differ.
function shared(lines: ReadonlyArray<Line>, field: "emotion" | "intent"): string | null {
  const first = lines[0]?.[field] ?? "";
  return lines.every((line) => line[field] === first) ? first : null;
}

// A field's text while it is typed, and `leave` that keeps it if it changed.
function useTyped(held: string | null, key: string, keep: (text: string) => void) {
  const [text, setText] = useState(held ?? "");
  useEffect(() => setText(held ?? ""), [held, key]);
  const leave = (typed = text): void => { if (typed.trim() !== (held ?? "")) keep(typed.trim()); };
  return { text, setText, leave };
}

export function Direction({ lines, onKeep }: DirectionProps): JSX.Element {
  const key = lines.map((line) => line.id).join();
  const emotionHeld = shared(lines, "emotion");
  const intentHeld = shared(lines, "intent");
  const emotion = useTyped(emotionHeld, key, (text) => onKeep({ emotion: text.slice(0, MOST_EMOTION) }));
  const intent = useTyped(intentHeld, key, (text) => onKeep({ intent: text }));
  const pickEmotion = (text: string): void => { emotion.setText(text); if (EMOTIONS.includes(text)) emotion.leave(text); };
  return (
    <>
      <Captioned label={t("emotion")}>
        <div onFocusOut={() => emotion.leave()} onKeyDown={(event) => { if (event.key === "Enter") emotion.leave(); }}>
          <ComboBox label={t("emotion")} value={emotion.text} options={EMOTIONS} placeholder={emotionHeld === null ? t("they differ") : t("as the voice is")}
            onInput={(event) => pickEmotion(event.currentTarget.value)} /></div>
      </Captioned>
      <Captioned label={t("intent")}>
        <TextArea bare className="notes-box" rows={2} label={t("intent")} value={intent.text} maxLength={MOST_INTENT} placeholder={intentHeld === null ? t("they differ") : t("what they want from whoever listens")}
          onInput={(event) => intent.setText(event.currentTarget.value)} onBlur={() => intent.leave()} onSubmit={() => intent.leave()} />
      </Captioned>
    </>
  );
}
