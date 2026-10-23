"use strict";

// The settings dialog, in tabs: the ComfyUI host, the LLM provider and its key and the
// target model (with a connection test that tries the form's live values before they are
// saved), the library folder, the programs images open in, the look, and whether the title bar
// offers the log dock. The key is write-only here --
// the server keeps it in the OS keyring and never sends it back.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Segmented, SelectBox, Switch, Tabs, TARGET_MODELS, TextField } from "../ui/components.js";
import { THEMES, useTheme } from "../lib/hooks.js";
import { IconActivity, IconAlert, IconCheck } from "../ui/icons.js";
import { EditorsSection } from "./editors.js";
import { useAction } from "../ui/action.js";
import { ConfirmDialog } from "../shared/confirm.js";

// Settings grouped by what they drive: the renderer (ComfyUI), the prompt
// writer (LLM), and where kept images land (library). Each group is a tab; FIELDS is
// the flat list save() walks.
const COMFY_FIELDS = [
  ["comfy_host", "ComfyUI host", "text"],
  ["workflow_dir", "workflow folder", "text"],
];
const LLM_FIELDS = [
  ["llm_base_url", "LLM base URL", "text"],
  ["llm_model", "LLM model", "text"],
  ["llm_api_key", "LLM API key (write-only)", "password"],
];
// The one setting with a fixed set of values, so it is a select, not a text box.
const TARGET_FIELD = ["target_model", "target model", "select"];
const LIBRARY_FIELDS = [["library_path", "library folder", "text"]];
const FIELDS = [...COMFY_FIELDS, ...LLM_FIELDS, TARGET_FIELD, ...LIBRARY_FIELDS];
// programs, appearance and log take effect as they are changed, so they have no save.
const TABS = ["comfyui", "llm", "library", "programs", "appearance", "log"];
const SAVED_AS_CHANGED = ["programs", "appearance", "log"];

// The tab last looked at, so the dialog opens where it was left within a session.
let lastTab = "comfyui";

