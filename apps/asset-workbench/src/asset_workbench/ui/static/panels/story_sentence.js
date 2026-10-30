"use strict";

// "+ steps from writing…" (story canvas 2026-10-29, 2B): the second way into a quest's steps,
// beside the unfolding row. A few sentences about the quest go in; the writer's model answers
// steps, listed first with what it named: a place or a character the catalog has is a green chip,
// one it made up an amber one (the step is still added, without it). Each step is ticked to land;
// what lands is saved after the quest's steps, and the card then shows them to change like any
// other. The text stays, so "write again" asks once more. Nothing is added that was not ticked.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t, tn } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { useAction } from "../ui/action.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { Check } from "../ui/toggles.js";

const MAX = 2000;

function Named({ ok, children }) {
  return html`<span class=${"chip " + (ok ? "ok" : "warn")} title=${ok ? t("in the catalog") : t("not in the catalog; the step is added without it")}>${children}</span>`;
}

export function StepsDialog({ quest, onAdded, onClose }) {
  const [text, setText] = useState("");
  const [wrote, setWrote] = useState(null);
  const [off, setOff] = useState(new Set());
  const { busy, problem, run } = useAction({ inline: true });
  const clean = text.trim();
  const kept = wrote ? wrote.steps.filter((_, i) => !off.has(i)) : [];

  const write = () => run(() => api.story.steps.fromSentence({ quest_id: quest.id, sentence: clean }), {
    onDone: (data) => { setWrote(data); setOff(new Set()); },
  });
  const add = () => run(async () => {
    for (const step of kept) {
      await api.story.steps.save({ quest_id: quest.id, goal: step.goal, area_id: step.area_id, who: step.who_ids, needs: step.needs, gives: step.gives });
    }
    return kept.length;
  }, { onDone: (n) => onAdded(n) });
  const flip = (i) => setOff((now) => { const next = new Set(now); if (next.has(i)) next.delete(i); else next.add(i); return next; });

  return html`<${Dialog} label=${t("steps from writing")} className="story-write" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${t("steps from writing")} step=${quest.name} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body story-write-body">
      <label class="handoff-field"><span class="cap">${t("what happens in the quest?")}</span>
        <textarea class="cat-notes story-write-text" rows="4" aria-label=${t("what happens in the quest")} value=${text} maxLength=${MAX} autoFocus disabled=${busy}
          placeholder=${t("Fox Girl asks the miller for the sluice key; he will not give it up until the imps are gone from the millrace. She clears them, he softens, and she opens the sluice.")}
          onInput=${(e) => setText(e.currentTarget.value)}
          onKeyDown=${(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && clean) { e.preventDefault(); write(); } }}></textarea>
        <span class="bd-count mono">${text.length} / ${MAX}</span></label>
      ${wrote
        ? html`<div class="handoff-field"><span class="cap">${t("what lands in the quest")}</span>
            <ul class="bd-start-list story-write-list" aria-label=${t("what the writer wrote")}>
              ${wrote.steps.map((s, i) => html`<li key=${i} class=${"bd-start-row" + (off.has(i) ? " off" : "")}>
                <${Check} checked=${!off.has(i)} disabled=${busy} ariaLabel=${s.goal} onChange=${() => flip(i)}
                  label=${html`<span class="bd-start-text"><b>${s.goal}</b>
                    <span class="cat-chips">
                      ${s.where && html`<${Named} ok=${!!s.area_id}>${s.where}<//>`}
                      ${s.who.map((name, k) => html`<${Named} key=${k} ok=${!s.who_missing.includes(name)}>${name}<//>`)}
                      ${s.needs.map((f) => html`<span key=${"n" + f} class="chip info">${t("needs {flag}", { flag: f })}</span>`)}
                      ${s.gives.map((f) => html`<span key=${"g" + f} class="chip info">${t("gives {flag}", { flag: f })}</span>`)}
                    </span></span>`} /></li>`)}
            </ul>
            <span class="hint">${t("What is ticked is added after the quest's steps. Change or remove any of it there.")}</span>
          </div>`
        : html`<span class="hint">${t("The writer breaks it into steps, each with where, who, and the flags it needs and gives, listed here first: tick what should land. Ctrl+Enter writes.")}</span>`}
      ${problem && html`<div class="note-error" role="alert">${problem}</div>`}
    </div>
    <div class="dialog-footer">
      <span class="hint grow">${busy ? t("writing…") : wrote ? tn(wrote.steps.length, "the writer wrote {n} step", "the writer wrote {n} steps") : ""}</span>
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
      ${wrote && html`<button type="button" class="btn tonal" disabled=${busy || !clean} onClick=${write}>${t("write again")}</button>`}
      <button type="button" class="btn filled" disabled=${busy || !clean || (wrote && kept.length === 0)} onClick=${wrote ? add : write}>
        ${wrote ? tn(kept.length, "add {n} step", "add {n} steps") : t("write steps")}</button>
    </div>
  <//>`;
}
