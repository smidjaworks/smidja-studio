// The settings page (settings canvas 2026-11-14, 1E; the sections' design is the canvas "Settings
// redesign" 2026-10-26: 1B″, 2B, 3B, 4B, 5B). It takes the whole window under the title bar: the
// settings are the app's, the same for every game, so no game's tabs and no rail are beside it.
// A side list of sections, the services the workbench calls (ComfyUI, the LLM, web search) over
// its own (assets, programs, appearance, features, log), with the way back and a search over
// them all at its top, and the section beside it in one column, the two centred in the window.
// A section is a head saying what it is for, then its settings in rows (SettingRow). A search
// reads every setting's name, hint and section in the page's language and gathers the matches
// from every section, live controls and all.
//
// Every setting is kept the moment it is changed (audit canvas 2026-10-23, 6A; form.ts). The parts:
// sections.ts (the side list and the rows), form.ts, services.ts (ComfyUI, the LLM, web search),
// state.ts (all of it gathered), controls.tsx (one row's control), key_rows.tsx (keys and knobs),
// pages.tsx, service_pages.tsx and connections_page.tsx (a section's page, a search's results).
// Whether it is shown, and its address, are the shell's (app/settings_page.ts).

import type { JSX } from "preact";
import { useEffect, useRef } from "../../vendor/hooks.module.js";
import { useFocusInside } from "../../ui/dialog.js";
import { Tabs } from "../../ui/tabs.js";
import { TextField } from "../../ui/fields.js";
import { IconArrowLeft, IconSearch } from "../../ui/icons.js";
import { isTyping, useKeys } from "../../lib/keys.js";
import type { KeyHandler } from "../../lib/keys.js";
import { ConfirmDialog } from "../../shared/confirm.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { defineKeys, handle, resetAllKeys } from "../../lib/keymap.js";
import { resetAllKnobs } from "../../lib/knobs.js";
import { offered } from "../../state/updates.js";
import { t, tw, w } from "../../lib/i18n.js";
import type { SettingsAnswer } from "./sections.js";
import type { SettingsFormState } from "./form.js";
import { useSettingsState } from "./state.js";
import type { SettingsState } from "./state.js";
import { SearchResults, SectionPage } from "./pages.js";

export { PAGES, TABS, sectionName } from "./sections.js";

// The page's own key: "/" puts the cursor in the search, as it does in a place's search.
defineKeys("settings", { search: { keys: ["/"], label: w("search the settings") } });

