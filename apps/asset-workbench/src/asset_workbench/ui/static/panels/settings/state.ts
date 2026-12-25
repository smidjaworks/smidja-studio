// Everything the settings dialog (settings.tsx) holds, gathered once and handed to its parts: the
// rows, the form, the services, the look, updates, the keymap and knobs, the tab and the search.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useTheme } from "../../lib/hooks.js";
import { scopesNow, useKeymapVersion } from "../../lib/keymap.js";
import { knobsNow, useKnobsVersion } from "../../lib/knobs.js";
import { offered, UPDATE_SEEN_PREF, useUpdates } from "../../state/updates.js";
import { setPref } from "../../lib/prefs.js";
import { useFeatureSearchRows } from "../features_section.js";
import { useSettingsForm } from "./form.js";
import { shownForProvider, useComfyKey, useComfyTest, useLlm, useSearch, useSearchKey } from "./services.js";
import { useConnectionList, useHostList } from "./saved_lists.js";
import { TABS, keySearchRows, knobSearchRows, matches, rowsFrom, sectionsShown } from "./sections.js";
import type { FoundRow, Section, SettingsAnswer } from "./sections.js";

// The section last looked at, so the page opens where it was left within a session; the first
// time, on what the workbench talks to.
let lastTab = "connections";

// The tab shown and the search typed; choosing a tab clears the search. `wanted` is the section
// the shell asks for (a link, a notice, the address): taken when the page opens and whenever it
// changes while the page is shown. The shell also says back each section `told` to it, a moment
// later: that is no wish, and taken for one it put back a section already left by a quick second
// key, the two then correcting each other without end.
function useTab(wanted: string | null | undefined) {
  const [tab, setTabNow] = useState(() => (wanted && TABS.includes(wanted) ? wanted : lastTab));
  const [query, setQuery] = useState("");
  const setTab = (id: string): void => { lastTab = id; setQuery(""); setTabNow(id); };
  const told = useRef<string | null>(null);
  useEffect(() => {
    if (wanted && wanted !== told.current && TABS.includes(wanted) && wanted !== tab) setTab(wanted);
  }, [wanted]);
  return { tab, setTab, query, setQuery, told };
}

// What *reset all…* puts back to its defaults.
export type Resettable = "keys" | "knobs" | "sound";

// `onSection` hears the section shown, as it opens and each time it changes (the address names it).
type UseSettingsOptions = {
  settings: SettingsAnswer | null;
  tab?: string | null;
  onChanged: (saved: SettingsAnswer) => void;
  onSection?: (id: string) => void;
};

export function useSettingsState({ settings, tab: wanted, onChanged, onSection }: UseSettingsOptions) {
  const look = useTheme();
  const updates = useUpdates();
  const [isAsking, setAsking] = useState(false);
  const rows = rowsFrom(settings?.described);
  const rowById = Object.fromEntries(rows.map((row) => [row.id, row]));
  const formState = useSettingsForm({ settings, rows, onChanged });
  const { comfy, comfyTest, runComfyTest } = useComfyTest(settings);
  const comfyKey = useComfyKey({ settings, formState, onChanged });
  const hosts = useHostList({ settings, onChanged });
  const connections = useConnectionList({ settings, onChanged });
  const llm = useLlm(settings, connections);
  const tavilyKey = useSearchKey({ settings, formState, onChanged }, "search_api_key");
  const serviceKey = useSearchKey({ settings, formState, onChanged }, "search_service_key");
  const search = useSearch({ settings, formState, onChanged });
  const { told, ...tabState } = useTab(wanted);
  // Opening updates is looking at the newer version: the gear's dot goes (app.tsx).
  const onOffer = offered(updates.status)?.version; // the release on offer
  useEffect(() => { if (tabState.tab === "updates" && onOffer) setPref(UPDATE_SEEN_PREF, onOffer, { scope: "global" }); }, [tabState.tab, onOffer]);
  // The keymap and the knobs: redrawn as a key or a knob changes.
  useKeymapVersion();
  useKnobsVersion();
  const scopes = scopesNow();
  const knobScopes = knobsNow();
  // "reset all…" asked, of the section's keys, knobs or sound; or null.
  const [resetting, setResetting] = useState<Resettable | null>(null);
  const featureSearchRows = useFeatureSearchRows();
  const { query } = tabState;
  // What a search reads: every row a section would draw, so of the web search's only the chosen
  // provider's.
  const searched = rows.filter((row) => shownForProvider(row.id, search.provider));
  const found: FoundRow[] | null = query.trim()
    ? [...searched, ...featureSearchRows, ...keySearchRows(scopes), ...knobSearchRows(knobScopes)].filter((row) => matches(row, query))
    : null;
  const searchRef = useRef<HTMLInputElement | null>(null);
  const sections = sectionsShown(rows);
  const pages = sections.filter((section): section is Section => typeof section !== "string");
  // A section asked for that is not in the list now (its feature is off) is the first one.
  const tab = pages.some((section) => section.id === tabState.tab) ? tabState.tab : pages[0].id;
  useEffect(() => { told.current = tab; onSection?.(tab); }, [tab]);
  return {
    settings, rows, rowById, formState, comfy, comfyTest, runComfyTest, comfyKey, hosts, connections, llm, search, tavilyKey, serviceKey, look, updates, isAsking, setAsking,
    ...tabState, tab, scopes, knobScopes, resetting, setResetting, found, searchRef, sections, pages,
  };
}

export type SettingsState = ReturnType<typeof useSettingsState>;
