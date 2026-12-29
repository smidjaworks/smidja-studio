// What a sound is asked to be: what the game calls it, what is heard in it, and how long it is beside
// how loud (./settings.tsx), each kept as the field is left. An action's start from words made of the
// action, kept once changed.

import type { JSX } from "preact";
import { t } from "../../../lib/i18n.js";
import { Captioned, NumberField, TextArea, TextField, number } from "../../../ui/fields.js";
import { useTyped } from "../typed.js";
import { LEAST_SECONDS, MOST_HEARD, MOST_NAME, MOST_SECONDS, isOfFiles, secondsText } from "./model.js";
import type { Effect } from "./model.js";
import { LoudField, LoudNote } from "./settings.js";
import type { SettingsProps } from "./settings.js";
import type { Change } from "./use_effects.js";

type FieldProps = { effect: Effect; onKeep: (change: Change) => Promise<boolean> };

export function CalledField({ effect, onKeep }: FieldProps): JSX.Element {
  const name = useTyped(effect.name, (text) => onKeep({ name: text }), { isRequired: true });
  return <Captioned label={t("called")}><TextField bare label={t("called")} value={name.text} maxLength={MOST_NAME} onInput={(event) => name.type(event.currentTarget.value)} onEnter={() => name.leave()} onBlur={() => name.leave()} /></Captioned>;
}

export function HeardField({ effect, onKeep }: FieldProps): JSX.Element {
  const isFiles = isOfFiles(effect);
  const words = useTyped(isFiles ? "" : effect.description || effect.draft, (text) => onKeep({ description: text }), { isRequired: !isFiles });
  return (
    <Captioned label={t("what is heard")}><TextArea bare className="notes-box" rows={3} label={t("what is heard")} value={words.text} maxLength={MOST_HEARD}
      onInput={(event) => words.type(event.currentTarget.value)} onSubmit={() => words.leave()} onBlur={() => words.leave()} />
      {isFiles ? <span class="hint">{t("Nothing written: these are from files. Write here to make some as well.")}</span>
        : !effect.sound_id && <span class="hint">{t("Say what makes the noise and on what, in English.")}</span>}</Captioned>
  );
}

const fitted = (seconds: number): string => String(Math.min(MOST_SECONDS, Math.max(LEAST_SECONDS, Number(seconds.toFixed(1)))));

function LengthField({ effect, onKeep }: FieldProps): JSX.Element {
  const { seconds } = effect;
  const length = useTyped(String(seconds), (text) => onKeep({ seconds: Number(text) }), { isRequired: true });
  // Left as something that is no number, it goes back to what it was.
  const leave = (): void => { const typed = number(length.text); if (length.text !== String(seconds)) length.leave(typed === null ? "" : fitted(typed)); };
  return (
    <div onFocusOut={leave}>
      <NumberField label={t("how long")} value={length.text} min={LEAST_SECONDS} max={MOST_SECONDS} step={0.1} unit="s" stepper={false} onInput={(event) => length.type(event.currentTarget.value)} /></div>
  );
}

// How long and how loud in one row, with what there is to know of them under it.
export function SizeFields({ effect, isHeld, onKeep }: FieldProps & { isHeld: boolean }): JSX.Element {
  const { plays_seconds: plays } = effect;
  const loud: SettingsProps = { effects: [effect], isHeld, onKeep: (processing) => onKeep({ processing }) };
  return (
    <div class="stack gap-6">
      <div class="fields sound-pair"><LengthField effect={effect} onKeep={onKeep} /><LoudField {...loud} /></div>
      <LoudNote {...loud}><span class="hint">{plays === null ? t("up to {most} s; a short sound takes as long to make as a long one", { most: MOST_SECONDS }) : t("the animation plays for {time}; up to {most} s", { time: secondsText(plays), most: MOST_SECONDS })}</span></LoudNote></div>
  );
}
