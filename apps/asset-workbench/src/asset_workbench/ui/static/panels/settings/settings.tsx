// The settings dialog (TODO canvas 2026-11-15, 2B; the sections' design is the canvas "Settings
// redesign" 2026-10-26: 1B″, 2B, 3B, 4B, 5B). A large `Dialog` over whichever place is shown,
// which stays in view behind the scrim: the settings are the app's, the same for every game, and
// the header says so. A side list of sections, the services the workbench calls (ComfyUI, the
// LLM, web search) over its own (assets, programs, appearance, features, log), with a search
// over them all at its top, and the section beside it in one column at most 760px wide; each
// scrolls on its own. A section is a head saying what it is for, then its settings in rows
// (SettingRow). A search reads every setting's name, hint and section in the page's language and
// gathers the matches from every section, live controls and all.
//
// Every setting is kept the moment it is changed (audit canvas 2026-10-23, 6A; form.ts). The parts:
// sections.ts (the side list and the rows), form.ts, services.ts (ComfyUI, the LLM, web search),
// state.ts (all of it gathered), controls.tsx (one row's control), key_rows.tsx (keys and knobs),
// pages.tsx, service_pages.tsx and connections_page.tsx (a section's page, a search's results).
// Whether it is shown, and its address, are the shell's (app/settings_dialog.ts).

import type { JSX } from "preact";
import { useEffect, useRef } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { Tabs, usePanelId } from "../../ui/tabs.js";
import { TextField } from "../../ui/fields.js";
import { IconSearch } from "../../ui/icons.js";
import { isTyping, useKeys } from "../../lib/keys.js";
import { ConfirmDialog } from "../../shared/confirm.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { defineKeys, handle, resetAllKeys } from "../../lib/keymap.js";
import { resetAllKnobs, setKnob } from "../../lib/knobs.js";
import { resetSound } from "../../lib/sound.js";
import { downWord } from "../../state/comfy.js";
import { offered } from "../../state/updates.js";
import { t, tw, w } from "../../lib/i18n.js";
import { SOUND_KNOBS } from "./sections.js";
import type { SettingsAnswer } from "./sections.js";
import type { SettingsFormState } from "./form.js";
import { useSettingsState } from "./state.js";
import type { SettingsState } from "./state.js";
import { SearchResults, SectionPage } from "./pages.js";

export { PAGES, TABS, sectionName } from "./sections.js";

// The dialog's own key: "/" puts the cursor in the search, as it does in a place's search.
defineKeys("settings", { search: { keys: ["/"], label: w("search the settings") } });

// A section's mark in the side list: where its connection stands, or a newer version.
function NavMark({ state, id }: { state: SettingsState; id: string }): JSX.Element | null {
  const { comfy } = state;
  const { test } = state.llm;
  if (id === "comfyui" && comfy.status !== "idle") {
    return <span class={"set-nav-dot " + comfy.status} title={comfy.status === "ok" ? t("connected") : comfy.status === "err" ? downWord(comfy.code, t("not reachable")) : t("asking…")}></span>;
  }
  if (id === "llm" && test.status !== "idle") return <span class={"set-nav-dot " + test.status}></span>;
  const searchTest = state.search.test;
  if (id === "web_search" && searchTest.status !== "idle") return <span class={"set-nav-dot " + searchTest.status}></span>;
  const out = id === "updates" ? (offered(state.updates.status) as { version: string } | null) : null; // the release on offer
  if (out) return <span class="set-nav-new" title={t("{version} is out", { version: out.version })}>{out.version}</span>;
  return null;
}

// The side list's entries: a heading, or a section with its mark (or, searching, its hits).
function navTabs(state: SettingsState) {
  const { found } = state;
  const hits = (id: string): number => (found ? found.filter((row) => row.section === id).length : 0);
  return state.sections.map((section) => (typeof section === "string" ? tw(section) : [section.id, (
    <span class={"set-nav-it" + (found && !hits(section.id) ? " dim" : "")}>
      <section.icon size="md" /><span class="set-nav-name">{tw(section.name)}</span>
      {found ? hits(section.id) > 0 && <span class="set-nav-hits">{hits(section.id)}</span> : <NavMark state={state} id={section.id} />}
    </span>
  )] as const));
}

// The search at the side list's top: Enter goes to the first hit's section, Esc clears.
function SettingsSearch({ state }: { state: SettingsState }): JSX.Element {
  const { query, setQuery, found, setTab, searchRef } = state;
  const handleKeyDown = (e: KeyboardEvent): void => {
    if (e.key === "Enter" && found?.length) { e.preventDefault(); setTab(found[0].section); }
    else if (e.key === "Escape" && query) { e.preventDefault(); e.stopPropagation(); setQuery(""); }
  };
  return (
    <label class="settings-search">
      <IconSearch size="sm" />
      <TextField bare className="" type="search" label={t("search settings")} placeholder={t("search settings")}
        value={query} inputRef={searchRef} onInput={(e) => setQuery(e.currentTarget.value)} onKeyDown={handleKeyDown} />
      {!query && <kbd aria-hidden="true">/</kbd>}
    </label>
  );
}

