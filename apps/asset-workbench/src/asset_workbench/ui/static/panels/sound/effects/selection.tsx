// Several sounds at once, in the selection bar: made, so many takes of each, or taken out.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { t, tc, tn } from "../../../lib/i18n.js";
import { RemoveDialog } from "../../../shared/remove_dialog.js";
import { RemoveSelected, SelectionBar } from "../../../shared/selection_bar.js";
import { IconAudio } from "../../../ui/icons.js";
import { SelectBox } from "../../../ui/select.js";
import { MOST_TAKES } from "../take_parts.js";
import { soundsText } from "./model.js";
import type { Effect } from "./model.js";
import type { GivenState } from "./page_state.js";
import type { Effects } from "./use_effects.js";

type EffectsBarProps = { ticked: Effect[]; effects: Effects; given: GivenState; onClear: () => void; onRemove: (effects: Effect[]) => void };

export function EffectsBar({ ticked, effects, given, onClear, onRemove }: EffectsBarProps): JSX.Element {
  const [takes, setTakes] = useState(3);
  const written = ticked.filter((effect) => effect.sound_id);
  // One chosen from files has nothing to be made from until words are written for it.
  const ready = ticked.filter((effect) => !effects.work.has(effect.id) && !!given.wordsFor(effect).trim());
  const isHeld = !ready.length || !!effects.down || !!effects.unready || effects.isAsking;
  const make = (): void => { void effects.make(ready, takes, given.changesOf(ready)).then((isAsked) => { if (isAsked) { given.clear(); onClear(); } }); };
  return (
    <SelectionBar count={ticked.length} label={t("selected sounds")} onClear={onClear}>
      <button type="button" class="btn filled small" disabled={isHeld} onClick={make}><IconAudio size="sm" /> {tc("effects", "make")}</button>
      <SelectBox label={t("how many takes")} value={takes} options={Array.from({ length: MOST_TAKES }, (_, at) => ({ value: at + 1, label: tn(at + 1, "{n} take each", "{n} takes each") }))}
        onChange={(event) => setTakes(Number(event.currentTarget.value))} />
      {written.length > 0 && <RemoveSelected count={written.length} onClick={() => onRemove(written)} />}
    </SelectionBar>
  );
}

type RemoveEffectsProps = { removing: Effect[]; effects: Effects; onDone: () => void; onClose: () => void };

export function RemoveEffects({ removing, effects, onDone, onClose }: RemoveEffectsProps): JSX.Element {
  const lost = removing.flatMap((effect) => effect.takes).filter((take) => !take.library_id).length;
  const isOne = removing.length === 1;
  return (
    <RemoveDialog what={isOne ? removing[0].name : soundsText(removing.length)} action={isOne ? t("remove sound") : tn(removing.length, "remove {n} sound", "remove {n} sounds")}
      goes={lost ? [[t("takes that are not in assets"), lost]] : undefined} lead={isOne ? undefined : t("Goes with them:")}
      stays={t("A take that was used stays in assets.")} onClose={onClose}
      onConfirm={() => effects.remove(removing).then((isGone) => { if (isGone) onDone(); return isGone; })} />
  );
}
