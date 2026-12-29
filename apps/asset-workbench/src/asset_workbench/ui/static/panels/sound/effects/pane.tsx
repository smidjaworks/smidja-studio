// *EffectPane* (one sound place canvas 2026-12-28): the one pane a sound has. Whose it is and its
// state, when it is heard, what is heard in it, how long and how loud, what else is done to it, then its
// takes with *make*. An action nothing is written for writes nothing until something of it is changed
// or a take is made. With several sounds ticked it sets how loud they all are, and takes the words of
// those that have none.

import type { JSX } from "preact";
import { t, tc, tn } from "../../../lib/i18n.js";
import { Avatar } from "../../../shared/catalog_status.js";
import { DetailsPane, useDetailsPane } from "../../../ui/details_pane.js";
import { Captioned, TextArea } from "../../../ui/fields.js";
import { IconAudio } from "../../../ui/icons.js";
import { ServiceNotice } from "../../../ui/service_notice.js";
import { TakesHead } from "../take_parts.js";
import { CalledField, HeardField, SizeFields } from "./fields.js";
import { MOST_HEARD, isOfFiles, playedOf, playsAt, soundsText, whyOf } from "./model.js";
import type { Effect } from "./model.js";
import type { GivenState } from "./page_state.js";
import { LoudField, LoudNote, RestFold, SoundLevels } from "./settings.js";
import type { SettingsProps } from "./settings.js";
import { EffectStateCell } from "./table.js";
import { Takes } from "./takes.js";
import type { Change, Effects } from "./use_effects.js";

const usePane = (): ReturnType<typeof useDetailsPane> => useDetailsPane("effects.pane");

type EffectPaneProps = { effect: Effect; effects: Effects; onCatalog: ((characterId: string) => void) | null };

// How many takes, and make: filled while what is there no longer fits.
function MakeHead({ effect, effects }: Omit<EffectPaneProps, "onCatalog">): JSX.Element {
  const { takes, tracks } = effect;
  const has = takes.some((take) => !take.dropped);
  const isHeld = isOfFiles(effect) || !!effects.down || !!effects.unready || effects.isAsking || effects.work.has(effect.id);
  return <TakesHead takes={takes.length + tracks.length} first={3} icon={IconAudio} make={has ? t("make again") : tc("effects", "make")} why={isOfFiles(effect) ? t("say what is heard first") : undefined}
    isHeld={isHeld} isNext={effect.state === "stale"} onMake={(count) => { void effects.make([effect], count); }} />;
}

// Takes there are cannot be done anew without the voice server; a sound with none can still be set.
const isHeldBack = (some: Effect[], { down, unready }: Effects): boolean => (!!down || unready?.code === "sound.server_old") && some.some((effect) => effect.takes.length > 0);

type NamedProps = Pick<EffectPaneProps, "effect" | "onCatalog"> & { onKeep: (change: Change) => Promise<boolean> };

// What it is called and when it is heard, with the way to its character's sounds: a name the game
// calls is typed, an animation's is not.
function Named({ effect, onKeep, onCatalog }: NamedProps): JSX.Element {
  const { character_id: who } = effect;
  const isTyped = effect.anim_type_id === null && !!effect.sound_id;
  const catalog = who && onCatalog && <button type="button" class="btn text small" onClick={() => onCatalog(who)}>{t("in the catalog →")}</button>;
  return (
    <>
      {isTyped && <CalledField effect={effect} onKeep={onKeep} />}
      {(!isTyped || catalog) && <div class="sound-line">{!isTyped && <span class="line-words">{effect.name}</span>}<span class="hint grow">{playsAt(effect)}</span>{catalog}</div>}
    </>
  );
}

function EffectBody({ effect, effects, onCatalog }: EffectPaneProps): JSX.Element {
  const keep = (change: Change): Promise<boolean> => effects.write([{ effect, change }]);
  const { sound_id: written } = effect;
  const isHeld = isOfFiles(effect) || isHeldBack([effect], effects);
  const played = playedOf(effect).length;
  return (
    <>
      <Named effect={effect} onKeep={keep} onCatalog={onCatalog} />
      <HeardField effect={effect} onKeep={keep} />
      <SizeFields effect={effect} isHeld={isHeld} onKeep={keep} />
      <RestFold effects={[effect]} isHeld={isHeld} onKeep={(processing) => keep({ processing })} />
      {effect.why.length > 0 && <ServiceNotice state="untested" compact>{whyOf(effect)}</ServiceNotice>}
      <MakeHead effect={effect} effects={effects} />
      {played > 1 && <span class="hint">{t("{n} in use: the game plays one of them at random", { n: played })}</span>}
      {!written && !!effect.draft && !isOfFiles(effect) && <span class="hint">{t("These words are a start, made from the action. Better ones make a better sound.")}</span>}
      <Takes effect={effect} effects={effects} />
    </>
  );
}

