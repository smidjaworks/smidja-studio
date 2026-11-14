// The settings dialog (canvas "Settings redesign" 2026-10-26: 1B″, 2B, 3B, 4B, 5B). A side list of
// sections, the services the workbench calls (ComfyUI, the LLM) over its own (library, programs,
// appearance, features, log), with a search over them all at its top. A section is a page: a head
// saying what it is for, then its settings in rows (SettingRow). A search reads every setting's
// name, hint and section in the page's language and gathers the matches from every section, live
// controls and all.
//
// Every setting is kept the moment it is changed (audit canvas 2026-10-23, 6A; form.ts). The parts:
// sections.ts (the side list and the rows), form.ts, services.ts (ComfyUI and the LLM), state.ts
// (all of it gathered), controls.tsx (one row's control), key_rows.tsx (keys and knobs), pages.tsx
// (a section's page, a search's results).

import type { JSX } from "preact";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { Tabs } from "../../ui/tabs.js";
import { TextField } from "../../ui/fields.js";
import { IconSearch } from "../../ui/icons.js";
import { ConfirmDialog } from "../../shared/confirm.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { defineKeys, handle, resetAllKeys } from "../../lib/keymap.js";
import { resetAllKnobs } from "../../lib/knobs.js";
import { offered } from "../../state/updates.js";
import { t, tw, w } from "../../lib/i18n.js";
import { PAGES, SECTIONS } from "./sections.js";
import type { SettingsAnswer } from "./sections.js";
import { useSettingsState } from "./state.js";
import type { SettingsState } from "./state.js";
import { SearchResults, SectionPage } from "./pages.js";

export { TABS, sectionName } from "./sections.js";

// The dialog's own key: "/" puts the cursor in the search, as it does in a place's search.
defineKeys("settings", { search: { keys: ["/"], label: w("search the settings") } });

// A section's mark in the side list: where its connection stands, or a newer version.
function NavMark({ state, id }: { state: SettingsState; id: string }): JSX.Element | null {
  const { comfy } = state;
  const { test } = state.llm;
  if (id === "comfyui" && comfy.status !== "idle") {
    return <span class={"set-nav-dot " + comfy.status} title={comfy.status === "ok" ? t("connected") : comfy.status === "err" ? t("not reachable") : t("asking…")}></span>;
  }
  if (id === "llm" && test.status !== "idle") return <span class={"set-nav-dot " + test.status}></span>;
  const out = id === "updates" ? (offered(state.updates.status) as { version: string } | null) : null; // the release on offer
  if (out) return <span class="set-nav-new" title={t("{version} is out", { version: out.version })}>{out.version}</span>;
  return null;
}

// The side list's entries: a heading, or a section with its mark (or, searching, its hits).
function navTabs(state: SettingsState) {
  const { found } = state;
  const hits = (id: string): number => (found ? found.filter((row) => row.section === id).length : 0);
  return SECTIONS.map((section) => (typeof section === "string" ? tw(section) : [section.id, (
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
  const { provider } = llm;
  return (
    <>
      {llm.isForgetting && <RemoveDialog what={t("the stored {provider} key", { provider })} kind={t("key")}
        stays={t("It is deleted from the system keyring; to use {provider} again, paste the key in once more.", { provider })}
        onConfirm={llm.clearKey} onClose={() => llm.setForgetting(false)} />}
      {state.tavilyKey.isForgetting && <RemoveDialog what={t("the stored web search key")} kind={t("key")}
        stays={t("It is deleted from the system keyring; to search the web again, paste the key in once more.")}
        onConfirm={state.tavilyKey.clearKey} onClose={() => state.tavilyKey.setForgetting(false)} />}
      {state.serviceKey.isForgetting && <RemoveDialog what={t("the stored search service key")} kind={t("key")}
        stays={t("It is deleted from the system keyring; to search the web again, paste the key in once more.")}
        onConfirm={state.serviceKey.clearKey} onClose={() => state.serviceKey.setForgetting(false)} />}
      {resetting === "keys" && <ConfirmDialog title={t("reset every key?")} body={t("Every key goes back to its default, in every place.")}
        action={t("reset every key")} onConfirm={() => resetAllKeys()} onClose={() => setResetting(null)} />}
      {resetting === "knobs" && <ConfirmDialog title={t("reset every knob?")} body={t("Every size, step and delay goes back to its default, in every place.")}
        action={t("reset every knob")} onConfirm={() => resetAllKnobs()} onClose={() => setResetting(null)} />}
    </>
  );
}

type SettingsProps = { settings: SettingsAnswer | null; tab?: string | null; onChanged: (saved: SettingsAnswer) => void; onClose: () => void };

export function Settings({ settings, tab, onChanged, onClose }: SettingsProps): JSX.Element {
  const state = useSettingsState({ settings, tab, onChanged });
  const { found, formState } = state;
  const page = PAGES.find((section) => section.id === state.tab) || PAGES[0];
  // Closed straight from a field (Esc, ×): what was typed is kept, as leaving the field would.
  const handleClose = (): void => {
    const patch = formState.unkept();
    if (Object.keys(patch).length) formState.keep(patch);
    onClose();
  };
  // "/" puts the cursor in the search (the settings scope of the keymap), outside a field.
  const handleKey = handle("settings", {
    search: (event) => {
      const target = event.target as HTMLElement | null; // a key comes from an element
      if (/^(INPUT|TEXTAREA)$/.test(target?.tagName ?? "") || target?.isContentEditable) return false;
      event.preventDefault();
      state.searchRef.current?.focus();
    },
  });
  return (
    <Dialog size="medium" label={t("settings")} className="settings" onClose={handleClose} onKey={handleKey}>
      <DialogHeader title={t("settings")} onClose={handleClose} />
      <div class="settings-main">
        <nav class={"settings-nav" + (found ? " searching" : "")} aria-label={t("settings sections")}>
          <SettingsSearch state={state} />
          <Tabs vertical label={t("settings sections")} value={state.tab} onChange={state.setTab} tabs={navTabs(state)} />
        </nav>
        <div class="settings-page" role={found ? "region" : "tabpanel"} aria-label={found ? t("search results") : tw(page.name)}>
          {found ? <SearchResults state={state} found={found} /> : <SectionPage state={state} section={page} />}
          <SettingsAsks state={state} />
        </div>
      </div>
      <div class="dialog-footer">
        <span class="grow hint">{t("each change is kept as you make it")}</span>
        <button class="btn text" onClick={handleClose}>{t("close")}</button>
      </div>
    </Dialog>
  );
}