// A section's mark in the side list: where its connection stands, or a newer version.
function NavMark({ state, id }: { state: SettingsState; id: string }): JSX.Element | null {
  const { comfy } = state;
  const { test } = state.llm;
  if (id === "comfyui" && comfy.status !== "idle") {
    return <span class={"set-nav-dot " + comfy.status} title={comfy.status === "ok" ? t("connected") : comfy.status === "err" ? t("not reachable") : t("asking…")}></span>;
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

// What the page asks before it acts: removing the stored key, resetting every key or knob.
function SettingsAsks({ state }: { state: SettingsState }): JSX.Element {
  const { llm, resetting, setResetting } = state;
  const provider = llm.label;
  return (
    <>
      {llm.isForgetting && <RemoveDialog what={t("the stored {provider} key", { provider })} kind={t("key")}
        stays={t("It is deleted from the system keyring; to use {provider} again, paste the key in once more.", { provider })}
        onConfirm={llm.clearKey} onClose={() => llm.setForgetting(false)} />}
      {[state.tavilyKey, state.serviceKey].map((keyState) => keyState.isForgetting &&
        <RemoveDialog key={keyState.id} what={t("the stored {provider} key", { provider: state.search.labelOf(keyState.provider) })} kind={t("key")}
          stays={t("It is deleted from the system keyring; to search the web through it again, paste the key in once more.")}
          onConfirm={keyState.clearKey} onClose={() => keyState.setForgetting(false)} />)}
      {resetting === "keys" && <ConfirmDialog title={t("reset every key?")} body={t("Every key goes back to its default, in every place.")}
        action={t("reset every key")} onConfirm={() => resetAllKeys()} onClose={() => setResetting(null)} />}
      {resetting === "knobs" && <ConfirmDialog title={t("reset every knob?")} body={t("Every size, step and delay goes back to its default, in every place.")}
        action={t("reset every knob")} onConfirm={() => resetAllKnobs()} onClose={() => setResetting(null)} />}
    </>
  );
}

// The page's keys. It is a modal layer, as a dialog is: nothing of the place under it hears a
// key. Escape goes back (from a field too; what was typed is kept), "/" puts the cursor in the
// search, and the palette's key opens the palette as it does everywhere.
function settingsKeys(state: SettingsState, onClose: () => void, onPalette: () => void): KeyHandler {
  const own = handle("settings", { search: (event) => { event.preventDefault(); state.searchRef.current?.focus(); } });
  const shell = handle("shell", { palette: (event) => { event.preventDefault(); onPalette(); } });
  return (event, key) => {
    if (shell(event, key)) return true;
    if (key === "escape") { onClose(); return true; }
    return !isTyping(event) && own(event, key);
  };
}

// However the page is left (back, the gear, Escape, the browser's Back, a place opened from the
// palette), what was typed into a field and not yet kept is kept, as leaving the field would.
function useKeepOnLeave(formState: SettingsFormState): void {
  const latest = useRef(formState);
  latest.current = formState;
  useEffect(() => () => {
    const patch = latest.current.unkept();
    if (Object.keys(patch).length) latest.current.keep(patch);
  }, []);
}

type SideProps = { state: SettingsState; back: string; onClose: () => void };

// The side list: the way back, what this page is, the search, the sections, and how it saves.
function SettingsSide({ state, back, onClose }: SideProps): JSX.Element {
  return (
    <nav class={"settings-nav" + (state.found ? " searching" : "")} aria-label={t("settings sections")}>
      <button type="button" class="btn small text settings-back" onClick={onClose}><IconArrowLeft size="md" />{back}</button>
      <div class="settings-title"><h2>{t("settings")}</h2><span class="hint">{t("the same for every game")}</span></div>
      <SettingsSearch state={state} />
      <Tabs vertical label={t("settings sections")} value={state.tab} onChange={state.setTab} tabs={navTabs(state)} />
      <p class="set-foot">{t("each change is kept as you make it")}</p>
    </nav>
  );
}

// `section` is the one to show (null: the one last shown), `back` the words of the way back
// ("back to board"); `onSection` hears the section shown, `onPalette` opens the ctrl+K palette.
type SettingsProps = {
  settings: SettingsAnswer | null;
  section?: string | null;
  back: string;
  onChanged: (saved: SettingsAnswer) => void;
  onSection: (id: string) => void;
  onClose: () => void;
  onPalette: () => void;
};

export function Settings({ settings, section = null, back, onChanged, onSection, onClose, onPalette }: SettingsProps): JSX.Element {
  const state = useSettingsState({ settings, tab: section, onChanged, onSection });
  const { found } = state;
  const page = state.pages.find((each) => each.id === state.tab) || state.pages[0];
  useKeepOnLeave(state.formState);
  useKeys(settingsKeys(state, onClose, onPalette), { modal: true, typing: true });
  const boxRef = useFocusInside<HTMLElement>();
  return (
    <section ref={boxRef} tabindex={-1} class="settings-place" aria-label={t("settings")}>
      <div class="settings-main">
        <SettingsSide state={state} back={back} onClose={onClose} />
        <div class="settings-page" role={found ? "region" : "tabpanel"} aria-label={found ? t("search results") : tw(page.name)}>
          {found ? <SearchResults state={state} found={found} /> : <SectionPage state={state} section={page} />}
          <SettingsAsks state={state} />
        </div>
      </div>
    </section>
  );
}
