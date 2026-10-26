"use strict";

// The settings dialog, in tabs: the ComfyUI host (with a connection test), the LLM provider and its key and the
// target model (with a connection test that tries the form's live values), the library
// folder, the programs images open in, the look, and whether the title bar offers the log
// dock. Every setting is kept the moment it is changed (audit canvas 2026-10-23, 6A): a text
// field when it is left or Enter is pressed, a choice when it is made. The key alone waits for
// "store key", so a secret is never written because the focus happened to move. The key is
// write-only here -- the server keeps it in the OS keyring and never sends it back.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Segmented, SelectBox, Switch, Tabs, TARGET_MODELS, TextField } from "../ui/components.js";
import { THEMES, useTheme } from "../lib/hooks.js";
import { IconActivity, IconAlert, IconCheck } from "../ui/icons.js";
import { EditorsSection } from "./editors.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { LANGUAGES, errorText, language, t } from "../lib/i18n.js";
import { setLanguage } from "../lib/language.js";

// Settings grouped by what they drive: the renderer (ComfyUI), the prompt
// writer (LLM), and where kept images land (library). Each group is a tab.
const COMFY_FIELDS = [
  ["comfy_host", "ComfyUI host"],
  ["workflow_dir", "workflow folder"],
];
const LLM_FIELDS = [
  ["llm_base_url", "LLM base URL"],
  ["llm_model", "LLM model"],
];
const LIBRARY_FIELDS = [["library_path", "library folder"]];
const TEXT_FIELDS = [...COMFY_FIELDS, ...LLM_FIELDS, ...LIBRARY_FIELDS];
export const TABS = ["comfyui", "llm", "library", "programs", "appearance", "log"];
// How long "saved ✓" stays by a field.
const SAVED_MS = 1800;

// The tab last looked at, so the dialog opens where it was left within a session.
let lastTab = "comfyui";

