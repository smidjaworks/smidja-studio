"use strict";

// "From an image" on the prompts step: pick a picture, say what to look for, and
// get the answer back as lines to tick. It only reads and reports; the stage owns
// the anchor and the rules, so inserting is the stage's to do (onInsert).

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useJob, useProgress } from "../state/progress.js";
import { useBanner } from "../ui/banner.js";
import { Select } from "../ui/components.js";
import { IconCheck, IconX } from "../ui/icons.js";
import * as api from "../lib/api.js";

const TABS = [["renders", "renders"], ["library", "library"], ["disk", "from disk"]];
const SHAPES = [["labelled", "labelled lines"], ["free", "free text"]];
const DETAILS = [["short", "short"], ["normal", "normal"], ["long", "long"]];
const TEMPERATURES = [0.2, 0.7, 1.0];
const TARGET_NAME = { anchor: "to anchor", rules: "to rules" };

// A dropped or pasted file as base64 (the part after the comma of a data URL).
function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ name: file.name || "pasted.png", data: String(reader.result).split(",")[1], preview: reader.result });
    reader.onerror = () => reject(new Error("the file could not be read"));
    reader.readAsDataURL(file);
  });
}

function Segmented({ label, value, options, onChange }) {
  return html`<div class="dsc-seg-field"><div class="dsc-lbl">${label}</div>
    <div class="fseg" role="group" aria-label=${label}>
      ${options.map(([id, text]) => html`<button type="button" key=${id} aria-pressed=${value === id}
        class=${value === id ? "on" : ""} onClick=${() => onChange(id)}>${text}</button>`)}
    </div></div>`;
}

function Picture({ picked, onPick }) {
  const [tab, setTab] = useState("renders");
  const [renders, setRenders] = useState([]);
  const [library, setLibrary] = useState([]);
  const showBanner = useBanner();
  const fileInput = useRef(null);
  useEffect(() => {
    api.generate.images().then((d) => setRenders(d.images)).catch(() => {});
    api.library.list().then((d) => setLibrary(d.entries.filter((e) => e.exists !== false))).catch(() => {});
  }, []);

  const take = (file) => {
    if (!file) return;
    readFile(file).then((f) => onPick({ kind: "upload", name: f.name, data: f.data, preview: f.preview }))
      .catch((e) => showBanner(e, true));
  };
  const imageOf = (event) => [...(event.clipboardData || event.dataTransfer)?.files || []].find((f) => f.type.startsWith("image/"));

  const tiles = tab === "renders" ? renders : library;
  const thumb = tab === "renders" ? api.generate.thumbUrl : api.library.thumbUrl;
  const kind = tab === "renders" ? "render" : "library";
  return html`<div class="dsc-pic"
      onPaste=${(e) => { const f = imageOf(e); if (f) { e.preventDefault(); take(f); } }}>
    <div class="fseg dsc-tabs" role="tablist" aria-label="where the picture is">
      ${TABS.map(([id, text]) => html`<button type="button" role="tab" key=${id} aria-selected=${tab === id}
        class=${tab === id ? "on" : ""} onClick=${() => setTab(id)}>${text}</button>`)}
    </div>
    ${tab !== "disk"
      ? tiles.length === 0
        ? html`<p class="hint">${tab === "renders" ? "no renders held in this project yet" : "the library is empty"}</p>`
        : html`<div class="picker-grid dsc-grid">
            ${tiles.map((img) => html`<button key=${img.id} type="button"
              class=${"picker-tile" + (picked && picked.kind === kind && picked.id === img.id ? " on" : "")}
              aria-pressed=${!!picked && picked.kind === kind && picked.id === img.id}
              title=${img.prompt || img.name || ""}
              onClick=${() => onPick({ kind, id: img.id, name: img.name || img.id, preview: thumb(img.id, 200) })}>
              <img src=${thumb(img.id, 200)} alt=${img.prompt || "image"} loading="lazy" /></button>`)}
          </div>`
      : html`<div class="dsc-drop" onDragOver=${(e) => e.preventDefault()}
            onDrop=${(e) => { e.preventDefault(); take(imageOf(e)); }}>
          <span class="hint">drop an image here, paste one, or</span>
          <button type="button" class="btn tonal small" onClick=${() => fileInput.current.click()}>Browse</button>
          <input ref=${fileInput} type="file" accept="image/*" hidden aria-label="choose an image file"
            onChange=${(e) => { take(e.currentTarget.files[0]); e.currentTarget.value = ""; }} />
        </div>`}
    ${picked && html`<div class="dsc-picked">
      <img src=${picked.preview} alt="" />
      <span class="hint"><b>${picked.name}</b><br />${picked.kind === "upload" ? "from disk" : picked.kind}</span></div>`}
  </div>`;
}

