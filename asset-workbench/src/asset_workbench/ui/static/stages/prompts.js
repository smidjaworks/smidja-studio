"use strict";

// Prompts stage: an anchor and a count -> a batch of variation prompts written
// by the LLM, which the user then edits and culls before saving prompts.json.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import { useProgress } from "../progress.js";
import { useBanner } from "../banner.js";
import { NumberField, Select, TextField } from "../components.js";
import { IconTrash } from "../icons.js";
import * as api from "../api.js";

export function PromptsStage({ onChanged, onContinue }) {
  const track = useProgress();
  const showBanner = useBanner();
  const [anchor, setAnchor] = useState("");
  const [count, setCount] = useState(8);
  const [target, setTarget] = useState("qwen");
  const [axes, setAxes] = useState("");
  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.prompts
      .read()
      .then((data) => {
        setRows(data.prompts);
        if (data.defaults?.target_model) setTarget(data.defaults.target_model);
        if (data.request?.anchor) setAnchor(data.request.anchor);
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
    };
    track("writing prompts", (id) => api.prompts.generate(body, id))
      .then((data) => { setRows(data.prompts); onChanged && onChanged(); })
      .catch((e) => showBanner(e, true))
      .finally(() => setBusy(false));
  };

  const editRow = (index, prompt) =>
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r, prompt } : r)));
  const removeRow = (index) => setRows((rs) => rs.filter((_, i) => i !== index));

  const apply = () =>
    api.prompts
      .edit(rows.map(({ label, prompt, axes }) => ({ label, prompt, axes })))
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
          <button class="btn filled" disabled=${busy || !anchor.trim()} onClick=${generate}>
            ${busy ? "writing…" : "generate"}</button>
        </div>
      </div>
      <div class="stage-body">
        <label class="field"><span>anchor prompt (or a rough idea)</span>
          <textarea value=${anchor} onInput=${(e) => setAnchor(e.target.value)}
            placeholder="A 2D pixel art sprite of a deer, side view, flat white background"></textarea></label>
        <div class="fields">
          <${NumberField} label="count" min="1" value=${count}
            onInput=${(e) => setCount(e.currentTarget.value)} />
          <${Select} label="target model" value=${target} options=${["qwen", "h3"]}
            onChange=${(e) => setTarget(e.currentTarget.value)} />
          <${TextField} label="axes (optional, comma-separated)" value=${axes}
            placeholder="element, rarity tier"
            onInput=${(e) => setAxes(e.currentTarget.value)} />
        </div>
      </div>

      ${rows.length > 0 &&
      html`<div class="stage-head section">
          <span class="stage-title">${rows.length} prompts</span>
          <span class="grow"></span>
          <div class="actions">
            <button class="btn tonal" onClick=${apply}>apply edits</button>
            <button class="btn filled" onClick=${save}>save prompts.json</button>
          </div>
        </div>
        <div class="stage-body">
          ${rows.map(
            (row, i) => html`<div class="prompt-row" key=${row.index}>
              <div class="label">${row.label}
                <span class="grow"></span>
                <button class="btn text small" onClick=${() => removeRow(i)}>
                  <${IconTrash} size=${13} /> remove</button></div>
              <textarea value=${row.prompt} onInput=${(e) => editRow(i, e.target.value)}></textarea>
              ${row.axes?.length ? html`<div class="axes">${row.axes.join(" · ")}</div>` : ""}
            </div>`
          )}
        </div>`}
    </div>
  `;
}