export function Settings({ settings, tab: wanted, onChanged, onClose }) {
  const showBanner = useBanner();
  const look = useTheme();
  const [form, setForm] = useState(() => ({ ...(settings || {}) }));
  const [tab, setTabNow] = useState(() => (TABS.includes(wanted) ? wanted : lastTab));
  const setTab = (id) => { lastTab = id; setTabNow(id); };
  // The connection test is its own little state machine next to the form, so a
  // result stays on screen until the user edits and re-tests.
  const [test, setTest] = useState({ status: "idle" });
  const [comfyTest, setComfyTest] = useState({ status: "idle" });
  // Per field: "saved" for a moment after it was kept, or the reason it was not.
  const [marks, setMarks] = useState({});
  const [key, setKey] = useState("");
  useEffect(() => { setForm((f) => ({ ...(settings || {}), ...pendingOf(f) })); }, [settings]);

  // The text fields typed into and not yet kept, so a settings read does not wipe them.
  const pendingOf = (f) => Object.fromEntries(TEXT_FIELDS.map(([k]) => k)
    .filter((k) => (f[k] ?? "") !== (settings?.[k] ?? "")).map((k) => [k, f[k]]));

  const timers = useRef({});
  useEffect(() => () => Object.values(timers.current).forEach(clearTimeout), []);
  const mark = (keys, value) => {
    setMarks((m) => ({ ...m, ...Object.fromEntries(keys.map((k) => [k, value])) }));
    if (value !== "saved") return;
    for (const k of keys) {
      clearTimeout(timers.current[k]);
      timers.current[k] = setTimeout(() => setMarks((m) => (m[k] === "saved" ? { ...m, [k]: null } : m)), SAVED_MS);
    }
  };

  // Keep a change now. `keys` are the fields it marks as saved (or as refused).
  const keep = (patch, keys = Object.keys(patch)) =>
    api.settings.update(patch)
      .then((saved) => { mark(keys, "saved"); onChanged(saved); return true; })
      .catch((e) => { mark(keys, errorText(e)); return false; });

  const changedText = () => Object.fromEntries(TEXT_FIELDS.map(([k]) => k)
    .filter((k) => (form[k] ?? "") !== (settings?.[k] ?? "")).map((k) => [k, form[k] ?? ""]));
  const keepField = (k) => {
    const value = form[k] ?? "";
    return value !== (settings?.[k] ?? "") ? keep({ [k]: value }) : Promise.resolve(true);
  };
  // Closed straight from a field (Esc, ×): what was typed is kept, as leaving the field would.
  const close = () => {
    const patch = changedText();
    if (Object.keys(patch).length) keep(patch);
    onClose();
  };

  const field = ([k, label]) => html`<label class="field" key=${k}>
    <span>${label}${marks[k] === "saved" && html` <span class="field-saved"><${IconCheck} size="xs" /> saved</span>`}</span>
    <${TextField} bare className="" value=${form[k] ?? ""}
      onInput=${(e) => { const v = e.currentTarget.value; setForm((f) => ({ ...f, [k]: v })); if (marks[k] && marks[k] !== "saved") mark([k], null); }}
      onBlur=${() => keepField(k)} onEnter=${() => keepField(k)} />
    ${marks[k] && marks[k] !== "saved" && html`<p class="note-error">${marks[k]}</p>`}
  </label>`;

  const provider = form.llm_provider ?? "local";
  const providers = settings?.providers ?? [];
  // Picking a known provider fills in its endpoint and a default model (both still
  // editable), and is kept at once; "custom" leaves whatever is there for the user to set.
  const pickProvider = (id) => {
    setTest({ status: "idle" });
    // A typed key belongs to the provider it was typed for; carrying it over
    // would store (or test) one vendor's key against another's endpoint.
    setKey("");
    const preset = providers.find((p) => p.id === id);
    const patch = { llm_provider: id };
    if (preset && id !== "custom") {
      patch.llm_base_url = preset.base_url;
      // Keep the user's model when the preset has no opinion of its own.
      if (preset.default_model) patch.llm_model = preset.default_model;
    }
    setForm((f) => ({ ...f, ...patch }));
    keep(patch);
  };

  const [forgetting, setForgetting] = useState(false);
  const clearKey = () =>
    api.settings
      .clearKey(provider)
      .then((saved) => { showBanner.done("key removed"); onChanged(saved); })
      .catch((e) => showBanner.error(e));
  const storeKey = () =>
    keep({ llm_provider: provider, llm_api_key: key }, ["llm_api_key"]).then((ok) => { if (ok) { setKey(""); showBanner.done("key stored"); } });

  const keyStored = !!settings?.keys_set?.[provider];
  const needsKey = providers.find((p) => p.id === provider)?.needs_key;

  // Test the values in the form, so an endpoint or a key can be checked before it is kept.
  // A typed key goes along; a blank one lets the server fall back to the keyring.
  const runTest = () => {
    setTest({ status: "testing" });
    const body = { llm_provider: provider, llm_base_url: form.llm_base_url ?? "", llm_model: form.llm_model ?? "" };
    if (key) body.llm_api_key = key;
    api.settings
      .test(body)
      .then((r) => setTest(r.ok ? { status: "ok", model: r.model, ms: r.ms } : { status: "err", error: errorText(r.error), hint: r.hint }))
      .catch((e) => setTest({ status: "err", error: String(e) }));
  };

  // ComfyUI is asked at the host kept in settings, so a host typed and not yet kept is kept
  // first (as leaving the field would); a refused host says why under its field instead.
  const runComfyTest = () => {
    setComfyTest({ status: "testing" });
    keepField("comfy_host")
      .then((kept) => (kept ? api.comfy.health(true) : null))
      .then((r) => setComfyTest(r === null ? { status: "idle" }
        : r.ok ? { status: "ok", version: r.version, ms: r.ms } : { status: "err", error: r.error?.message, hint: `host: ${r.host}` }))
      .catch((e) => setComfyTest({ status: "err", error: String(e.message || e) }));
  };

  return html`<${Dialog} size="medium" label="settings" className="settings" onClose=${close}>
      <${DialogHeader} title="settings" onClose=${close} />
      <${Tabs} label="settings sections" value=${tab} onChange=${setTab} tabs=${TABS.map((id) => [id, id])} />
      <div class="dialog-body" role="tabpanel" aria-label=${tab}>
        ${tab === "comfyui" && html`${COMFY_FIELDS.map(field)}
          <${TestRow} test=${comfyTest} onTest=${runComfyTest} idle="asks this host for its version"
            testing=${`asking ${form.comfy_host || "the host"}…`}
            ok=${html`connected<span class="test-meta"> · ComfyUI ${comfyTest.version || "(version not said)"} · answered in ${comfyTest.ms} ms</span>`} />
          <p class="hint">The ComfyUI host must be reachable for the generate stage. A field is kept when you leave it.</p>`}

        ${tab === "llm" && html`<div class="field" key="llm_provider">
            <span>LLM provider${marks.llm_provider === "saved" && html` <span class="field-saved"><${IconCheck} size="xs" /> saved</span>`}</span>
            <${SelectBox} label="LLM provider" value=${provider}
              options=${providers.map((p) => [p.id, p.label, p.needs_key ? "needs a key" : ""])}
              onChange=${(e) => pickProvider(e.currentTarget.value)} />
          </div>
          ${LLM_FIELDS.map(field)}
          <div class="field" key="llm_api_key">
            <span>LLM API key (write-only)${keyStored ? " (set)" : ""}</span>
            <div class="key-row">
              <${TextField} bare className="" type="password" label="LLM API key" value=${key}
                onInput=${(e) => { setKey(e.currentTarget.value); if (marks.llm_api_key) mark(["llm_api_key"], null); }}
                onEnter=${() => key && storeKey()} />
              <button class="btn tonal small" disabled=${!key} onClick=${storeKey}>store key</button>
              ${keyStored && html`<button class="btn text small" onClick=${() => setForgetting(true)}>remove stored ${provider} key…</button>`}
            </div>
            ${marks.llm_api_key && marks.llm_api_key !== "saved" && html`<p class="note-error">${marks.llm_api_key}</p>`}
          </div>
          <div class="field" key="target_model">
            <span>target model${marks.target_model === "saved" && html` <span class="field-saved"><${IconCheck} size="xs" /> saved</span>`}</span>
            <${SelectBox} label="target model" value=${form.target_model ?? "qwen"} options=${TARGET_MODELS}
              onChange=${(e) => { const v = e.currentTarget.value; setForm((f) => ({ ...f, target_model: v })); keep({ target_model: v }); }} />
          </div>
          ${forgetting && html`<${RemoveDialog} what=${`the stored ${provider} key`} kind="key"
            stays=${`It is deleted from the system keyring; to use ${provider} again, paste the key in once more.`}
            onConfirm=${clearKey} onClose=${() => setForgetting(false)} />`}
          ${needsKey && !keyStored && !key &&
          html`<p class="hint">${provider} needs an API key; enter one above.</p>`}

          <${TestRow} test=${test} onTest=${runTest} idle="sends one tiny completion to this endpoint"
            testing=${`testing ${form.llm_model || "the model"}…`}
            ok=${html`connected<span class="test-meta"> · replied in ${test.ms} ms · ${test.model}</span>`} />
          <p class="hint">The LLM endpoint must be reachable for the prompts stage. The key is kept in your OS keyring, one per provider, and never shown back.</p>`}

        ${tab === "library" && LIBRARY_FIELDS.map(field)}

        ${tab === "programs" && html`<${EditorsSection} />`}

        ${tab === "appearance" && html`<div class="field" key="theme">
            <span>theme</span>
            <${Segmented} label="theme" value=${look.everyday} options=${THEMES} onChange=${look.setEveryday} />
          </div>
          <p class="hint">${look.dark
            ? "Dark mode is on (the moon in the title bar); picking a theme turns it off."
            : "The moon in the title bar turns dark mode on over this theme, and off again."}</p>
          <div class="field" key="language">
            <span>${t("language")}</span>
            <${Segmented} label=${t("language")} value=${language} options=${LANGUAGES.map((l) => [l.id, l.name])}
              onChange=${setLanguage} />
          </div>
          <p class="hint">${t("Changing the language reloads the page.")}</p>`}

        ${tab === "log" && html`<div class="field" key="show_log">
            <${Switch} label="show the log button in the title bar" checked=${!!form.show_log}
              onChange=${(e) => { const v = e.currentTarget.checked; setForm((f) => ({ ...f, show_log: v })); keep({ show_log: v }); }} />
          </div>
          <p class="hint">The log is a dock along the bottom of the page: every change you make, each call to
            ComfyUI and the LLM, the renders and refine steps, and the server's warnings and errors, live.
            Reading is not logged. It is kept for 30 days in audit.sqlite3 in the workbench's home either way.</p>`}
      </div>
      <div class="dialog-footer">
        <button class="btn text" onClick=${close}>close</button>
      </div>
  </${Dialog}>`;
}

// A connection test under a tab's fields: the button, then what the last test said. `test` is
// {status: idle | testing | ok | err, error?, hint?}; `ok` is the line drawn once it connects.
function TestRow({ test, onTest, idle, testing, ok }) {
  return html`<div class="test">
    <div class="test-row">
      <button class="btn tonal small" disabled=${test.status === "testing"} onClick=${onTest}>
        <${IconActivity} size="md" /> ${test.status === "testing" ? "testing…" : "test connection"}
      </button>
      ${test.status === "idle" ? html`<span class="test-hint">${idle}</span>` : ""}
    </div>
    ${test.status !== "idle" &&
    html`<div class=${"test-result " + (test.status === "ok" ? "ok" : test.status === "err" ? "err" : "run")}>
      ${test.status === "testing"
        ? html`<span class="test-spinner"></span><span>${testing}</span>`
        : test.status === "ok"
        ? html`<span class="ico"><${IconCheck} size="md" /></span><span>${ok}</span>`
        : html`<span class="ico"><${IconAlert} size="md" /></span>
            <span class="test-err">${test.error}${test.hint && html`<span class="test-hint-line">${test.hint}</span>`}</span>`}
    </div>`}
  </div>`;
}
