"use strict";

// The settings dialog (canvas "Settings redesign" 2026-10-26: 1B″, 2B, 3B, 4B, 5B). A side list of
// sections, the services the workbench calls (ComfyUI, the LLM) over its own (library, programs,
// appearance, features, log), with a search over them all at its top. A section is a page: a head saying
// what it is for, then its settings in rows (SettingRow). A search reads every setting's name,
// hint and section in the page's language and gathers the matches from every section, live
// controls and all.
//
// Every setting is kept the moment it is changed (audit canvas 2026-10-23, 6A): a text field when
// it is left or Enter is pressed, a choice when it is made, a folder with "use this folder" (as
// every folder field: FolderField). The key alone waits for "store key", so a secret is never
// written because the focus happened to move. The key is write-only here -- the server keeps it
// in the OS keyring and never sends it back.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Segmented, Switch } from "../ui/toggles.js";
import { Tabs } from "../ui/tabs.js";
import { SelectBox } from "../ui/select.js";
import { NumberField, TextField } from "../ui/fields.js";
import { TARGET_MODELS } from "../lib/target_models.js";
import { OptionCards } from "../ui/options.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { CheckGrid } from "../ui/check_grid.js";
import { resetAllShown } from "../lib/show_parts.js";
import { THEMES, useTheme } from "../lib/hooks.js";
import {
  IconComfy, IconDownload, IconExternal, IconFlag, IconGrid, IconKeyboard, IconLibrary, IconPalette, IconSearch, IconSliders, IconSparkles, IconTerminal, IconUndo,
} from "../ui/icons.js";
import { KeyCapture } from "../ui/key_capture.js";
import { ConfirmDialog } from "../shared/confirm.js";
import { conflictsOf, defineKeys, handle, keysText, resetAllKeys, scopesNow, setBinding, useKeymapVersion } from "../lib/keymap.js";
import { knobsNow, resetAllKnobs, setKnob, useKnobsVersion } from "../lib/knobs.js";
import { useComfyHealth } from "../state/comfy.js";
import { offered, UPDATE_SEEN_PREF, useUpdates } from "../state/updates.js";
import { setPref } from "../lib/prefs.js";
import { UpdatesSection } from "./updates.js";
import { FeatureRow, FeaturesSection, useFeatureSearchRows } from "./features_section.js";
import { FolderField, useFolder } from "../shared/folder_browser.js";
import { DetectAll, ProgramsSection } from "./editors.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { errorText, language, LANGUAGES, t, tw, w } from "../lib/i18n.js";
import { setLanguage } from "../lib/language.js";

// The side list; a string heads the sections after it. Each id is also a palette command (app.js).
const SECTIONS = [
  w("services"),
  { id: "comfyui", name: w("ComfyUI"), icon: IconComfy, about: w("generate, refine and describe render here") },
  { id: "llm", name: w("LLM"), icon: IconSparkles, about: w("writes and rewrites prompts") },
  w("workbench"),
  { id: "library", name: w("assets"), icon: IconLibrary, about: w("where kept pictures land, for every game") },
  { id: "gallery", name: w("tiles and viewer"), icon: IconGrid, about: w("what tiles and the viewer show in each place; a place's show… menu changes it there") },
  { id: "programs", name: w("programs"), icon: IconExternal, about: w("the image editors “open a copy in…” offers") },
  { id: "appearance", name: w("appearance"), icon: IconPalette, about: w("how the workbench looks and which language it speaks") },
  { id: "features", name: w("features"), icon: IconFlag, about: w("what the workbench shows; turn a part off to hide it everywhere") },
  { id: "keys", name: w("keys"), icon: IconKeyboard, about: w("what each key does, in every place; click a key to change it") },
  { id: "behaviour", name: w("behaviour"), icon: IconSliders, about: w("how the places behave: sizes, steps and delays, for every game") },
  { id: "log", name: w("log"), icon: IconTerminal, about: w("a dock along the page's foot: what the workbench does, live") },
  { id: "updates", name: w("updates"), icon: IconDownload, about: w("which version this is, and whether a newer one is out") },
];
// The dialog's own key: "/" puts the cursor in the search, as it does in a place's search.
defineKeys("settings", { search: { keys: ["/"], label: w("search the settings") } });
const PAGES = /** @type {{ id: string, name: string, icon: any, about: string }[]} */ (
  SECTIONS.filter((s) => typeof s !== "string"));