function Result({ result, items, setItems, showRaw, setShowRaw, asked }) {
  const change = (index, patch) => setItems((now) => now.map((it, i) => (i === index ? { ...it, ...patch } : it)));
  return html`<div class="dsc-result">
    <div class="dsc-asked hint">asked: “${asked.length > 120 ? asked.slice(0, 120) + "…" : asked}”</div>
    ${result.prose && html`<p class="note-warn" role="note">note: the model answered in prose, so it is shown as one block.
      Tick what you want, or ask again with “labelled lines”.</p>`}
    ${items.length === 0 && html`<p class="hint">the model answered with nothing; ask again</p>`}
    ${items.map((it, i) => html`<div class="dsc-row" key=${i}>
      <input type="checkbox" checked=${it.on} aria-label=${"use " + it.label} onChange=${(e) => change(i, { on: e.currentTarget.checked })} />
      <span class="dsc-key">${it.label}</span>
      <textarea class="dsc-val" rows="2" aria-label=${it.label} value=${it.text}
        onInput=${(e) => change(i, { text: e.currentTarget.value })}></textarea>
      <button type="button" class=${"fchip" + (it.target === "rules" ? " on" : "")}
        title="where this line goes" onClick=${() => change(i, { target: it.target === "rules" ? "anchor" : "rules" })}>
        ${TARGET_NAME[it.target]}</button>
    </div>`)}
    <button type="button" class="btn text small" onClick=${() => setShowRaw(!showRaw)}>${showRaw ? "hide" : "show"} raw text</button>
    ${showRaw && html`<pre class="dsc-raw">${result.raw}</pre>`}
  </div>`;
}