// settings › sound's reset all: the volume, mute and switches, and the players' knobs.
function resetAllSound(state: SettingsState): void {
  resetSound();
  const players = state.knobScopes.find((scope) => scope.id === SOUND_KNOBS);
  Object.keys(players?.knobs ?? {}).forEach((id) => setKnob(SOUND_KNOBS, id, null));
}

// What the dialog asks before it acts, over it: removing a stored key, resetting every key, knob
// or sound setting (removing a saved host or connection, or its provider's key, is asked by its list).
function SettingsAsks({ state }: { state: SettingsState }): JSX.Element {
  const { resetting, setResetting } = state;
  return (
    <>
      {state.comfyKey.isForgetting && <RemoveDialog what={t("the stored ComfyUI key")} kind={t("key")}
        stays={t("It is deleted from the system keyring; to render on a hosted ComfyUI again, paste the key in once more.")}
        onConfirm={state.comfyKey.clearKey} onClose={() => state.comfyKey.setForgetting(false)} />}
      {[state.tavilyKey, state.serviceKey].map((keyState) => keyState.isForgetting &&
        <RemoveDialog key={keyState.id} what={t("the stored {provider} key", { provider: state.search.labelOf(keyState.provider) })} kind={t("key")}
          stays={t("It is deleted from the system keyring; to search the web through it again, paste the key in once more.")}
          onConfirm={keyState.clearKey} onClose={() => keyState.setForgetting(false)} />)}
      {resetting === "keys" && <ConfirmDialog title={t("reset every key?")} body={t("Every key goes back to its default, in every place.")}
        action={t("reset every key")} onConfirm={() => resetAllKeys()} onClose={() => setResetting(null)} />}
      {resetting === "knobs" && <ConfirmDialog title={t("reset every knob?")} body={t("Every size, step and delay goes back to its default, in every place.")}
        action={t("reset every knob")} onConfirm={() => resetAllKnobs()} onClose={() => setResetting(null)} />}
      {resetting === "sound" && <ConfirmDialog title={t("reset the sound?")} body={t("The volume, mute, both switches and the seek go back to their defaults.")}
        action={t("reset the sound")} onConfirm={() => resetAllSound(state)} onClose={() => setResetting(null)} />}
    </>
  );
}

// The dialog's keys beyond Escape, which is `Dialog`'s (it closes from a field too). Drawn inside
// the dialog, so its layer sits over the dialog's, and heard while typing: the palette's key
// opens the palette from a field, as it does everywhere; "/" puts the cursor in the search.
function SettingsKeys({ state, onPalette }: { state: SettingsState; onPalette: () => void }): null {
  const own = handle("settings", { search: (event) => { event.preventDefault(); state.searchRef.current?.focus(); } });
  const shell = handle("shell", { palette: (event) => { event.preventDefault(); onPalette(); } });
  useKeys((event, key) => shell(event, key) || (!isTyping(event) && own(event, key)), { typing: true });
  return null;
}

// However the dialog is closed (×, close, Escape, the scrim, the browser's Back, a place opened
// from the palette), what was typed into a field and not yet kept is kept, as leaving the field would.
function useKeepOnLeave(formState: SettingsFormState): void {
  const latest = useRef(formState);
  latest.current = formState;
  useEffect(() => () => {
    const patch = latest.current.unkept();
    if (Object.keys(patch).length) latest.current.keep(patch);
  }, []);
}

// The side list: the search, then the sections under their two heads.
function SettingsSide({ state, panel }: { state: SettingsState; panel: string }): JSX.Element {
  return (
    <nav class={"settings-nav" + (state.found ? " searching" : "")} aria-label={t("settings sections")}>
      <SettingsSearch state={state} />
      <Tabs vertical label={t("settings sections")} value={state.tab} onChange={state.setTab} tabs={navTabs(state)} panel={panel} />
    </nav>
  );
}

// `section` is the one to show (null: the one last shown); `onSection` hears the section shown,
// `onPalette` opens the ctrl+K palette.
type SettingsProps = {
  settings: SettingsAnswer | null;
  section?: string | null;
  onChanged: (saved: SettingsAnswer) => void;
  onSection: (id: string) => void;
  onClose: () => void;
  onPalette: () => void;
};

export function Settings({ settings, section = null, onChanged, onSection, onClose, onPalette }: SettingsProps): JSX.Element {
  const state = useSettingsState({ settings, tab: section, onChanged, onSection });
  const { found } = state;
  const page = state.pages.find((each) => each.id === state.tab) || state.pages[0];
  useKeepOnLeave(state.formState);
  const panel = usePanelId();
  return (
    <>
      <Dialog size="page" label={t("settings")} className="settings" onClose={onClose}>
        <SettingsKeys state={state} onPalette={onPalette} />
        <DialogHeader title={t("settings")} step={t("the same for every game")} onClose={onClose} />
        <div class="settings-main">
          <SettingsSide state={state} panel={panel} />
          <div class="settings-page" id={panel} role={found ? "region" : "tabpanel"} aria-label={found ? t("search results") : tw(page.name)}>
            {found ? <SearchResults state={state} found={found} /> : <SectionPage state={state} section={page} />}
          </div>
        </div>
        <div class="dialog-footer">
          <span class="hint grow">{t("each change is kept as you make it")}</span>
          <button type="button" class="btn text" onClick={onClose}>{t("close")}</button>
        </div>
      </Dialog>
      <SettingsAsks state={state} />
    </>
  );
}