export const TABS = PAGES.map((s) => s.id);
export const sectionName = (id) => tw(PAGES.find((s) => s.id === id)?.name ?? id);

// Every setting, in its section's order: what a section draws and what the search reads. The
// server's settings come from its registry (settings_registry.py, sent as `settings.described`:
// key, section, label, hint, kind, options, wide); these are the page's own rows, which the
// server does not keep, each after the row it follows.
const PAGE_ROWS = [
  { id: "programs", section: "programs", after: "library_path", label: w("programs images open in"), hint: w("Aseprite, Clip Studio Paint, Photoshop, GIMP, Krita, and what editors.yaml adds") },
  { id: "theme", section: "appearance", after: "programs", label: w("theme"), hint: w("plum dusk or light; dark mode lies over either"), wide: true },
  { id: "language", section: "appearance", after: "theme", label: w("language"), hint: w("changing it reloads the page") },
  { id: "check_now", section: "updates", after: "update_check", label: w("check now"), hint: w("asks the release feed at once") },
];
const rowsFrom = (described = []) => {
  const rows = [];
  const add = (row) => { rows.push(row); PAGE_ROWS.filter((r) => r.after === row.id).forEach(add); };
  described.forEach((d) => add({ ...d, id: d.key }));
  PAGE_ROWS.filter((r) => !rows.includes(r)).forEach((r) => rows.push(r));
  return rows;
};
// How long "saved ✓" stays by a field.
const SAVED_MS = 1800;

// A search's words, without case or accents ("slozka" finds "složka").
const fold = (text) => String(text ?? "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const matches = (row, query) => {
  const said = fold([tw(row.label), tw(row.hint), sectionName(row.section), row.label, row.hint].join(" "));
  return fold(query).split(/\s+/).filter(Boolean).every((word) => said.includes(word));
};

// The section last looked at, so the dialog opens where it was left within a session.
let lastTab = "comfyui";

