// *EffectPane* (one sound place canvas 2026-12-28): the one pane a sound has. Whose it is and its
// state, when it is heard, what is heard in it and how long, then its takes with *make*. An action
// nothing is written for writes nothing until its words are changed or a take is made. With several
// sounds ticked it takes the words of those that have none.

import type { JSX } from "preact";
import { t, tc, tn } from "../../../lib/i18n.js";
import { Avatar } from "../../../shared/catalog_status.js";
import { DetailsPane, useDetailsPane } from "../../../ui/details_pane.js";
import { Captioned, TextArea } from "../../../ui/fields.js";
import { IconAudio } from "../../../ui/icons.js";
import { ServiceNotice } from "../../../ui/service_notice.js";
import { TakesHead } from "../take_parts.js";
import { CalledField, HeardField, LengthField } from "./fields.js";
import { MOST_HEARD, isOfFiles, playedOf, playsAt, soundsText, whyOf } from "./model.js";
import type { Effect } from "./model.js";
import type { GivenState } from "./page_state.js";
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

function EffectBody({ effect, effects, onCatalog }: EffectPaneProps): JSX.Element {
  const keep = (change: Change): Promise<boolean> => effects.write([{ effect, change }]);
  const { character_id: who, sound_id: written } = effect;
  const played = playedOf(effect).length;
  return (
    <>
      {effect.anim_type_id === null && written ? <CalledField effect={effect} onKeep={keep} /> : <span class="line-words">{effect.name}</span>}
      <div class="row gap-8"><span class="hint grow">{playsAt(effect)}</span>
        {who && onCatalog && <button type="button" class="btn text small" onClick={() => onCatalog(who)}>{t("in the catalog →")}</button>}</div>
      <HeardField effect={effect} onKeep={keep} />
      <LengthField effect={effect} onKeep={keep} />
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

// Several sounds: the words of those that have none, and what is added to every one's, written as
// they are made (the bar's *make*).
export function EffectsPane({ ticked, given }: { ticked: Effect[]; given: GivenState }): JSX.Element {
  const [isOpen, toggle] = usePane();
  const wordless = ticked.filter((effect) => !effect.sound_id);
  return (
    <DetailsPane label={soundsText(ticked.length)} open={isOpen} onFold={toggle} className="line-pane"
      title={wordless.length ? tn(wordless.length, "{n} has no words yet", "{n} have no words yet") : t("the same words added to all")}
      hint={wordless.length ? t("write them here, then make all {n} at once", { n: ticked.length }) : t("written as they are made")}
      more={<>
        {wordless.map((effect) => <GivenField key={effect.id} label={`${effect.who} · ${effect.name}`} value={given.wordsFor(effect)} onInput={(text) => given.setWords(effect.id, text)} />)}
        <GivenField label={t("added to each")} value={given.added} onInput={given.setAdded} placeholder={t("Close and dry, no voice, no music.")} hint={t("so they sound like one game")} /></>} />
  );
}

export function NoEffectPane(): JSX.Element {
  const [isOpen, toggle] = usePane();
  return <DetailsPane label={tc("effects", "sound")} open={isOpen} onFold={toggle} className="line-pane" empty={<p class="hint">{t("pick a sound to see it here")}</p>} />;
}
