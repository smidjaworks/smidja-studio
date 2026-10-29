"use strict";

// "From an image" on the prompts step: pick a picture, say what to look for, and
// get the answer back as lines to tick. It only reads and reports; the stage owns
// the anchor and the rules, so inserting is the stage's to do (onInsert).

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useJob, useProgress } from "../state/progress.js";
import { useBanner } from "../ui/banner.js";
import { Check, Segmented } from "../ui/toggles.js";
import { Select } from "../ui/select.js";
import { TextField } from "../ui/fields.js";
import { IconCheck, IconStar } from "../ui/icons.js";
import { PicturePicker, rememberPicture } from "../shared/picturepicker.js";
import { ComfyOffline } from "../shared/comfy_status.js";
import { describeOption } from "../shared/pipeline_kind.js";
import * as api from "../lib/api.js";
import { Chip, ChipGroup } from "../ui/chip.js";
import { isSendable, sourceOf } from "../shared/sources.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { Thumb } from "../shared/thumb.js";

const SHAPES = [["labelled", "labelled lines"], ["free", "free text"]];
const DETAILS = [["short", "short"], ["normal", "normal"], ["long", "long"]];
const TEMPERATURES = [0.2, 0.7, 1.0];
const TARGET_NAME = { anchor: "to anchor", rules: "to rules" };

function Field({ label, value, options, onChange }) {
  return html`<div class="dsc-seg-field"><div class="dsc-lbl">${label}</div>
    <${Segmented} label=${label} value=${value} options=${options} onChange=${onChange} /></div>`;
}

function Result({ result, items, setItems, showRaw, setShowRaw, asked }) {
  const change = (index, patch) => setItems((now) => now.map((it, i) => (i === index ? { ...it, ...patch } : it)));
  return html`<div class="dsc-result">
    <div class="dsc-asked hint">asked: “${asked.length > 120 ? asked.slice(0, 120) + "…" : asked}”</div>
    ${result.prose && html`<p class="note-warn" role="note">note: the model answered in prose, so it is shown as one block.
      Tick what you want, or ask again with “labelled lines”.</p>`}
    ${items.length === 0 && html`<p class="hint">the model answered with nothing; ask again</p>`}
    ${items.map((it, i) => html`<div class="dsc-row" key=${i}>
      <${Check} checked=${it.on} ariaLabel=${"use " + it.label} onChange=${(e) => change(i, { on: e.currentTarget.checked })} />
      <span class="dsc-key">${it.label}</span>
      <textarea class="dsc-val" rows="2" aria-label=${it.label} value=${it.text}
        onInput=${(e) => change(i, { text: e.currentTarget.value })}></textarea>
      <${Chip} on=${it.target === "rules"} title="where this line goes"
        onClick=${() => change(i, { target: it.target === "rules" ? "anchor" : "rules" })}>${TARGET_NAME[it.target]}<//>
    </div>`)}
    <button type="button" class="btn text small" onClick=${() => setShowRaw(!showRaw)}>${showRaw ? "hide" : "show"} raw text</button>
    ${showRaw && html`<pre class="dsc-raw">${result.raw}</pre>`}
  </div>`;
}

