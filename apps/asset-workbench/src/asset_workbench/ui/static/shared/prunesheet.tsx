// "Prune intermediates…": says what can be made again, by rule, before anything is deleted.
// The rules and their items come from the plan route, so a rule added on the server is a row
// here with no code of its own. A rule's `default` says whether it starts ticked (a way back
// to something does not); the red button deletes only what is ticked. A rule with a knob (how
// many of each set's older versions stay; sets canvas 2026-11-23, D2) shows it on its row, and
// the plan is asked again as it changes; a rule whose items name what of a set goes (`parts`: a
// set's versions) lists them by set, largest first.

import type { JSX } from "preact";
import { EmptyState, Loading } from "../ui/empty.js";
import { IconDisk } from "../ui/icons.js";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { useBanner } from "../ui/banner.js";
import { Check } from "../ui/toggles.js";
import { NumberField } from "../ui/fields.js";
import { useAction } from "../ui/action.js";
import { bytesText } from "../lib/format.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { toggled } from "../lib/collections.js";
import { t, tn } from "../lib/i18n.js";

type Rule = Answer<"getPrunePlan">["rules"][number];
type Item = Rule["items"][number];
type Pruned = Answer<"pruneIntermediates">;
type Knobs = Record<string, number>;

// How many of a rule's sets are named before "and N more sets".
const SETS_SHOWN = 3;

// The plan for `project` asked with the knobs as set, and the ids of the rules that are not ticked
// (those not on by default; a tick stays as it was when the plan is asked again).
function usePlan(project: string | null, onFail: (error: Error) => void) {
  const [knobs, setKnobs] = useState<Knobs>({});
  const [plan] = useAnswer(() => api.disk.plan(project, knobs).then((found) => found.rules), [project, JSON.stringify(knobs)], { onError: onFail });
  const [off, setOff] = useState<Set<string> | null>(null);
  useEffect(() => { if (plan && off === null) setOff(new Set(plan.filter((rule) => !rule.default).map((rule) => rule.id))); }, [plan]);
  const toggle = (id: string) => setOff((prev) => toggled(prev || new Set<string>(), id));
  const setKnob = (id: string, value: number) => setKnobs((prev) => ({ ...prev, [id]: value }));
  return { plan, off: off || new Set<string>(), toggle, knobs, setKnob };
}

// A rule's knob on its row (keep newest N), sent with the plan by its id.
function RuleKnob({ knob, value, onSet }: { knob: NonNullable<Rule["knob"]>; value: number; onSet: (value: number) => void }): JSX.Element {
  const handleInput = (event: { currentTarget: { value: string } }) => {
    const typed = Number(event.currentTarget.value);
    if (Number.isInteger(typed) && typed >= knob.low && typed <= knob.high) onSet(typed);
  };
  return <span class="prune-rule-knob"><NumberField label={t("keep newest")} value={value} min={knob.low} max={knob.high} onInput={handleInput} /></span>;
}

// What a rule clears, set by set, largest first: which versions go, of how many, and the size.
function RuleSets({ items }: { items: Item[] }): JSX.Element {
  const sorted = [...items].sort((a, b) => b.bytes - a.bytes);
  const rest = sorted.slice(SETS_SHOWN);
  return <ul class="prune-sets" aria-label={t("by set, largest first")}>
    {sorted.slice(0, SETS_SHOWN).map((item) => <li key={item.project + "/" + item.key}>
      <span>{item.set || item.key} <span class="hint">· {item.parts.join(" ")}</span></span>
      <span class="mono hint">{item.of !== null ? t("{n} of {of}", { n: item.parts.length, of: item.of }) : ""}</span>
      <span class="mono">{bytesText(item.bytes)}</span>
    </li>)}
    {rest.length > 0 && <li><span class="hint">{tn(rest.length, "and {n} more set", "and {n} more sets")}</span><span></span>
      <span class="mono">{bytesText(rest.reduce((sum, item) => sum + item.bytes, 0))}</span></li>}
  </ul>;
}

type RuleRowProps = { rule: Rule; isOn: boolean; onToggle: () => void; knob: number | undefined; onKnob: (value: number) => void };

// One rule: its tick, what it is and how many items, its knob, what it frees, and by set.
function RuleRow({ rule, isOn, onToggle, knob, onKnob }: RuleRowProps): JSX.Element {
  const isBySet = rule.items.some((item) => item.parts.length > 0);
  return <li class={"prune-rule risk-" + rule.risk}>
    <Check checked={isOn} onChange={onToggle} ariaLabel={rule.label}
      label={<span class="prune-rule-text"><b>{rule.label}</b>
        <span class="hint">{rule.hint} {rule.risk === "way-back" ? tn(rule.count, "{n} item, off unless you tick it.", "{n} items, off unless you tick it.")
          : tn(rule.count, "{n} item.", "{n} items.")}</span></span>} />
    {rule.knob && <RuleKnob knob={rule.knob} value={knob ?? rule.knob.default} onSet={onKnob} />}
    <span class="mono prune-rule-size">{bytesText(rule.bytes)}</span>
    {isBySet && <RuleSets items={rule.items} />}
  </li>;
}

type PruneSheetProps = { project: string | null; onClose: () => void; onDone: (answer: Pruned) => void };

// `project` (a folder) narrows the plan to one project; `onDone(answer)` hears what was freed.
export function PruneSheet({ project, onClose, onDone }: PruneSheetProps): JSX.Element {
  const showBanner = useBanner();
  const { plan, off, toggle, knobs, setKnob } = usePlan(project, (error) => { showBanner.error(error); onClose(); });
  const { busy: isBusy, problem, run } = useAction({ inline: true });
  const ticked = plan ? plan.filter((rule) => !off.has(rule.id)) : [];
  const bytes = ticked.reduce((sum, rule) => sum + rule.bytes, 0);
  const prune = () => run(() => {
    const items = ticked.flatMap((rule) => rule.items.map((item) => ({ project: item.project, rule: rule.id, key: item.key })));
    return api.disk.prune(items, knobs).then(onDone);
  });
  return <Dialog label={t("prune intermediates")} locked={isBusy} onClose={onClose}>
    <DialogHeader title={t("prune intermediates")} onClose={onClose} />
    <div class="dialog-body remove-body">
      <p>{t("What can be made again from the frame sets. The sets, the renders and everything kept in assets stay.")}</p>
      {plan === null
        ? <Loading inline>{t("looking for what can be made again…")}</Loading>
        : plan.length === 0
        ? <EmptyState inline icon={IconDisk} title={t("nothing to prune")}>{t("Nothing here can be made again.")}</EmptyState>
        : <ul class="prune-rules" aria-label={t("what can be pruned")}>
            {plan.map((rule) => <RuleRow key={rule.id} rule={rule} isOn={!off.has(rule.id)} onToggle={() => toggle(rule.id)}
              knob={rule.knob ? knobs[rule.knob.id] : undefined} onKnob={(value) => rule.knob && setKnob(rule.knob.id, value)} />)}
          </ul>}
      <DialogError error={problem} />
    </div>
    <div class="dialog-footer">
      <span class="hint grow">{plan && plan.length > 0 ? t("frees {size}", { size: bytesText(bytes) }) : ""}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled danger" disabled={isBusy || bytes === 0} aria-busy={isBusy} onClick={prune}>{isBusy ? t("removing…") : bytes > 0 ? t("remove {size}", { size: bytesText(bytes) }) : t("remove")}</button>
    </div>
  </Dialog>;
}
