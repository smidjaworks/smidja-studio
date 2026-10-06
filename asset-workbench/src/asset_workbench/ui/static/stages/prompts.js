"use strict";

// Prompts stage: an anchor and a count -> a batch of variation prompts written
// by the LLM, which the user then edits and culls before saving prompts.json.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import { useJob, useProgress } from "../progress.js";
import { PromptsJob, PromptsOutcome } from "../jobpanel.js";
import { useBanner } from "../banner.js";
import { NumberField, Select, TARGET_MODELS, TextField } from "../components.js";
import { IconCheck, IconCopy, IconPencil, IconTrash } from "../icons.js";
import * as api from "../api.js";

export function PromptsStage({ onChanged, onContinue }) {
  const track = useProgress();
  const { job, cancel } = useJob("prompts");
  const showBanner = useBanner();
  const [anchor, setAnchor] = useState("");
  const [count, setCount] = useState(8);
  const [target, setTarget] = useState("qwen");
  const [axes, setAxes] = useState("");
  const [rules, setRules] = useState("");
  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(false);
  // Set when a run was stopped or cut off part-way; the rows that arrived are kept.
  const [incomplete, setIncomplete] = useState(null);
  const writing = busy || !!job;

  useEffect(() => {
    api.prompts
      .read()
      .then((data) => {
        setRows(data.prompts);
        if (data.defaults?.target_model) setTarget(data.defaults.target_model);
        if (data.request?.anchor) setAnchor(data.request.anchor);
        if (data.request?.rules) setRules(data.request.rules);
      })
      .catch(() => {});
  }, []);

  const generate = () => {
    setBusy(true);
    const body = {
      anchor,
      count: Number(count),
      target_model: target,
      axes: axes.split(",").map((a) => a.trim()).filter(Boolean),
      rules: rules.trim() || null,
    };
    setIncomplete(null);
    track("writing prompts", (id) => api.prompts.generate(body, id), {
      stage: "prompts",
      outcome: (data) =>
        data && data.incomplete ? `Wrote ${data.count} of ${body.count} prompts` : null,
    })
      .then((data) => {
        setRows(data.prompts);
        setIncomplete(data.incomplete ? { ...data.incomplete, wanted: body.count } : null);
        onChanged && onChanged();
      })
      .catch((e) => showBanner(e, true))
      .finally(() => setBusy(false));
  };

  const editRow = (index, prompt) =>
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r, prompt } : r)));
  const removeRow = (index) => setRows((rs) => rs.filter((_, i) => i !== index));
  // Culling and expand-to-edit are client-only; they ride on the row objects
  // and are stripped before a batch is sent back to the server.
  const toggle = (index, key) =>
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r, [key]: !r[key] } : r)));
  const copyRow = (prompt) => {
    if (navigator.clipboard) navigator.clipboard.writeText(prompt).then(
      () => showBanner("prompt copied"), () => {});
  };

  // Only the kept prompts are committed; a culled one stays in the list until
  // then, so a review is reversible right up to apply/save.
  const kept = () => rows.filter((r) => !r.culled);
  const apply = () =>
    api.prompts
      .edit(kept().map(({ label, prompt, axes }) => ({ label, prompt, axes })))
      .then((data) => { setRows(data.prompts); onChanged && onChanged(); })
      .catch((e) => showBanner(e, true));

  const save = () =>
    apply()
      .then(() => api.prompts.save())
      .then((r) => { showBanner(`saved to ${r.output}`); onContinue && onContinue(); })
      .catch((e) => showBanner(e, true));

  return html`
    <div class="stage">
      <div class="stage-head">
        <span class="stage-title">write variation prompts</span>
        <span class="grow"></span>
        <div class="actions">
          <button class="btn filled" disabled=${writing || !anchor.trim()} onClick=${generate}>
            ${writing ? "writing…" : "generate"}</button>
        </div>
      </div>
      <div class="stage-body">
        <label class="field"><span>anchor prompt (or a rough idea)</span>
          <textarea value=${anchor} onInput=${(e) => setAnchor(e.target.value)}
            placeholder="A 2D pixel art sprite of a deer, side view, flat white background"></textarea></label>
        <label class="field"><span>rules for the writer (optional)</span>
          <textarea value=${rules} onInput=${(e) => setRules(e.target.value)}
            placeholder="keep each prompt under 40 words, no background description, no wings"></textarea>
          <span class="hint">length, style, things to leave out; applied to every variation</span></label>
        <div class="fields">
          <${NumberField} label="count" min="1" value=${count}
            onInput=${(e) => setCount(e.currentTarget.value)} />
          <${Select} label="target model" value=${target}
            options=${TARGET_MODELS}
            onChange=${(e) => setTarget(e.currentTarget.value)} />
          <${TextField} label="axes (optional, comma-separated)" value=${axes}
            placeholder="element, rarity tier"
            onInput=${(e) => setAxes(e.currentTarget.value)} />
        </div>
      </div>

      ${job &&
      html`<div class="stage-body">
        <${PromptsJob} job=${job} count=${Number(count)} onStop=${cancel} />
      </div>`}

      ${!job && incomplete &&
      html`<div class="stage-body">
        <${PromptsOutcome} incomplete=${incomplete} received=${rows.length} wanted=${incomplete.wanted}
          onKeep=${() => setIncomplete(null)} onRetry=${generate} />
      </div>`}

      ${!job && rows.length > 0 &&
      html`<div class="stage-head section">
          <span class="stage-title">prompts</span>
          <span class="pcount">${rows.length}</span>
          ${kept().length < rows.length &&
          html`<span class="pcount keep">${kept().length} keep</span>`}
          <span class="grow"></span>
          <div class="actions">
            <button class="btn tonal" onClick=${apply}>apply edits</button>
            <button class="btn filled" onClick=${save}>save prompts.json</button>
          </div>
        </div>
        <div class="stage-body">
          <div class="plist">
            ${rows.map(
              (row, i) => html`<div
                class=${"prow" + (row.editing ? " editing" : "") + (row.culled ? " culled" : "")}
                key=${row.index}>
                <div class="pidx">${String(i + 1).padStart(2, "0")}</div>
                <div class="pbody">
                  <div class="phead"><span class="plabel">${row.label}</span></div>
                  <div class="ptext" onClick=${() => !row.culled && toggle(i, "editing")}>${row.prompt}</div>
                  <div class="peditor">
                    <textarea value=${row.prompt} onInput=${(e) => editRow(i, e.target.value)}></textarea>
                    <div class="peditor-foot">
                      <span class="mono">${row.prompt.length} chars</span>
                      <span class="grow"></span>
                      <button class="btn tonal small" onClick=${() => toggle(i, "editing")}>done</button>
                    </div>
                  </div>
                  ${row.axes?.length
                    ? html`<div class="paxes">${row.axes.map((a) => html`<span class="chip">${a}</span>`)}</div>`
                    : ""}
                </div>
                <div class="rowacts">
                  <button class="icon-btn" title="edit" onClick=${() => toggle(i, "editing")}>
                    <${IconPencil} size=${15} /></button>
                  <button class="icon-btn" title="copy" onClick=${() => copyRow(row.prompt)}>
                    <${IconCopy} size=${15} /></button>
                  <button class=${"keep" + (row.culled ? " off" : "")} title="keep / cull"
                    onClick=${() => toggle(i, "culled")}>
                    <${IconCheck} size=${13} /><span>${row.culled ? "culled" : "keep"}</span></button>
                  <button class="icon-btn" title="remove" onClick=${() => removeRow(i)}>
                    <${IconTrash} size=${15} /></button>
                </div>
              </div>`
            )}
          </div>
        </div>`}
    </div>
  `;
}
