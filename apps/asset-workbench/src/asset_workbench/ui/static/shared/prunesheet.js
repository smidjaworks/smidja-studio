"use strict";

// "Prune intermediates…": says what can be made again, by rule, before anything is deleted.
// The rules and their items come from the plan route, so a rule added on the server is a row
// here with no code of its own. A rule's `default` says whether it starts ticked (a way back
// to something does not); the red button deletes only what is ticked.

import { EmptyState, Loading } from "../ui/empty.js";
import { IconDisk } from "../ui/icons.js";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useBanner } from "../ui/banner.js";
import { Check } from "../ui/components.js";
import { useAction } from "../ui/action.js";
import { bytesText, plural } from "../lib/format.js";
import * as api from "../lib/api.js";

// `project` (a folder) narrows the plan to one project; `onDone(answer)` hears what was freed.
export function PruneSheet({ project, onClose, onDone }) {
  const showBanner = useBanner();
  const [plan, setPlan] = useState(null);
  const [off, setOff] = useState(null); // the ids of the rules that are not ticked
  const { busy, run } = useAction();

  useEffect(() => {
    let current = true;
    api.disk.plan(project)
      .then((found) => {
        if (!current) return;
        setPlan(found.rules);
        setOff(new Set(found.rules.filter((r) => !r.default).map((r) => r.id)));
      })
      .catch((e) => { if (current) { showBanner.error(e); onClose(); } });
    return () => { current = false; };
  }, [project]);

  const ticked = plan ? plan.filter((r) => !off.has(r.id)) : [];
  const bytes = ticked.reduce((sum, r) => sum + r.bytes, 0);
  const toggle = (id) => setOff((prev) => {
    const next = new Set(prev);
    next.has(id) ? next.delete(id) : next.add(id);
    return next;
  });
  const prune = () =>
    run(async () => {
      try {
        const items = ticked.flatMap((r) => r.items.map((i) => ({ project: i.project, rule: r.id, key: i.key })));
        onDone(await api.disk.prune(items));
      } catch (e) {
        showBanner.error(e);
      }
    });

  return html`<${Dialog} label="prune intermediates" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title="prune intermediates" onClose=${onClose} />
    <div class="dialog-body remove-body">
      <p>What can be made again from the frame sets. The sets, the renders and everything saved to the library stay.</p>
      ${plan === null
        ? html`<${Loading} inline>looking for what can be made again…<//>`
        : plan.length === 0
        ? html`<${EmptyState} inline icon=${IconDisk} title="nothing to prune">Nothing here can be made again.<//>`
        : html`<ul class="prune-rules" aria-label="what can be pruned">
            ${plan.map((r) => html`<li key=${r.id} class=${"prune-rule risk-" + r.risk}>
              <${Check} checked=${!off.has(r.id)} onChange=${() => toggle(r.id)} ariaLabel=${r.label}
                label=${html`<span class="prune-rule-text"><b>${r.label}</b>
                  <span class="hint">${r.hint} ${plural(r.count, "item")}${r.risk === "way-back" ? ", off unless you tick it." : "."}</span></span>`} />
              <span class="mono prune-rule-size">${bytesText(r.bytes)}</span>
            </li>`)}
          </ul>`}
    </div>
    <div class="dialog-footer">
      <span class="hint grow">${plan && plan.length > 0 ? `frees ${bytesText(bytes)}` : ""}</span>
      <button type="button" class="btn text" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled danger" disabled=${busy || bytes === 0} onClick=${prune}>${busy ? "removing…" : bytes > 0 ? `remove ${bytesText(bytes)}` : "remove"}</button>
    </div>
  </${Dialog}>`;
}
