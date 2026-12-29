// How loud a sound is and what else is done to it once it is made (canvas *how loud, loops, fades*
// 2026-12-28, A), of the one in the pane or of the several ticked: *LoudField*, a number that may be
// left out, with its note; *RestFold*, the rest under *more*; *SoundLevels*, how loud each of several
// is. Each is kept at once and does the takes there are anew, without making any.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { t } from "../../../lib/i18n.js";
import { useSendSoon } from "../../../lib/send_soon.js";
import { NumberField, number } from "../../../ui/fields.js";
import { MoreFold } from "../../../ui/fold_section.js";
import { Switch, checkedOf } from "../../../ui/toggles.js";
import { useTyped } from "../typed.js";
import type { Effect } from "./model.js";
import { LOUDEST, MIDDLE, MOST_FADE, QUIETEST, areCut, areLooped, commonOf, isRestSet, levelOfAll, loudGiven, loudNote, loudnessOf, restText } from "./processing.js";
import type { ProcessingChange } from "./processing.js";

// The steps are pressed several times over; the last of them is what is kept.
const STEPS_REST_MS = 500;

export type SettingsProps = { effects: Effect[]; isHeld: boolean; onKeep: (change: ProcessingChange) => Promise<boolean> };

type ChosenProps = {
  label: string; title?: string; held: number | null; placeholder: string;
  min: number; max: number; step: number; unit: string; from?: number; stepper: boolean; isHeld: boolean;
  onKeep: (value: number | null) => Promise<boolean>;
};

// A number that may be left out: kept as the field is left, or once its steps rest; emptied, it is
// not chosen again.
function ChosenNumber({ label, title, held, placeholder, min, max, step, unit, from, stepper, isHeld, onKeep }: ChosenProps): JSX.Element {
  const heldText = held === null ? "" : String(held);
  const typed = useTyped(heldText, (text) => onKeep(number(text)), { goesBack: true });
  const later = useSendSoon(STEPS_REST_MS);
  const leave = (): void => {
    if (typed.text === heldText) return;
    const value = number(typed.text);
    if (value === null && typed.text.trim()) typed.back();
    else void typed.leave(value === null ? "" : String(Math.min(max, Math.max(min, value))));
  };
  const stepTo = (text: string): void => { typed.type(text); later(() => typed.leave(text)); };
  return (
    <div onFocusOut={leave}>
      <NumberField label={label} title={title} value={typed.text} placeholder={placeholder} min={min} max={max} step={step} unit={unit} from={from} stepper={stepper} disabled={isHeld}
        onInput={(event) => typed.type(event.currentTarget.value)} onStep={(event) => stepTo(event.currentTarget.value)} /></div>
  );
}

export function LoudField({ effects, isHeld, onKeep }: SettingsProps): JSX.Element {
  return <ChosenNumber label={t("how loud")} title={t("{least} to {most}; empty: as loud as it was made", { least: QUIETEST, most: LOUDEST })} held={commonOf(effects, "level") ?? null} placeholder={loudGiven(effects)}
    min={QUIETEST} max={LOUDEST} step={1} unit="dB" from={levelOfAll(effects) ?? MIDDLE} stepper isHeld={isHeld} onKeep={(level) => onKeep({ level })} />;
}

// What there is to know once it is set, and the way back; `children` while it is not.
export function LoudNote({ effects, isHeld, onKeep, children }: SettingsProps & { children?: ComponentChildren }): JSX.Element {
  if (commonOf(effects, "level") === null) return <>{children}</>;
  return (
    <div class="sound-line"><span class="hint grow">{loudNote(effects)}</span>
      <button type="button" class="btn text small" title={t("as loud as it was made")} disabled={isHeld} onClick={() => { void onKeep({ level: null }); }}>{t("as made")}</button></div>
  );
}

function Fades({ effects, isHeld, onKeep }: SettingsProps): JSX.Element {
  const fade = (option: "fade_in" | "fade_out", label: string): JSX.Element => {
    const held = commonOf(effects, option);
    return <ChosenNumber label={label} held={held ?? null} placeholder={held === undefined ? t("differ") : t("no")} min={0} max={MOST_FADE} step={0.1} unit="s" stepper={false} isHeld={isHeld}
      onKeep={(seconds) => onKeep({ [option]: seconds || null })} />;
  };
  return <div class="fields sound-pair even">{fade("fade_in", t("fades in"))}{fade("fade_out", t("fades out"))}</div>;
}

export function RestFold(props: SettingsProps): JSX.Element {
  const { effects, isHeld, onKeep } = props;
  const [, redraw] = useState(0);
  // A switch that could not be kept goes back to how it was.
  const keep = (change: ProcessingChange): void => { void onKeep(change).then((isKept) => { if (!isKept) redraw((count: number) => count + 1); }); };
  const isLooped = areLooped(effects);
  return (
    <MoreFold summary={restText(effects)} changed={isRestSet(effects)}>
      <div class="row sound-switches">
        <Switch label={t("silence cut off")} title={t("the silence at both ends")} checked={areCut(effects)} disabled={isHeld} onChange={(event) => keep({ trim: checkedOf(event) ? null : false })} />
        <Switch label={t("loops")} checked={isLooped} disabled={isHeld} onChange={(event) => keep({ loop: checkedOf(event) || null })} /></div>
      {isLooped ? <span class="hint">{t("Its end is blended into its start, so no seam is heard, and it has no fades.")}</span> : <Fades {...props} />}
    </MoreFold>
  );
}

export function SoundLevels({ effects }: { effects: Effect[] }): JSX.Element {
  return (
    <div class="sound-levels stack gap-4" role="list" aria-label={t("how loud each is")}>
      {loudnessOf(effects).map(({ id, words, level }) => <div key={id} class="sound-line" role="listitem"><span class="hint grow one-line" title={words}>{words}</span><span class="hint mono">{level}</span></div>)}</div>
  );
}