export function DescribeDialog({ onInsert, onClose }) {
  const track = useProgress();
  const { job } = useJob("describe");
  const showBanner = useBanner();
  const [config, setConfig] = useState(null);
  const [picked, setPicked] = useState(null);
  const [presetId, setPresetId] = useState("all");
  const [question, setQuestion] = useState("");
  const [shape, setShape] = useState("labelled");
  const [detail, setDetail] = useState("normal");
  const [temperature, setTemperature] = useState(0.7);
  const [workflow, setWorkflow] = useState("");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [items, setItems] = useState([]);
  const [showRaw, setShowRaw] = useState(false);
  const [styleName, setStyleName] = useState(null);

  const load = (then) => api.describe.state().then((d) => { setConfig(d); then && then(d); })
    .catch((e) => showBanner(e, true));
  useEffect(() => {
    load((d) => {
      setWorkflow(d.workflow || "");
      const first = d.presets.find((p) => p.id === "all") || d.presets[0];
      if (first) { setPresetId(first.id); setQuestion(first.text); }
    });
  }, []);
  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape" && !running) onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose, running]);

  const presets = config ? config.presets : [];
  const preset = presets.find((p) => p.id === presetId) || null;
  const choose = (p) => { setPresetId(p.id); setQuestion(p.text); };
  const edited = !preset || preset.text !== question;

  const savePreset = () => {
    const name = window.prompt("name this question", preset && !preset.builtin ? preset.name : "");
    if (!name) return;
    const id = preset && !preset.builtin && !edited ? preset.id : null;
    api.describe.savePreset(name, question, id)
      .then((d) => { setConfig((c) => ({ ...c, presets: d.presets })); setPresetId(d.saved.id); showBanner(`saved “${d.saved.name}”`); })
      .catch((e) => showBanner(e, true));
  };
  const removePreset = () =>
    api.describe.removePreset(preset.id)
      .then((d) => {
        setConfig((c) => ({ ...c, presets: d.presets }));
        const back = d.presets.find((p) => p.id === preset.id);
        if (back) setQuestion(back.text); else choose(d.presets[0]);
      })
      .catch((e) => showBanner(e, true));

  const run = () => {
    const body = {
      question, shape, detail, temperature, workflow: workflow || null,
      ...(picked.kind === "render" ? { render_id: picked.id }
        : picked.kind === "library" ? { library_id: picked.id }
        : { upload: { name: picked.name, data: picked.data } }),
    };
    setRunning(true);
    track("describing image", (id) => api.describe.run(body, id), { stage: "describe" })
      .then((data) => {
        setResult(data);
        // Style words are ticked to start with only where they were asked for; every line is, here, since asking was the point.
        setItems(data.items.map((it) => ({ ...it, on: true })));
        setShowRaw(false);
      })
      .catch((e) => showBanner(e, true))
      .finally(() => setRunning(false));
  };

  const ticked = items.filter((it) => it.on && it.text.trim());
  const lines = (target) => ticked.filter((it) => it.target === target).map((it) => it.text.trim());
  const insert = (replaceAnchor) => {
    onInsert({
      anchor: lines("anchor"), rules: lines("rules"), replaceAnchor,
      source: { name: picked.name, preview: picked.preview }, question,
    });
    onClose();
  };
  const saveStyle = () => {
    const name = styleName.trim();
    if (!name) return;
    api.promptLibrary.saveStyle(name, lines("rules").join("; "))
      .then(() => { showBanner(`saved style “${name}”`); setStyleName(null); })
      .catch((e) => showBanner(e, true));
  };

  const noPipeline = config && !config.workflow;
  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && !running && onClose()}>
    <div class="dialog wide dsc" role="dialog" aria-label="describe an image">
      <div class="dialog-header"><span>${result ? "What the model saw" : "Describe an image"}</span>
        <button class="icon-btn" title="close" aria-label="close" disabled=${running} onClick=${onClose}><${IconX} size=${15} /></button></div>
      ${!result && html`<div class="dialog-body dsc-form">
        <${Picture} picked=${picked} onPick=${setPicked} />
        <div class="dsc-ask">
          <div class="dsc-lbl">start from</div>
          <div class="tag-row" role="group" aria-label="question presets">
            ${presets.map((p) => html`<button type="button" key=${p.id} class=${"fchip" + (presetId === p.id ? " on" : "")}
              aria-pressed=${presetId === p.id} onClick=${() => choose(p)}>${p.builtin ? "" : "★ "}${p.name}</button>`)}
          </div>
          <label class="field"><span>what should it look for?</span>
            <textarea rows="6" value=${question} onInput=${(e) => setQuestion(e.currentTarget.value)}></textarea></label>
          <div class="actions">
            <button type="button" class="btn tonal small" disabled=${!question.trim()} onClick=${savePreset}>save as preset…</button>
            ${preset && ((!preset.builtin) || preset.edited) && html`<button type="button" class="btn text small" onClick=${removePreset}>
              ${preset.builtin ? "reset preset" : "delete preset"}</button>`}
          </div>
          <p class="hint">Your words go to the model as written. With “labelled lines” it is also asked to answer as
            <code>label: text</code> lines, which become the ticks on the next screen.</p>
          <div class="dsc-opts">
            <${Segmented} label="answer shape" value=${shape} options=${SHAPES} onChange=${setShape} />
            <${Segmented} label="detail" value=${detail} options=${DETAILS} onChange=${setDetail} />
            <${Segmented} label="temperature" value=${temperature}
              options=${TEMPERATURES.map((t) => [t, String(t)])} onChange=${setTemperature} />
          </div>
          ${config && config.workflows.length > 1 && html`<${Select} label="describe pipeline" value=${workflow}
            options=${config.workflows.map((w) => [w.ref, w.name])} onChange=${(e) => setWorkflow(e.currentTarget.value)} />`}
          ${noPipeline && html`<p class="note-warn" role="alert">No describe pipeline is set up. Import a workflow with a
            Generate Text node from the pipeline step, or use the bundled starter.</p>`}
        </div>
      </div>`}
      ${result && html`<div class="dialog-body"><${Result} result=${result} items=${items} setItems=${setItems}
        showRaw=${showRaw} setShowRaw=${setShowRaw} asked=${question} /></div>`}
      <div class="dialog-footer dsc-foot">
        ${!result && html`<span class="hint grow">${running ? (job && job.phase ? job.phase + "…" : "starting…") : picked ? "" : "choose a picture first"}</span>
          <button class="btn tonal" disabled=${running} onClick=${onClose}>cancel</button>
          <button class="btn filled" disabled=${running || !picked || !question.trim() || noPipeline} onClick=${run}>
            ${running ? "describing…" : "describe"}</button>`}
        ${result && html`<span class="hint grow">${ticked.length} of ${items.length} ticked${
          lines("anchor").length || lines("rules").length ? ` · ${lines("anchor").length} to anchor, ${lines("rules").length} to rules` : ""}</span>
          <button class="btn text" onClick=${() => { setResult(null); setItems([]); }}>edit & ask again</button>
          ${styleName === null
            ? html`<button class="btn tonal" disabled=${!lines("rules").length} onClick=${() => setStyleName("")}>save style as…</button>`
            : html`<input type="text" aria-label="style name" placeholder="style name" value=${styleName}
                onInput=${(e) => setStyleName(e.currentTarget.value)} />
              <button class="btn tonal" disabled=${!styleName.trim()} onClick=${saveStyle}><${IconCheck} size=${13} /> save</button>`}
          <button class="btn tonal" disabled=${!ticked.length} onClick=${() => insert(true)}>replace anchor</button>
          <button class="btn filled" disabled=${!ticked.length} onClick=${() => insert(false)}>insert ${ticked.length}</button>`}
      </div>
    </div>
  </div>`;
}