// `initial` is the picture an earlier describe was made from (as the saved batch keeps it): the dialog
// then opens on the question, with that picture and the settings used, to ask again.
export function DescribeDialog({ onInsert, onClose, initial = null }) {
  const track = useProgress();
  const { job } = useJob("describe");
  const showBanner = useBanner();
  const [config, setConfig] = useState(null);
  const [picked, setPicked] = useState(() => initial && {
    kind: "reference", id: initial.file.split("/").pop(), name: initial.name || initial.file.split("/").pop(),
    detail: initial.origin || "", preview: api.prompts.referenceUrl(initial.file, 160),
  });
  // The dialog opens on choosing the picture, and folds it into a strip once chosen.
  const [choosing, setChoosing] = useState(!initial);
  const [presetId, setPresetId] = useState("all");
  const [question, setQuestion] = useState(initial?.question || "");
  const [shape, setShape] = useState(initial?.shape || "labelled");
  const [detail, setDetail] = useState(initial?.detail || "normal");
  const [temperature, setTemperature] = useState(initial?.temperature ?? 0.7);
  const [workflow, setWorkflow] = useState("");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [items, setItems] = useState([]);
  const [showRaw, setShowRaw] = useState(false);
  const [styleName, setStyleName] = useState(null);
  // The name a question is being saved under (null: not saving), and a preset waiting to be removed.
  const [presetName, setPresetName] = useState(null);
  const [removing, setRemoving] = useState(false);
  // What the last answer was made from on the server: the stored copy of the picture and the pipeline.
  const [used, setUsed] = useState(null);

  const load = (then) => api.describe.state().then((d) => { setConfig(d); then && then(d); })
    .catch((e) => showBanner.error(e));
  useEffect(() => {
    load((d) => {
      // The pipeline used before, if it is still there; otherwise the one set up now.
      const same = initial?.workflow && d.workflows.some((w) => w.ref === initial.workflow);
      setWorkflow(same ? initial.workflow : d.workflow || "");
      if (initial?.question) {
        const asked = d.presets.find((p) => p.text === initial.question);
        setPresetId(asked ? asked.id : "");
        return;
      }
      const first = d.presets.find((p) => p.id === "all") || d.presets[0];
      if (first) { setPresetId(first.id); setQuestion(first.text); }
    });
  }, []);

  const presets = config ? config.presets : [];
  const preset = presets.find((p) => p.id === presetId) || null;
  const choose = (p) => { setPresetId(p.id); setQuestion(p.text); };
  const edited = !preset || preset.text !== question;

  const startSaving = () => setPresetName(preset && !preset.builtin ? preset.name : "");
  const savePreset = () => {
    const name = (presetName || "").trim();
    if (!name) return;
    const id = preset && !preset.builtin && !edited ? preset.id : null;
    api.describe.savePreset(name, question, id)
      .then((d) => {
        setConfig((c) => ({ ...c, presets: d.presets }));
        setPresetId(d.saved.id);
        setPresetName(null);
        showBanner.done(`saved “${d.saved.name}”`);
      })
      .catch((e) => showBanner.error(e));
  };
  const removePreset = () =>
    api.describe.removePreset(preset.id)
      .then((d) => {
        setConfig((c) => ({ ...c, presets: d.presets }));
        const back = d.presets.find((p) => p.id === preset.id);
        if (back) setQuestion(back.text); else choose(d.presets[0]);
      })
      .catch((e) => showBanner.error(e));

  const run = () => {
    const body = {
      question, shape, detail, temperature, workflow: workflow || null,
      ...(isSendable(picked.kind) ? { [sourceOf(picked).field]: picked.id }
        : picked.kind === "reference" ? { reference: picked.id }
        : { upload: { name: picked.name, data: picked.data } }),
    };
    setRunning(true);
    track("describing image", (id) => api.describe.run(body, id), { stage: "describe" })
      .then((data) => {
        rememberPicture(picked);
        setUsed({ reference: data.reference, workflow: data.workflow });
        setResult(data);
        // Style words are ticked to start with only where they were asked for; every line is, here, since asking was the point.
        setItems(data.items.map((it) => ({ ...it, on: true })));
        setShowRaw(false);
      })
      .catch((e) => showBanner.error(e))
      .finally(() => setRunning(false));
  };

  const ticked = items.filter((it) => it.on && it.text.trim());
  const lines = (target) => ticked.filter((it) => it.target === target).map((it) => it.text.trim());
  const insert = (replaceAnchor) => {
    onInsert({
      anchor: lines("anchor"), rules: lines("rules"), replaceAnchor,
      source: {
        name: picked.name, preview: picked.preview,
        // What the saved batch keeps, so the picture can be asked again later.
        image: used && used.reference && {
          file: used.reference, name: picked.name, origin: picked.detail || "", question, shape, detail, temperature,
          ...(used.workflow ? { workflow: used.workflow } : {}),
        },
      }, question,
    });
    onClose();
  };
  const saveStyle = () => {
    const name = styleName.trim();
    if (!name) return;
    api.promptLibrary.saveStyle(name, lines("rules").join("; "))
      .then(() => { showBanner.done(`saved style “${name}”`); setStyleName(null); })
      .catch((e) => showBanner.error(e));
  };

  const noPipeline = config && !config.workflow;
  return html`<${Dialog} size="large" className="dsc" label="describe an image" locked=${running} onClose=${onClose}>
      <${DialogHeader} title=${result ? "what the model saw" : "describe an image"} disabled=${running} onClose=${onClose}
        step=${!result && (choosing ? "1 of 2 · choose a picture" : "2 of 2 · ask")} />
      ${!result && choosing && html`<div class="dialog-body">
        <${PicturePicker} picked=${picked} onPick=${setPicked}
          onUse=${(p) => { setPicked(p); setChoosing(false); }} /></div>`}
      ${!result && !choosing && picked && html`<div class="dsc-picked">
        <${Thumb} src=${picked.preview} lazy=${false} />
        <span class="hint grow"><b>${picked.name}</b><br />${picked.detail}</span>
        <button type="button" class="btn tonal small" disabled=${running} onClick=${() => setChoosing(true)}>change picture</button></div>`}
      ${!result && !choosing && html`<div class="dialog-body dsc-form">
        <${ComfyOffline} what="describing" />
        <div class="dsc-ask">
          <div class="dsc-lbl">start from</div>
          <${ChipGroup} className="tag-row" label="question presets" value=${presetId}
            onChange=${(id) => choose(presets.find((p) => p.id === id))}
            options=${presets.map((p) => [p.id, p.builtin ? p.name : html`<${IconStar} size="xs" filled /> ${p.name}`])} />
          <label class="field"><span>what should it look for?</span>
            <textarea rows="6" value=${question} onInput=${(e) => setQuestion(e.currentTarget.value)}></textarea></label>
          ${presetName === null
            ? html`<div class="actions">
              <button type="button" class="btn tonal small" disabled=${!question.trim()} onClick=${startSaving}>save as preset…</button>
              ${preset && ((!preset.builtin) || preset.edited) && html`<button type="button" class="btn text small"
                onClick=${() => (preset.builtin ? removePreset() : setRemoving(true))}>
                ${preset.builtin ? "reset preset" : "remove preset…"}</button>`}
            </div>`
            : html`<div class="actions">
              <${TextField} bare label="preset name" placeholder="name this question" value=${presetName} maxLength="60"
                autoFocus onInput=${(e) => setPresetName(e.currentTarget.value)} onEnter=${savePreset}
                onKeyDown=${(e) => { if (e.key === "Escape") { e.stopPropagation(); setPresetName(null); } }} />
              <button type="button" class="btn text small" onClick=${() => setPresetName(null)}>cancel</button>
              <button type="button" class="btn filled small" disabled=${!presetName.trim()} onClick=${savePreset}>save preset</button>
            </div>`}
          ${removing && preset && html`<${RemoveDialog} what=${`the preset “${preset.name}”`} kind="preset"
            stays="The question goes from the presets of every game; answers already given stay."
            onConfirm=${removePreset} onClose=${() => setRemoving(false)} />`}
          <p class="hint">Your words go to the model as written. With “labelled lines” it is also asked to
            answer as <code>label: text</code> lines, which become the ticks on the next screen.</p>
          <div class="dsc-opts">
            <${Field} label="answer shape" value=${shape} options=${SHAPES} onChange=${setShape} />
            <${Field} label="detail" value=${detail} options=${DETAILS} onChange=${setDetail} />
            <${Field} label="temperature" value=${temperature}
              options=${TEMPERATURES.map((t) => [t, String(t)])} onChange=${setTemperature} />
          </div>
          ${config && config.workflows.length > 1 && html`<${Select} label="describe pipeline" value=${workflow}
            options=${config.workflows.map(describeOption)} onChange=${(e) => setWorkflow(e.currentTarget.value)} />`}
          ${noPipeline && html`<p class="note-warn" role="alert">No describe pipeline is set up. Import a workflow with a
            Generate Text node from the pipeline step, or use the bundled starter.</p>`}
        </div>
      </div>`}
      ${result && html`<div class="dialog-body"><${Result} result=${result} items=${items} setItems=${setItems}
        showRaw=${showRaw} setShowRaw=${setShowRaw} asked=${question} /></div>`}
      <div class="dialog-footer dsc-foot">
        ${!result && choosing && html`<span class="hint grow">${picked ? html`picked: <b>${picked.name}</b> · ${picked.detail}` : "choose a picture, or double-click one to use it"}</span>
          <button class="btn text" onClick=${onClose}>cancel</button>
          <button class="btn filled" disabled=${!picked} onClick=${() => setChoosing(false)}>use this picture</button>`}
        ${!result && !choosing && html`<span class="hint grow">${running ? (job && job.phase ? job.phase + "…" : "starting…") : ""}</span>
          <button class="btn text" disabled=${running} onClick=${onClose}>cancel</button>
          <button class="btn filled" disabled=${running || !picked || !question.trim() || noPipeline} onClick=${run}>
            ${running ? "describing…" : "describe"}</button>`}
        ${result && html`<span class="hint grow">${ticked.length} of ${items.length} ticked${
          lines("anchor").length || lines("rules").length ? ` · ${lines("anchor").length} to anchor, ${lines("rules").length} to rules` : ""}</span>
          <button class="btn text" onClick=${() => { setResult(null); setItems([]); setChoosing(false); }}>edit & ask again</button>
          ${styleName === null
            ? html`<button class="btn tonal" disabled=${!lines("rules").length} onClick=${() => setStyleName("")}>save style as…</button>`
            : html`<${TextField} bare className="" label="style name" placeholder="style name" value=${styleName}
                onInput=${(e) => setStyleName(e.currentTarget.value)} />
              <button class="btn tonal" disabled=${!styleName.trim()} onClick=${saveStyle}><${IconCheck} size="sm" /> save</button>`}
          <button class="btn tonal" disabled=${!ticked.length} onClick=${() => insert(true)}>replace anchor</button>
          <button class="btn filled" disabled=${!ticked.length} onClick=${() => insert(false)}>insert ${ticked.length}</button>`}
      </div>
  </${Dialog}>`;
}