export function Settings({ settings, tab: wanted, onSaved, onChanged, onClose }) {
  const showBanner = useBanner();
  const look = useTheme();
  const [form, setForm] = useState(() => ({ ...(settings || {}) }));
  const [tab, setTabNow] = useState(() => (TABS.includes(wanted) ? wanted : lastTab));
  const setTab = (id) => { lastTab = id; setTabNow(id); };
  // The connection test is its own little state machine next to the form, so a
  // result stays on screen until the user edits and re-tests.
  const [test, setTest] = useState({ status: "idle" });
  useEffect(() => { setForm({ ...(settings || {}) }); }, [settings]);

  const set = (key, value) => setForm((f) => ({ ...f, [key]: value }));

  const field = ([key, label, type]) => html`<label class="field" key=${key}>
    <span>${label}${key === "llm_api_key" && settings?.keys_set?.[provider] ? " (set)" : ""}</span>
    <${TextField} bare className="" type=${type} value=${form[key] ?? ""}
      onInput=${(e) => set(key, e.target.value)} />
  </label>`;

  const provider = form.llm_provider ?? "local";
  const providers = settings?.providers ?? [];
  // Picking a known provider fills in its endpoint and a default model (both
  // still editable); "custom" leaves whatever is there for the user to set.
  const pickProvider = (id) => {
    setTest({ status: "idle" });
    setForm((f) => {
      const preset = providers.find((p) => p.id === id);
      // A typed key belongs to the provider it was typed for; carrying it over
      // would store (or test) one vendor's key against another's endpoint.
      const next = { ...f, llm_provider: id, llm_api_key: "" };
      if (preset && id !== "custom") {
        next.llm_base_url = preset.base_url;
        // Keep the user's model when the preset has no opinion of its own.
        if (preset.default_model) next.llm_model = preset.default_model;
      }
      return next;
    });
  };

  // A switch saved the moment it is flipped; the dialog stays open.
  const saveNow = (patch) =>
    api.settings
      .update(patch)
      .then((saved) => { setForm((f) => ({ ...f, ...patch })); onChanged?.(saved); })
      .catch((e) => showBanner(e, true));

  const [forgetting, setForgetting] = useState(false);
  const clearKey = () =>
    api.settings
      .clearKey(provider)
      .then((saved) => { showBanner("key removed"); onSaved(saved); })
      .catch((e) => showBanner(e, true));

  const keyStored = !!settings?.keys_set?.[provider];
  const needsKey = providers.find((p) => p.id === provider)?.needs_key;

  // Test the values in the form, not just the saved ones, so a key or endpoint
  // can be checked before it's committed. A typed key goes along; a blank one
  // lets the server fall back to the keyring, same as a save.
  const runTest = () => {
    setTest({ status: "testing" });
    const body = { llm_provider: provider, llm_base_url: form.llm_base_url ?? "", llm_model: form.llm_model ?? "" };
    if (form.llm_api_key) body.llm_api_key = form.llm_api_key;
    api.settings
      .test(body)
      .then((r) => setTest(r.ok ? { status: "ok", model: r.model, ms: r.ms } : { status: "err", error: r.error, hint: r.hint }))
      .catch((e) => setTest({ status: "err", error: String(e) }));
  };

  // A tab is marked while its fields differ from what is saved. The typed key is never
  // echoed back, so any text in it is a change.
  const changed = (fields) => fields.some(([key]) =>
    key === "llm_api_key" ? !!form[key] : (form[key] ?? "") !== (settings?.[key] ?? ""));
  const dirty = {
    comfyui: changed(COMFY_FIELDS),
    llm: changed([...LLM_FIELDS, TARGET_FIELD]) || provider !== (settings?.llm_provider ?? "local"),
    library: changed(LIBRARY_FIELDS),
  };

  const { busy, run } = useAction();
  const save = () => {
    const patch = { llm_provider: provider };
    for (const [key] of FIELDS) {
      const value = form[key] ?? "";
      // Never resend the redacted key unless the user typed a new one.
      if (key === "llm_api_key" && !value) continue;
      patch[key] = value;
    }
    run(() => api.settings.update(patch), { say: "settings saved", onDone: onSaved });
  };

  return html`<${Dialog} size="medium" label="settings" className="settings" onClose=${onClose}>
      <${DialogHeader} title="settings" onClose=${onClose} />
      <${Tabs} label="settings sections" value=${tab} onChange=${setTab}
        tabs=${TABS.map((id) => [id, id, dirty[id]])} />
      <div class="dialog-body" role="tabpanel" aria-label=${tab}>
        ${tab === "comfyui" && html`${COMFY_FIELDS.map(field)}
          <p class="hint">The ComfyUI host must be reachable for the generate stage.</p>`}

        ${tab === "llm" && html`<div class="field" key="llm_provider">
            <span>LLM provider</span>
            <${SelectBox} label="LLM provider" value=${provider}
              options=${providers.map((p) => [p.id, p.label, p.needs_key ? "needs a key" : ""])}
              onChange=${(e) => pickProvider(e.currentTarget.value)} />
          </div>
          ${LLM_FIELDS.map(field)}
          <div class="field" key="target_model">
            <span>${TARGET_FIELD[1]}</span>
            <${SelectBox} label=${TARGET_FIELD[1]} value=${form.target_model ?? "qwen"} options=${TARGET_MODELS}
              onChange=${(e) => set("target_model", e.currentTarget.value)} />
          </div>
          ${keyStored && html`<div class="test-row">
            <button class="btn text small" onClick=${() => setForgetting(true)}>remove stored ${provider} key…</button>
          </div>`}
          ${forgetting && html`<${ConfirmDialog} title=${`remove the stored ${provider} key?`}
            body=${`It is deleted from the system keyring; to use ${provider} again, paste the key in once more.`} action="remove"
            onConfirm=${clearKey} onClose=${() => setForgetting(false)} />`}
          ${needsKey && !keyStored && !form.llm_api_key &&
          html`<p class="hint">${provider} needs an API key; enter one above.</p>`}

          <div class="test">
            <div class="test-row">
              <button class="btn tonal small" disabled=${test.status === "testing"} onClick=${runTest}>
                <${IconActivity} size=${14} /> ${test.status === "testing" ? "testing…" : "test connection"}
              </button>
              ${test.status === "idle"
                ? html`<span class="test-hint">sends one tiny completion to this endpoint</span>`
                : ""}
            </div>
            ${test.status !== "idle" &&
            html`<div class=${"test-result " + (test.status === "ok" ? "ok" : test.status === "err" ? "err" : "run")}>
              ${test.status === "testing"
                ? html`<span class="test-spinner"></span><span>testing ${form.llm_model || "the model"}…</span>`
                : test.status === "ok"
                ? html`<span class="ico"><${IconCheck} size=${15} /></span>
                    <span>connected<span class="test-meta"> · replied in ${test.ms} ms · ${test.model}</span></span>`
                : html`<span class="ico"><${IconAlert} size=${15} /></span>
                    <span class="test-err">${test.error}${test.hint && html`<span class="test-hint-line">${test.hint}</span>`}</span>`}
            </div>`}
          </div>
          <p class="hint">The LLM endpoint must be reachable for the prompts stage. The key is kept in your OS keyring, one per provider, and never shown back.</p>`}

        ${tab === "library" && LIBRARY_FIELDS.map(field)}

        ${tab === "programs" && html`<${EditorsSection} />`}

        ${tab === "appearance" && html`<div class="field" key="theme">
            <span>theme</span>
            <${Segmented} label="theme" value=${look.everyday} options=${THEMES} onChange=${look.setEveryday} />
          </div>
          <p class="hint">${look.dark
            ? "Dark mode is on (the moon in the title bar); picking a theme turns it off."
            : "The moon in the title bar turns dark mode on over this theme, and off again."}</p>`}

        ${tab === "log" && html`<div class="field" key="show_log">
            <${Switch} label="show the log button in the title bar" checked=${!!form.show_log}
              onChange=${(e) => saveNow({ show_log: e.currentTarget.checked })} />
          </div>
          <p class="hint">The log is a dock along the bottom of the page: every change you make, each call to
            ComfyUI and the LLM, the renders and refine steps, and the server's warnings and errors, live.
            Reading is not logged. It is kept for 30 days in audit.sqlite3 in the workbench's home either way.</p>`}
      </div>
      <div class="dialog-footer">
        <button class="btn text" onClick=${onClose}>close</button>
        ${!SAVED_AS_CHANGED.includes(tab) && html`<button class="btn filled" disabled=${busy} onClick=${save}>save</button>`}
      </div>
  </${Dialog}>`;
}