export function Settings({ settings, tab: wanted, onChanged, onClose }) {
  const showBanner = useBanner();
  const look = useTheme();
  const health = useComfyHealth();
  const updates = useUpdates();
  const [asking, setAsking] = useState(false);
  const [form, setForm] = useState(() => ({ ...(settings || {}) }));
  const ROWS = rowsFrom(settings?.described);
  const ROW = Object.fromEntries(ROWS.map((r) => [r.id, r]));
  // The fields typed into: kept when left, or when the dialog closes from one.
  const TEXT_FIELDS = ROWS.filter((r) => r.kind === "text" || r.kind === "folder").map((r) => r.id);
  const [tab, setTabNow] = useState(() => (TABS.includes(wanted) ? wanted : lastTab));
  const [query, setQuery] = useState("");
  const searchRef = useRef(null);
  const setTab = (id) => { lastTab = id; setQuery(""); setTabNow(id); };
  // Opening updates is looking at the newer version: the gear's dot goes (app.js).
  const onOffer = offered(updates.status)?.version;
  useEffect(() => { if (tab === "updates" && onOffer) setPref(UPDATE_SEEN_PREF, onOffer, { scope: "global" }); }, [tab, onOffer]);
  // The connection tests are little state machines beside the form, so a result stays on
  // screen until the user edits and tests again.
  const [test, setTest] = useState({ status: "idle" });
  const [comfyTest, setComfyTest] = useState({ status: "idle" });
  // Per field: "saved" for a moment after it was kept, or the reason it was not.
  const [marks, setMarks] = useState({});
  const [key, setKey] = useState("");
  const [replacing, setReplacing] = useState(false);
  // The keymap (lib/keymap.js): redrawn as a key changes; "reset all…" asks first.
  useKeymapVersion();
  const scopes = scopesNow();
  // The knobs (lib/knobs.js), likewise.
  useKnobsVersion();
  const knobScopes = knobsNow();
  // "reset all…" asked: "keys" or "knobs", or null.
  const [resetting, setResetting] = useState(null);
  // The settings the form was last filled from: a field typed into differs from these, not from
  // the new ones (a save that answers after the dialog reopened changes a field nobody typed in).
  const filledFrom = useRef(settings);
  useEffect(() => {
    const was = filledFrom.current;
    filledFrom.current = settings;
    setForm((f) => ({ ...(settings || {}), ...pendingOf(f, was) }));
  }, [settings]);

  // The text fields typed into and not yet kept, so a settings read does not wipe them.
  const pendingOf = (f, was) => Object.fromEntries(TEXT_FIELDS
    .filter((k) => (f[k] ?? "") !== (was?.[k] ?? "")).map((k) => [k, f[k]]));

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
  const saved = (k) => marks[k] === "saved";
  const refused = (k) => (marks[k] && marks[k] !== "saved" ? marks[k] : null);

  // Keep a change now. `keys` are the fields it marks as saved (or as refused).
  const keep = (patch, keys = Object.keys(patch)) =>
    api.settings.update(patch)
      .then((answer) => { mark(keys, "saved"); onChanged(answer); return true; })
      .catch((e) => { mark(keys, errorText(e)); return false; });

  const setField = (k, v) => { setForm((f) => ({ ...f, [k]: v })); if (refused(k)) mark([k], null); };
  const keepField = (k) => {
    const value = form[k] ?? "";
    return value !== (settings?.[k] ?? "") ? keep({ [k]: value }) : Promise.resolve(true);
  };
  // Closed straight from a field (Esc, ×): what was typed is kept, as leaving the field would.
  const close = () => {
    const patch = Object.fromEntries(TEXT_FIELDS
      .filter((k) => (form[k] ?? "") !== (settings?.[k] ?? "")).map((k) => [k, form[k] ?? ""]));
    if (Object.keys(patch).length) keep(patch);
    onClose();
  };

  const text = (k, type = "text") => html`<${TextField} bare className="" type=${type} label=${tw(ROW[k].label)}
    value=${form[k] ?? ""} onInput=${(e) => setField(k, e.currentTarget.value)}
    onBlur=${() => keepField(k)} onEnter=${() => keepField(k)} />`;

  // ---- ComfyUI ----
  // ComfyUI is asked at the host kept in settings, so a host typed and not yet kept is kept
  // first (as leaving the field would); a refused host says why under its field instead.
  const runComfyTest = () => {
    setComfyTest({ status: "testing" });
    keepField("comfy_host")
      .then((kept) => (kept ? api.comfy.health(true) : null))
      .then((r) => setComfyTest(r === null ? { status: "idle" }
        : r.ok ? { status: "ok", version: r.version, ms: r.ms } : { status: "err", error: errorText(r.error) }))
      .catch((e) => setComfyTest({ status: "err", error: errorText(e) }));
  };
  // Until a test here, what the page already knows of the host kept.
  const comfy = comfyTest.status !== "idle" ? comfyTest
    : health.ok == null || health.host !== settings?.comfy_host ? { status: "idle" }
    : health.ok ? { status: "ok", version: health.version } : { status: "err", error: health.error };

  // ---- LLM ----
  const provider = form.llm_provider ?? "local";
  const providers = settings?.providers ?? [];
  // Picking a known provider fills in its endpoint and a default model (both still editable),
  // and is kept at once; "custom" leaves whatever is there for the user to set.
  const pickProvider = (id) => {
    setTest({ status: "idle" });
    // A typed key belongs to the provider it was typed for; carrying it over would store (or
    // test) one vendor's key against another's endpoint.
    setKey("");
    setReplacing(false);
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
  const keyStored = !!settings?.keys_set?.[provider];
  const needsKey = !!providers.find((p) => p.id === provider)?.needs_key;
  const [forgetting, setForgetting] = useState(false);
  const clearKey = () =>
    api.settings
      .clearKey(provider)
      .then((answer) => { showBanner.done(t("key removed")); onChanged(answer); })
      .catch((e) => showBanner.error(e));
  const storeKey = () =>
    keep({ llm_provider: provider, llm_api_key: key }, ["llm_api_key"])
      .then((ok) => { if (ok) { setKey(""); setReplacing(false); showBanner.done(t("key stored")); } });
  // Test the values in the form, so an endpoint or a key can be checked before it is kept.
  // A typed key goes along; a blank one lets the server fall back to the keyring.
  const runTest = () => {
    setTest({ status: "testing" });
    const body = { llm_provider: provider, llm_base_url: form.llm_base_url ?? "", llm_model: form.llm_model ?? "" };
    if (key) body.llm_api_key = key;
    api.settings
      .test(body)
      .then((r) => setTest(r.ok ? { status: "ok", model: r.model, ms: r.ms } : { status: "err", error: errorText(r.error), hint: r.hint }))
      .catch((e) => setTest({ status: "err", error: errorText(e) }));
  };

  // ---- one setting's control: a section draws them in order, a search the ones it found ----
  // By kind, for a setting the registry describes: a text field kept when left, a folder kept with
  // "use this folder", a choice or a switch kept when made.
  const pick = (k, v) => { setForm((f) => ({ ...f, [k]: v })); keep({ [k]: v }); };
  const byKind = {
    text: (r) => text(r.id),
    folder: (r) => html`<${FolderSetting} name=${tw(r.label)} value=${form[r.id] ?? ""}
      kept=${settings?.[r.id] ?? ""} onChange=${(v) => setField(r.id, v)} onKeep=${() => keepField(r.id)} />`,
    choice: (r) => html`<${SelectBox} label=${tw(r.label)} value=${form[r.id] ?? r.options?.[0]?.value}
      options=${(r.options ?? []).map((o) => [o.value, tw(o.label)])} onChange=${(e) => pick(r.id, e.currentTarget.value)} />`,
    switch: (r) => html`<${Switch} ariaLabel=${tw(r.label)} checked=${!!form[r.id]} onChange=${(e) => pick(r.id, e.currentTarget.checked)} />`,
    "check grid": (r) => html`<${CheckGrid} label=${tw(r.label)} value=${form[r.id] || {}}
      rows=${(r.rows ?? []).map((o) => [o.value, tw(o.label)])} columns=${(r.columns ?? []).map((o) => [o.value, tw(o.label)])}
      onChange=${(v) => pick(r.id, v)} />`,
  };
  // By id, the rows drawn their own way: a host with its test, the provider cards, the key (a
  // secret has no kind control: it is written only on "store key"), a choice named from the list
  // the prompts stage shares, and the page's own rows.
  const controls = {
    comfy_host: () => html`<div class="set-input-end">
        ${text("comfy_host")}
        <${Status} test=${comfy} ok=${comfy.version ? `${comfy.version}${comfy.ms != null ? ` · ${comfy.ms} ms` : ""}` : comfy.ms != null ? `${comfy.ms} ms` : ""}
          testing=${t("asking…")} err=${t("not reachable")} />
      </div>
      <button type="button" class="btn tonal" aria-label=${t("test connection")} title=${t("asks this host for its version")}
        disabled=${comfyTest.status === "testing"} onClick=${runComfyTest}>${comfyTest.status === "testing" ? t("testing…") : t("test")}</button>`,
    llm_provider: () => html`<${OptionCards} label=${t("LLM provider")} columns=${3} className="set-providers" value=${provider}
      options=${providers.map((p) => ({
        id: p.id, title: p.label,
        body: !p.needs_key ? t("no key needed") : settings?.keys_set?.[p.id] ? t("key stored") : t("needs a key"),
      }))} onChange=${pickProvider} />`,
    llm_api_key: () => !needsKey
      ? html`<span class="set-quiet">${t("{provider} needs no key", { provider })}</span>`
      : keyStored && !replacing
      ? html`<span class="set-stored">${t("stored")}</span>
        <span class="grow"></span>
        <button type="button" class="btn small tonal" onClick=${() => setReplacing(true)}>${t("replace…")}</button>
        <button type="button" class="btn small text danger" onClick=${() => setForgetting(true)}>${t("remove…")}</button>`
      : html`<${TextField} bare className="" type="password" label=${t("LLM API key")} value=${key}
          placeholder=${t("paste a {provider} key", { provider })}
          onInput=${(e) => { setKey(e.currentTarget.value); if (marks.llm_api_key) mark(["llm_api_key"], null); }}
          onEnter=${() => key && storeKey()} />
        ${replacing && html`<button type="button" class="btn small text" onClick=${() => { setReplacing(false); setKey(""); }}>${t("cancel")}</button>`}
        <button type="button" class="btn small tonal" disabled=${!key} onClick=${storeKey}>${t("store key")}</button>`,
    target_model: () => html`<${SelectBox} label=${tw(ROW.target_model.label)} value=${form.target_model ?? "qwen"}
      options=${TARGET_MODELS.map(([id, name, what]) => [id, name, tw(what)])}
      onChange=${(e) => { const v = e.currentTarget.value; setForm((f) => ({ ...f, target_model: v })); keep({ target_model: v }); }} />`,
    programs: () => html`<button type="button" class="btn small text" onClick=${() => setTab("programs")}>${t("go to programs →")}</button>`,
    theme: () => html`<div class="set-themes">
        <${OptionCards} label=${t("theme")} columns=${2} value=${look.everyday} onChange=${look.setEveryday}
          options=${THEMES.map(([id, name]) => ({ id, title: tw(name), art: html`<${ThemeArt} look=${id} />` }))} />
        <div class=${"set-dark" + (look.dark ? " on" : "")}>
          <span class="opt-art" aria-hidden="true"><${ThemeArt} look="dark" /></span>
          <${Switch} label=${t("dark mode")} checked=${look.dark} onChange=${look.toggleDark} />
        </div>
      </div>`,
    language: () => html`<${SelectBox} label=${t("language")} value=${language} options=${LANGUAGES.map((l) => [l.id, l.name])}
      onChange=${(e) => setLanguage(e.currentTarget.value)} />`,
    check_now: () => html`<span class="upd-check">
      ${updates.status?.checked_at && html`<span class="set-quiet">${t("last asked at {time}", { time: new Date(updates.status.checked_at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) })}</span>`}
      <button type="button" class="btn small tonal" disabled=${asking}
        onClick=${() => { setAsking(true); updates.check().catch((e) => showBanner.error(e)).finally(() => setAsking(false)); }}>
        ${asking ? t("checking…") : t("check now")}</button>
    </span>`,
  };
  const errorOf = (k) => (k === "comfy_host" && comfyTest.status === "err" ? comfyTest.error : refused(k));
  const row = (k, crumb = null) => html`<${SettingRow} key=${k} label=${tw(ROW[k].label)} hint=${ROW[k].hint && tw(ROW[k].hint)}
    crumb=${crumb} saved=${saved(k)} error=${errorOf(k)} wide=${!!ROW[k].wide}>${(controls[k] ?? (() => byKind[ROW[k].kind](ROW[k])))()}<//>`;

  // ---- keys: every place's actions, each key a button that takes a new one (ui/key_capture.js) ----
  const scopeName = (id) => tw(scopes.find((s) => s.id === id)?.name || id);
  const keyRow = (scope, id, b, crumb = null) => {
    const label = tw(b.label);
    const clash = conflictsOf(scope.id, id);
    const forLabel = t("the key for {what}", { what: label });
    const change = (i, chord) => {
      const next = b.keys.slice();
      if (chord === null) next.splice(i, 1); else next[i] = chord;
      setBinding(scope.id, id, next);
    };
    return html`<${SettingRow} key=${scope.id + "." + id} label=${label} crumb=${crumb}
      hint=${b.when ? tw(b.when) : b.fixed ? t("fixed") : null}
      warn=${clash.length ? clash.map((c) => t("{keys} is also “{what}” ({scope})", { keys: keysText(c.keys), what: tw(c.label), scope: scopeName(c.scope) })).join(" · ") : null}>
      <span class="set-keys">
        ${b.keys.map((chord, i) => html`<${KeyCapture} key=${i} value=${chord} fixed=${!!b.fixed} label=${forLabel} onChange=${(next) => change(i, next)} />`)}
        ${!b.keys.length && html`<${KeyCapture} value=${null} label=${forLabel} onChange=${(next) => setBinding(scope.id, id, next ? [next] : [])} />`}
        ${b.changed && html`<button type="button" class="icon-btn" title=${t("back to {keys}", { keys: keysText(b.defaults) })}
          aria-label=${t("back to {keys}", { keys: keysText(b.defaults) })} onClick=${() => setBinding(scope.id, id, null)}><${IconUndo} size="sm" /></button>`}
      </span>
    <//>`;
  };
  const keyRows = (scope) => Object.entries(scope.actions).map(([id, b]) => keyRow(scope, id, b));
  // Each action is a row the search can find, under "keys › <place>".
  const keySearchRows = scopes.flatMap((s) => Object.entries(s.actions)
    .map(([id, b]) => ({ id: `key:${s.id}.${id}`, section: "keys", label: b.label, hint: s.name, scope: s, action: id, binding: b })));

  // ---- behaviour: each place's knobs, the control its kind implies (behaviour canvas 2026-10-27, B1) ----
  const knobText = (k, value) => (k.kind === "size" ? `${value[0]} × ${value[1]}` : k.kind === "switch" ? (value ? t("on") : t("off"))
    : k.kind === "choice" ? tw((k.options.find(([v]) => v === value) || [])[1] ?? value) : `${value}${k.unit ? " " + k.unit : ""}`);
  const knobRow = (scope, id, k, crumb = null) => {
    const label = tw(k.label);
    const set = (value) => setKnob(scope.id, id, value);
    const number = (name, value, onValue, unit = k.unit) => html`<span class="set-knob">
      <${NumberField} label=${name} value=${value} min=${k.min} max=${k.max} step=${k.step} unit=${unit}
        onInput=${(e) => { const n = Number(e.currentTarget.value); if (Number.isFinite(n) && e.currentTarget.value.trim() !== "") onValue(n); }} /></span>`;
    const control = k.kind === "switch"
      ? html`<${Switch} ariaLabel=${label} checked=${!!k.value} onChange=${(e) => set(e.currentTarget.checked)} />`
      : k.kind === "choice"
      ? (k.options.length <= 4
        ? html`<${Segmented} label=${label} value=${k.value} options=${k.options.map(([v, l]) => [v, tw(l)])} onChange=${set} />`
        : html`<${SelectBox} label=${label} value=${k.value} options=${k.options.map(([v, l]) => [v, tw(l)])} onChange=${(e) => set(e.currentTarget.value)} />`)
      : k.kind === "size"
      ? html`${number(t("{what}: width", { what: label }), k.value[0], (n) => set([n, k.value[1]]), "×")}
        ${number(t("{what}: height", { what: label }), k.value[1], (n) => set([k.value[0], n]))}`
      : number(label, k.value, set);
    return html`<${SettingRow} key=${scope.id + "." + id} label=${label} hint=${k.hint ? tw(k.hint) : null} crumb=${crumb}>
      ${control}
      ${k.changed && html`<button type="button" class="icon-btn" title=${t("back to {value}", { value: knobText(k, k.default) })}
        aria-label=${t("back to {value}", { value: knobText(k, k.default) })} onClick=${() => set(null)}><${IconUndo} size="sm" /></button>`}
    <//>`;
  };
  const knobRows = (scope) => Object.entries(scope.knobs).map(([id, k]) => knobRow(scope, id, k));
  const knobSearchRows = knobScopes.flatMap((s) => Object.entries(s.knobs)
    .map(([id, k]) => ({ id: `knob:${s.id}.${id}`, section: "behaviour", label: k.label, hint: k.hint || s.name, knobScope: s, knob: id, def: k })));

  // ---- features: every place, each with its switch (panels/features_section.tsx) ----
  const featureSearchRows = useFeatureSearchRows();

  // ---- the page on the right ----
  const found = query.trim() ? [...ROWS, ...featureSearchRows, ...keySearchRows, ...knobSearchRows].filter((r) => matches(r, query)) : null;
  const hits = (id) => (found ? found.filter((r) => r.section === id).length : 0);
  const page = PAGES.find((s) => s.id === tab) || PAGES[0];
  const rowsOf = (id) => ROWS.filter((r) => r.section === id && !(id === "llm" && r.id === "llm_provider")
    && !(id === "programs"));

  const head = (s, tools = null) => html`<div class="set-head">
    <span class="set-head-icon" aria-hidden="true"><${s.icon} size="lg" /></span>
    <span class="set-head-words"><h3>${tw(s.name)}</h3><span>${tw(s.about)}</span></span>
    ${tools && html`<span class="set-head-tools">${tools}</span>`}
  </div>`;

  const sectionBody = (id) => {
    if (id === "updates") return html`${head(page)}<${UpdatesSection} />
      <${SettingGroup} label=${tw(page.name)}>${rowsOf(id).map((r) => row(r.id))}<//>`;
    if (id === "programs") return html`${head(page, html`<${DetectAll} />`)}<${ProgramsSection} />`;
    if (id === "gallery") return html`${head(page, html`<button type="button" class="btn small text"
        title=${t("each place's show… choice is forgotten, so it shows what is ticked here")}
        onClick=${() => { resetAllShown(); showBanner.done(t("every place shows these defaults again")); }}>${t("reset every place to these")}</button>`)}
      <${SettingGroup} label=${tw(page.name)}>${rowsOf(id).map((r) => row(r.id))}<//>`;
    if (id === "features") return html`${head(page)}<${FeaturesSection} />`;
    if (id === "keys") return html`${head(page, html`<button type="button" class="btn small text" onClick=${() => setResetting("keys")}>${t("reset all…")}</button>`)}
      <p class="set-quiet">${t("Escape, Enter, the arrows and a held key stay as they are")}</p>
      ${scopes.map((s) => html`<${SettingGroup} key=${s.id} label=${tw(s.name)} title=${tw(s.name)}>${keyRows(s)}<//>`)}`;
    if (id === "behaviour") return html`${head(page, html`<button type="button" class="btn small text" onClick=${() => setResetting("knobs")}>${t("reset all…")}</button>`)}
      ${knobScopes.map((s) => html`<${SettingGroup} key=${s.id} label=${tw(s.name)} title=${tw(s.name)}>${knobRows(s)}<//>`)}`;
    if (id === "llm") return html`${head(page, html`<${Status} pill test=${test}
          ok=${test.ms != null ? t("replied in {ms} ms", { ms: test.ms }) + (test.model ? ` · ${test.model}` : "") : ""}
          testing=${t("testing {model}…", { model: form.llm_model || t("the model") })} err=${t("failed")} />
        <button type="button" class="btn small tonal" aria-label=${t("test connection")} title=${t("sends one tiny completion to this endpoint")}
          disabled=${test.status === "testing"} onClick=${runTest}>${test.status === "testing" ? t("testing…") : t("test")}</button>`)}
      ${test.status === "err" && html`<p class="set-problem" role="alert">${test.error}${test.hint && html`<span>${test.hint}</span>`}</p>`}
      ${controls.llm_provider()}
      <${SettingGroup} label=${tw(page.name)}>${rowsOf("llm").map((r) => row(r.id))}<//>`;
    return html`${head(page)}<${SettingGroup} label=${tw(page.name)}>${rowsOf(id).map((r) => row(r.id))}<//>`;
  };

  const results = () => html`<div class="set-found-head">
      <h3>${found.length ? t("settings matching “{query}”", { query: query.trim() }) : t("nothing matches “{query}”", { query: query.trim() })}</h3>
      ${found.length > 0 && html`<span>${t("Enter goes to the first · Esc clears")}</span>`}
    </div>
    ${found.length > 0 && html`<${SettingGroup} label=${t("search results")}>
      ${found.map((r) => (r.scope ? keyRow(r.scope, r.action, r.binding, `${sectionName("keys")} › ${tw(r.scope.name)}`)
        : r.knobScope ? knobRow(r.knobScope, r.knob, r.def, `${sectionName("behaviour")} › ${tw(r.knobScope.name)}`)
        : r.section === "features" ? html`<${FeatureRow} key=${r.id} feature=${r.feature} crumb=${sectionName("features")} />`
        : row(r.id, sectionName(r.section))))}
    <//>`}`;

  // "/" puts the cursor in the search (the settings scope of the keymap), outside a field.
  const onKey = handle("settings", {
    search: (event) => {
      if (/^(INPUT|TEXTAREA)$/.test(event.target?.tagName) || event.target?.isContentEditable) return false;
      event.preventDefault();
      searchRef.current?.focus();
    },
  });
  const searchKeys = (e) => {
    if (e.key === "Enter" && found?.length) { e.preventDefault(); setTab(found[0].section); }
    else if (e.key === "Escape" && query) { e.preventDefault(); e.stopPropagation(); setQuery(""); }
  };

  const nav = SECTIONS.map((s) => typeof s === "string" ? tw(s) : [s.id, html`<span class=${"set-nav-it" + (found && !hits(s.id) ? " dim" : "")}>
      <${s.icon} size="md" /><span class="set-nav-name">${tw(s.name)}</span>
      ${found ? hits(s.id) > 0 && html`<span class="set-nav-hits">${hits(s.id)}</span>` : navMark(s.id)}
    </span>`]);

  function navMark(id) {
    if (id === "comfyui" && comfy.status !== "idle") return html`<span class=${"set-nav-dot " + comfy.status} title=${comfy.status === "ok" ? t("connected") : comfy.status === "err" ? t("not reachable") : t("asking…")}></span>`;
    if (id === "llm" && test.status !== "idle") return html`<span class=${"set-nav-dot " + test.status}></span>`;
    const out = id === "updates" && offered(updates.status);
    if (out) return html`<span class="set-nav-new" title=${t("{version} is out", { version: out.version })}>${out.version}</span>`;
    return null;
  }

  return html`<${Dialog} size="medium" label=${t("settings")} className="settings" onClose=${close} onKey=${onKey}>
      <${DialogHeader} title=${t("settings")} onClose=${close} />
      <div class="settings-main">
        <nav class=${"settings-nav" + (found ? " searching" : "")} aria-label=${t("settings sections")}>
          <label class="settings-search">
            <${IconSearch} size="sm" />
            <${TextField} bare className="" type="search" label=${t("search settings")} placeholder=${t("search settings")}
              value=${query} inputRef=${searchRef} onInput=${(e) => setQuery(e.currentTarget.value)} onKeyDown=${searchKeys} />
            ${!query && html`<kbd aria-hidden="true">/</kbd>`}
          </label>
          <${Tabs} vertical label=${t("settings sections")} value=${tab} onChange=${setTab} tabs=${nav} />
        </nav>
        <div class="settings-page" role=${found ? "region" : "tabpanel"} aria-label=${found ? t("search results") : tw(page.name)}>
          ${found ? results() : sectionBody(page.id)}
          ${forgetting && html`<${RemoveDialog} what=${t("the stored {provider} key", { provider })} kind=${t("key")}
            stays=${t("It is deleted from the system keyring; to use {provider} again, paste the key in once more.", { provider })}
            onConfirm=${clearKey} onClose=${() => setForgetting(false)} />`}
          ${resetting === "keys" && html`<${ConfirmDialog} title=${t("reset every key?")} body=${t("Every key goes back to its default, in every place.")}
            action=${t("reset every key")} onConfirm=${() => resetAllKeys()} onClose=${() => setResetting(null)} />`}
          ${resetting === "knobs" && html`<${ConfirmDialog} title=${t("reset every knob?")} body=${t("Every size, step and delay goes back to its default, in every place.")}
            action=${t("reset every knob")} onConfirm=${() => resetAllKnobs()} onClose=${() => setResetting(null)} />`}
        </div>
      </div>
      <div class="dialog-footer">
        <span class="grow hint">${t("each change is kept as you make it")}</span>
        <button class="btn text" onClick=${close}>${t("close")}</button>
      </div>
  </${Dialog}>`;
}

// Where a connection stands: a dot and a word, the detail after it in mono. At the end of the
// field it tested (ComfyUI), or as a pill in a section's head (`pill`, the LLM). `test` is
// {status: idle | testing | ok | err}.
function Status({ test, ok, testing, err, pill = false }) {
  if (test.status === "idle") return null;
  const words = test.status === "ok" ? t("connected") : test.status === "testing" ? testing : err;
  return html`<span class=${"conn " + (test.status === "testing" ? "run" : test.status) + (pill ? " pill" : "")} role="status">
    <span class="conn-dot" aria-hidden="true"></span>${words}
    ${test.status === "ok" && ok && html`<span class="conn-meta">${ok}</span>`}
  </span>`;
}

// A folder setting, chosen the way every folder is (FolderField: a path to type, browse… for
// the list under it), kept with "use this folder". `kept` is the value in settings.
function FolderSetting({ name, value, kept, onChange, onKeep }) {
  const folder = useFolder("folder", { value, onChange });
  return html`<${FolderField} folder=${folder} name=${name} className="set-browse" />
    ${value !== kept && html`<div class="set-folder-foot">
      <button type="button" class="btn small text" onClick=${() => onChange(kept)}>${t("cancel")}</button>
      <button type="button" class="btn small filled" disabled=${!value} onClick=${onKeep}>${t("use this folder")}</button>
    </div>`}`;
}

// A theme as a small window in its own colours: title bar, rail, three tiles (one selected),
// and its accent.
function ThemeArt({ look }) {
  return html`<span class=${"theme-art " + look}>
    <span class="ta-bar"></span>
    <span class="ta-main"><span class="ta-rail"></span>
      <span class="ta-tiles"><span></span><span class="on"></span><span></span></span></span>
    <span class="ta-accent"></span>
  </span>`;
}
