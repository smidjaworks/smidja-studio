// How a line is said: its emotion (typed, or one of those offered) and its intent, what the speaker
// wants from whoever listens. Both in English, whatever the line's own language, since that is what
// the voice model reads best. Kept when the field is left or on Enter.

import type { JSX } from "preact";
import { t } from "../../../lib/i18n.js";
import { Captioned, TextArea } from "../../../ui/fields.js";
import { ComboBox } from "../../../ui/select.js";
import { useTyped } from "../typed.js";
import { EMOTIONS, MOST_EMOTION, MOST_INTENT } from "./model.js";
import type { Line } from "./model.js";

type DirectionProps = {
  lines: ReadonlyArray<Line>;
  onKeep: (change: { emotion?: string; intent?: string }) => Promise<boolean>;
};

// What all of them have, or null where they differ.
function shared(lines: ReadonlyArray<Line>, field: "emotion" | "intent"): string | null {
  const first = lines[0]?.[field] ?? "";
  return lines.every((line) => line[field] === first) ? first : null;
}

export function Direction({ lines, onKeep }: DirectionProps): JSX.Element {
  const emotionHeld = shared(lines, "emotion");
  const intentHeld = shared(lines, "intent");
  const emotion = useTyped(emotionHeld, (text) => onKeep({ emotion: text }));
  const intent = useTyped(intentHeld, (text) => onKeep({ intent: text }));
  // Enter on a suggestion takes it, which keeps it already.
  const keepOnEnter = (event: KeyboardEvent): void => { if (event.key === "Enter" && !event.defaultPrevented) emotion.leave(); };
  return (
    <>
      <Captioned label={t("emotion")}>
        <div onFocusOut={() => emotion.leave()} onKeyDown={keepOnEnter}>
          <ComboBox label={t("emotion")} value={emotion.text} options={EMOTIONS} placeholder={emotionHeld === null ? t("they differ") : t("as the voice is")}
            onInput={(event) => emotion.type(event.currentTarget.value.slice(0, MOST_EMOTION))} onPick={(picked) => emotion.leave(picked)} /></div>
      </Captioned>
      <Captioned label={t("intent")}>
        <TextArea bare className="notes-box" rows={2} label={t("intent")} value={intent.text} maxLength={MOST_INTENT} placeholder={intentHeld === null ? t("they differ") : t("what they want from whoever listens")}
          onInput={(event) => intent.type(event.currentTarget.value)} onBlur={() => intent.leave()} onSubmit={() => intent.leave()} />
      </Captioned>
    </>
  );
}