// `named` is what the address calls it, which stays the same as an action's first words are written.
export function EffectPane({ named, ...props }: EffectPaneProps & { named: string }): JSX.Element {
  const { effect, effects } = props;
  const [isOpen, toggle] = usePane();
  const mark = effect.who ? <Avatar name={effect.who} size="s" /> : <span class="av s line-glyph" aria-hidden="true"><IconAudio size="md" /></span>;
  return (
    <DetailsPane label={tc("effects", "sound")} open={isOpen} onFold={toggle} className="line-pane"
      title={<>{mark}<span class="grow">{effect.who || t("outside a character")}</span><EffectStateCell effect={effect} work={effects.work.get(effect.id)} /></>}
      more={<EffectBody key={named} {...props} />} />
  );
}

type GivenFieldProps = { label: string; value: string; onInput: (text: string) => void; hint?: string; placeholder?: string };

function GivenField({ label, value, onInput, hint, placeholder }: GivenFieldProps): JSX.Element {
  return (
    <Captioned label={label}><TextArea bare className="notes-box" rows={3} label={label} value={value} maxLength={MOST_HEARD} placeholder={placeholder} onInput={(event) => onInput(event.currentTarget.value)} />
      {hint && <span class="hint">{hint}</span>}</Captioned>
  );
}

// How loud the written ones are and what else is done to them, at once; how loud each is.
function SharedSettings({ written, effects }: { written: Effect[]; effects: Effects }): JSX.Element {
  const settings: SettingsProps = { effects: written, isHeld: isHeldBack(written, effects), onKeep: (processing) => effects.process(written, processing) };
  return (
    <>
      <div class="stack gap-6"><div class="fields sound-pair one"><LoudField {...settings} /></div><LoudNote {...settings} /></div>
      <RestFold {...settings} />
      <SoundLevels effects={written} />
    </>
  );
}

const wordlessText = (count: number, all: number): string => `${tn(count, "{n} has no words yet", "{n} have no words yet")}: ${t("write them here, then make all {n} at once", { n: all })}`;

// Several sounds: how loud they are and the rest of what is done to them, changed at once; then the
// words of those that have none, and what is added to every one's, written as they are made (the
// bar's *make*).
export function EffectsPane({ ticked, effects, given }: { ticked: Effect[]; effects: Effects; given: GivenState }): JSX.Element {
  const [isOpen, toggle] = usePane();
  const written = ticked.filter((effect) => effect.sound_id);
  const wordless = ticked.filter((effect) => !effect.sound_id);
  return (
    <DetailsPane label={soundsText(ticked.length)} open={isOpen} onFold={toggle} className="line-pane"
      title={wordless.length ? tn(written.length, "the same for the {n} that is written", "the same for the {n} that are written") : t("the same for all {n}", { n: ticked.length })}
      hint={t("how loud changes the takes you have, at once")}
      more={<>
        {written.length > 0 && <SharedSettings key={written.map((effect) => effect.id).join()} written={written} effects={effects} />}
        {wordless.length > 0 && <span class="hint">{wordlessText(wordless.length, ticked.length)}</span>}
        {wordless.map((effect) => <GivenField key={effect.id} label={`${effect.who} · ${effect.name}`} value={given.wordsFor(effect)} onInput={(text) => given.setWords(effect.id, text)} />)}
        <GivenField label={t("added to each")} value={given.added} onInput={given.setAdded} placeholder={t("Close and dry, no voice, no music.")} hint={t("written when you make them, so they sound like one game")} /></>} />
  );
}

export function NoEffectPane(): JSX.Element {
  const [isOpen, toggle] = usePane();
  return <DetailsPane label={tc("effects", "sound")} open={isOpen} onFold={toggle} className="line-pane" empty={<p class="hint">{t("pick a sound to see it here")}</p>} />;
}
