// "Prune intermediates…": says what can be made again, by rule, before anything is deleted.
// The rules and their items come from the plan route, so a rule added on the server is a row
// here with no code of its own. A rule's `default` says whether it starts ticked (a way back
// to something does not); the red button deletes only what is ticked.

import type { JSX } from "preact";
import { EmptyState, Loading } from "../ui/empty.js";
import { IconDisk } from "../ui/icons.js";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { useBanner } from "../ui/banner.js";
import { Check } from "../ui/toggles.js";
import { useAction } from "../ui/action.js";
import { bytesText } from "../lib/format.js";
import * as api from "../lib/api.js";
import { toggled } from "../lib/collections.js";
import { t, tn } from "../lib/i18n.js";

type Rule = Answer<"getPrunePlan">["rules"][number];
type Pruned = Answer<"pruneIntermediates">;

// The plan for `project`, and the ids of the rules that are not ticked (those not on by default).
function usePlan(project: string | null, onFail: (error: Error) => void) {
  const [plan, setPlan] = useState<Rule[] | null>(null);
  const [off, setOff] = useState<Set<string>>(() => new Set());
  useEffect(() => {
    let isCurrent = true;
    api.disk.plan(project)
      .then((found) => {
        if (!isCurrent) return;
        setPlan(found.rules);
        setOff(new Set(found.rules.filter((rule) => !rule.default).map((rule) => rule.id)));
      })
      .catch((error) => { if (isCurrent) onFail(error); });
    return () => { isCurrent = false; };
  }, [project]);
  const toggle = (id: string) => setOff((prev) => toggled(prev, id));
  return { plan, off, toggle };
}

type RuleRowProps = { rule: Rule; isOn: boolean; onToggle: () => void };

// One rule: its tick, what it is and how many items, and what it frees.
function RuleRow({ rule, isOn, onToggle }: RuleRowProps): JSX.Element {
  return <li class={"prune-rule risk-" + rule.risk}>
    <Check checked={isOn} onChange={onToggle} ariaLabel={rule.label}
      label={<span class="prune-rule-text"><b>{rule.label}</b>
        <span class="hint">{rule.hint} {rule.risk === "way-back" ? tn(rule.count, "{n} item, off unless you tick it.", "{n} items, off unless you tick it.")
          : tn(rule.count, "{n} item.", "{n} items.")}</span></span>} />
    <span class="mono prune-rule-size">{bytesText(rule.bytes)}</span>
  </li>;
}

type PruneSheetProps = { project: string | null; onClose: () => void; onDone: (answer: Pruned) => void };

// `project` (a folder) narrows the plan to one project; `onDone(answer)` hears what was freed.
export function PruneSheet({ project, onClose, onDone }: PruneSheetProps): JSX.Element {
  const showBanner = useBanner();
  const { plan, off, toggle } = usePlan(project, (error) => { showBanner.error(error); onClose(); });
  const { busy: isBusy, problem, run } = useAction({ inline: true });
  const ticked = plan ? plan.filter((rule) => !off.has(rule.id)) : [];
  const bytes = ticked.reduce((sum, rule) => sum + rule.bytes, 0);
  const prune = () => run(() => {
    const items = ticked.flatMap((rule) => rule.items.map((item) => ({ project: item.project, rule: rule.id, key: item.key })));
    return api.disk.prune(items).then(onDone);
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
            {plan.map((rule) => <RuleRow key={rule.id} rule={rule} isOn={!off.has(rule.id)} onToggle={() => toggle(rule.id)} />)}
          </ul>}
      <DialogError error={problem} />
    </div>
    <div class="dialog-footer">
      <span class="hint grow">{plan && plan.length > 0 ? t("frees {size}", { size: bytesText(bytes) }) : ""}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled danger" disabled={isBusy || bytes === 0} onClick={prune}>{isBusy ? t("removing…") : bytes > 0 ? t("remove {size}", { size: bytesText(bytes) }) : t("remove")}</button>
    </div>
  </Dialog>;
}
