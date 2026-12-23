// One setting's row and its control (settings.tsx): a section draws them in order, a search the
// ones it found. By kind, for a setting the registry describes: a text field kept when left, a
// folder kept with "use this folder" (as every folder field: FolderField), a choice or a switch
// kept when made. By id, the rows drawn their own way: the saved host in use, a key (a secret
// has no kind control: it is written only on "store key"), a choice named from the list the
// prompts stage shares, and the page's own rows. A row of an experimental feature (the server
// marks it: Comfy Cloud's API key, web search's) carries the experimental badge after its name.

import { joined, timeText } from "../../lib/format.js";
import type { JSX } from "preact";
import { useEffect, useRef } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { Segmented, Switch, checkedOf } from "../../ui/toggles.js";
import { HelpTip } from "../../ui/help_tip.js";
import { setSelectionTiles, useSelectionTiles } from "../../lib/selection_tiles.js";
import { setGameWindowChoice, useGameWindowChoice } from "../../lib/game_window.js";
import { SelectBox } from "../../ui/select.js";
import { ChipGroup } from "../../ui/chip.js";
import { TextField } from "../../ui/fields.js";
import { targetOptions, useForges } from "../../lib/target_models.js";
import { OptionCards } from "../../ui/options.js";
import { SettingRow } from "../../ui/setting_row.js";
import { ExperimentalMark } from "../../ui/experimental_mark.js";
import { CheckGrid } from "../../ui/check_grid.js";
import { THEMES } from "../../lib/hooks.js";
import type { Everyday } from "../../lib/hooks.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import { language, LANGUAGES, t, tw } from "../../lib/i18n.js";
import type { Language } from "../../lib/i18n.js";
import { setLanguage } from "../../lib/language.js";
import { downWord } from "../../state/comfy.js";
import { BackdropPicker } from "../../shared/backdrop_field.js";
import { ForgesControl } from "./forges.js";
import { SOUND_ROWS, SoundControl } from "./sound_rows.js";
import { TAVILY, searchKeyHeld } from "./services.js";
import type { ComfyKeyState, SearchKeyState, SearchState, Test } from "./services.js";
import type { SettingRowDef } from "./sections.js";
import type { SettingsState } from "./state.js";

type StatusProps = { test: Test; ok: string; testing: string; err: string; pill?: boolean; idle?: string; answered?: string };

// Where a connection stands: a dot and a word, the detail after it in mono. At the end of the
// field it tested (ComfyUI), or as a pill in a section's head (`pill`: the LLM, web search).
// Nothing while nothing is known, unless `idle` says what to call that (a row of connections).
// `answered` says an answer in other words than "connected" (a check's "answered 2 min ago").
export function Status({ test, ok, testing, err, pill = false, idle = "", answered }: StatusProps): JSX.Element | null {
  if (test.status === "idle" && !idle) return null;
  if (test.status === "idle") return <span class="conn" role="status"><span class="conn-dot" aria-hidden="true"></span>{idle}</span>;
  const words = test.status === "ok" ? answered ?? t("connected") : test.status === "testing" ? testing : err;
  return (
    <span class={"conn " + (test.status === "testing" ? "run" : test.status) + (pill ? " pill" : "")} role="status">
      <span class="conn-dot" aria-hidden="true"></span>{words}
      {test.status === "ok" && ok && <span class="conn-meta">{ok}</span>}
    </span>
  );
}

type FolderSettingProps = { name: string; value: string; kept: string; onChange: (value: string) => void; onKeep: () => void };

// A folder setting, chosen the way every folder is (FolderField: a path to type, choose… for
// the system's window), kept with "use this folder". `kept` is the value in settings.
function FolderSetting({ name, value, kept, onChange, onKeep }: FolderSettingProps): JSX.Element {
  const folder = useFolder("folder", { value, onChange });
  return (
    <>
      <FolderField folder={folder} name={name} />
      {value !== kept && <div class="set-folder-foot">
        <button type="button" class="btn small text" onClick={() => onChange(kept)}>{t("cancel")}</button>
        <button type="button" class="btn small filled" disabled={!value} onClick={onKeep}>{t("use this folder")}</button>
      </div>}
    </>
  );
}

// A theme as a small window in its own colours: title bar, rail, three tiles (one selected),
// and its accent.
function ThemeArt({ look }: { look: string }): JSX.Element {
  return (
    <span class="theme-art" data-theme={look}>
      <span class="ta-bar"></span>
      <span class="ta-main"><span class="ta-rail"></span>
        <span class="ta-tiles"><span></span><span class="on"></span><span></span></span></span>
      <span class="ta-accent"></span>
    </span>
  );
}

type ControlProps = { state: SettingsState; row: SettingRowDef };

const valueOf = (state: SettingsState, id: string): unknown => state.formState.form[id];
const textValue = (state: SettingsState, id: string): string => String(valueOf(state, id) ?? "");

// A text field, kept when left or on Enter.
function TextSetting({ state, row }: ControlProps): JSX.Element {
  const { setField, keepField } = state.formState;
  return <TextField bare className="" type="text" label={tw(row.label)}
    value={textValue(state, row.id)} onInput={(e) => setField(row.id, e.currentTarget.value)}
    onBlur={() => keepField(row.id)} onEnter={() => keepField(row.id)} />;
}

// Chips of which any number are on, kept as each is switched; the last one on stays on, unless
// the row lets every one be off (`none_ok`).
function ChipsSetting({ state, row }: ControlProps): JSX.Element {
  const on = (valueOf(state, row.id) as string[] | undefined) ?? []; // a chips row holds its options' values
  const isLastHeld = !row.none_ok && on.length === 1;
  const options = (row.options ?? []).map((option) => ({
    value: option.value, label: tw(option.label),
    title: isLastHeld && on[0] === option.value ? t("at least one stays on") : undefined,
  }));
  return <ChipGroup className="set-chips" label={tw(row.label)} value={on} options={options}
    onChange={(next: string[]) => { if (next.length || row.none_ok) state.formState.pick(row.id, next); }} />;
}

// How long a colour being dragged in the picker stands still before it is kept.
const COLOUR_KEPT_MS = 400;

// The background colour renders ask for: a name is kept at once, a colour of one's own once it
// stops moving (or the page is left).
function BackdropSetting({ state, row }: ControlProps): JSX.Element {
  const { setField, pick } = state.formState;
  const waiting = useRef<{ timer: ReturnType<typeof setTimeout>; keep: () => void } | null>(null);
  const settle = (): void => { const now = waiting.current; waiting.current = null; if (now) { clearTimeout(now.timer); now.keep(); } };
  useEffect(() => settle, []);
  const change = (value: string): void => {
    if (waiting.current) clearTimeout(waiting.current.timer);
    waiting.current = null;
    if (!value.startsWith("#")) { pick(row.id, value); return; }
    setField(row.id, value);
    waiting.current = { timer: setTimeout(settle, COLOUR_KEPT_MS), keep: () => pick(row.id, value) };
  };
  return <BackdropPicker label={tw(row.label)} value={textValue(state, row.id)} onChange={change} none={t("none")} />;
}

// The control a described row's kind implies.
function KindControl({ state, row }: ControlProps): JSX.Element | null {
  const { setField, keepField, pick } = state.formState;
  const named = (list: Schema<"Named">[] | undefined): [string, string][] => (list ?? []).map((each) => [each.value, tw(each.label)]);
  if (row.kind === "text") return <TextSetting state={state} row={row} />;
  if (row.kind === "folder") {
    return <FolderSetting name={tw(row.label)} value={textValue(state, row.id)}
      kept={String((state.settings as Record<string, unknown> | null)?.[row.id] ?? "")} // read by the row's key
      onChange={(value) => setField(row.id, value)} onKeep={() => keepField(row.id)} />;
  }
  if (row.kind === "choice") {
    return <SelectBox label={tw(row.label)} value={(valueOf(state, row.id) as string | undefined) ?? row.options?.[0]?.value}
      options={(row.options ?? []).map((option) => [option.value, tw(option.label)])} onChange={(e) => pick(row.id, e.currentTarget.value)} />;
  }
  if (row.kind === "backdrop") return <BackdropSetting state={state} row={row} />;
  if (row.kind === "chips") return <ChipsSetting state={state} row={row} />;
  if (row.kind === "switch") return <Switch ariaLabel={tw(row.label)} checked={!!valueOf(state, row.id)} onChange={(e) => pick(row.id, checkedOf(e))} />; // a switch is a check box
  if (row.kind === "check grid") {
    return <CheckGrid label={tw(row.label)} value={(valueOf(state, row.id) as Schema<"ShowGrid"> | undefined) || {}} // a check grid row holds a grid
      rows={named(row.rows)} columns={named(row.columns)} onChange={(value) => pick(row.id, value)} />;
  }
  return null;
}

// ComfyUI's host in use, where a search finds it: the saved hosts to choose from, with where
// the one in use stands (settings › ComfyUI lists them, host_list.tsx).
function HostPicker({ state, row }: ControlProps): JSX.Element {
  const { comfy, hosts } = state;
  return (
    <div class="set-input-end">
      <SelectBox label={tw(row.label)} value={hosts.inUse} options={hosts.hosts.map((host) => [host.id, host.name])}
        onChange={(e) => hosts.use(e.currentTarget.value)} />
      <Status test={comfy} ok={comfy.version ?? ""} testing={t("asking…")} err={downWord(comfy.code, t("not reachable"))} />
    </div>
  );
}

type StoredKeyProps = { keyState: Pick<SearchKeyState, "setReplacing" | "setForgetting">; isInDialog?: boolean };

// A key kept in the keyring: "stored", and replace or remove it, at the row's end (in a dialog's
// row, right after the word).
export function StoredKey({ keyState, isInDialog = false }: StoredKeyProps): JSX.Element {
  return (
    <>
      <span class="set-stored">{t("stored")}</span>
      {!isInDialog && <span class="grow"></span>}
      <button type="button" class="btn small tonal" onClick={() => keyState.setReplacing(true)}>{t("replace…")}</button>
      <button type="button" class="btn small text danger" onClick={() => keyState.setForgetting(true)}>{t("remove…")}</button>
    </>
  );
}

type KeyFieldProps = { state: SettingsState; keyState: SearchKeyState | ComfyKeyState; id: string; label: string; placeholder: string };

// A key to paste, kept on "store key" (or Enter); replacing one, cancel too.
function KeyField({ state, keyState, id, label, placeholder }: KeyFieldProps): JSX.Element {
  const { mark, marks } = state.formState;
  const { key } = keyState;
  return (
    <>
      <TextField bare className="" type="password" label={label} value={key} placeholder={placeholder}
        onInput={(e) => { keyState.setKey(e.currentTarget.value); if (marks[id]) mark([id], null); }}
        onEnter={() => key && keyState.storeKey()} />
      {keyState.isReplacing && <button type="button" class="btn small text" onClick={() => { keyState.setReplacing(false); keyState.setKey(""); }}>{t("cancel")}</button>}
      <button type="button" class="btn small tonal" disabled={!key} onClick={keyState.storeKey}>{t("store key")}</button>
    </>
  );
}

// The key a hosted ComfyUI asks for: stored, or a field and "store key".
function ComfyKey({ state, row }: ControlProps): JSX.Element {
  const { comfyKey } = state;
  if (comfyKey.hasStoredKey && !comfyKey.isReplacing) return <StoredKey keyState={comfyKey} />;
  return <KeyField state={state} keyState={comfyKey} id={comfyKey.id} label={tw(row.label)} placeholder={t("paste a Comfy Cloud key")} />;
}

// What a web search provider's card says: what it is, where the query goes, its key (said only
// when one is stored or needed), and what its last test showed.
function searchCardBody(state: SettingsState, provider: Schema<"SearchProvider">): string {
  const what = provider.sends_queries_away
    ? [t("a hosted search"), t("what is searched for is sent to {provider}", { provider: provider.label })]
    : [t("your own search service"), t("the query stays with it")];
  const key = searchKeyHeld(state.settings, provider.id) ? t("key stored") : provider.needs_key ? t("needs a key") : "";
  const test = state.search.testOf(provider.id);
  const tested = test?.status === "ok" ? t("works") : test?.status === "err" ? t("test failed") : "";
  return joined(...what, key, tested);
}

// The web search's providers as cards; the chosen one's rows follow under its name
// (service_pages.tsx draws only those).
function SearchProviderCards({ state }: { state: SettingsState }): JSX.Element {
  const { search } = state;
  return <OptionCards label={t("web search provider")} columns={2} value={search.provider}
    options={search.providers.map((provider) => ({ id: provider.id, title: provider.label, body: searchCardBody(state, provider) }))}
    onChange={search.pickProvider} />;
}

// A web search key: stored, or a field and "store key". The row and the field name the provider.
function SearchKey({ state, row, keyState }: ControlProps & { keyState: SearchKeyState }): JSX.Element {
  if (keyState.hasStoredKey && !keyState.isReplacing) return <StoredKey keyState={keyState} />;
  return <KeyField state={state} keyState={keyState} id={keyState.id} label={tw(row.label)}
    placeholder={t("paste a {provider} key", { provider: state.search.labelOf(keyState.provider) })} />;
}

// The row a web search provider's failed test is said under: its address, or its key.
const carriesTest = (search: SearchState): string => (search.provider === TAVILY ? "search_api_key" : "search_address");

// Why the web search test failed, under the row that carries it; and a provider that answers but
// reads no page, said as a warning.
function searchError(state: SettingsState, id: string): string | null {
  const { test } = state.search;
  return id === carriesTest(state.search) && test.status === "err" ? test.error ?? null : null;
}

function searchWarn(state: SettingsState, id: string): string | null {
  const { provider, test } = state.search;
  return id === "search_address" && provider !== TAVILY && test.status === "ok" && !test.reads
    ? t("the chat can search, but not read a page: start the service with its crawler") : null;
}

function ThemeChoice({ state }: { state: SettingsState }): JSX.Element {
  const { look } = state;
  return (
    <div class="set-themes">
      <OptionCards label={t("theme")} columns={2} value={look.everyday} onChange={(id) => look.setEveryday(id as Everyday)} // the options are THEMES
        options={THEMES.map(([id, name]) => ({ id, title: tw(name), art: <ThemeArt look={id} /> }))} />
      <div class={"set-dark" + (look.dark ? " on" : "")}>
        <span class="opt-art" aria-hidden="true"><ThemeArt look="dark" /></span>
        <Switch label={t("dark mode")} checked={look.dark} onChange={look.toggleDark} />
      </div>
    </div>
  );
}

// What edit's selection rule tiles show (lib/selection_tiles.ts): kept on the click, in the page's
// own prefs, as the theme is.
function SelectionTilesChoice(): JSX.Element {
  const shows = useSelectionTiles();
  return <Segmented label={t("selection tiles show")} value={shows} onChange={setSelectionTiles}
    options={[["frame", t("your frame")], ["rule", t("the rule")]]} />;
}

// Where another game opens (lib/game_window.ts): what *remember my choice* keeps, and asking again.
function GameWindowChoice(): JSX.Element {
  const choice = useGameWindowChoice();
  return <Segmented label={t("another game opens")} value={choice} onChange={setGameWindowChoice}
    options={[["ask", t("ask")], ["here", t("this window")], ["new", t("new window")]]} />;
}

// A row's "?" (ui/help_tip.tsx) where its hint needs the guide's words; each names its section as a
// literal, as every "?" does.
function RowHelp({ id, label }: { id: string; label: string }): JSX.Element | null {
  if (id === "selection_tiles") return <HelpTip title={label} guide={{ page: "app-shell", anchor: "selection-tiles" }} />;
  if (id === "clip_opens_muted") return <HelpTip title={label} guide={{ page: "app-shell", anchor: "a-clip-opens-muted" }} />;
  if (id === "hover_sound") return <HelpTip title={label} guide={{ page: "app-shell", anchor: "hover-previews-play-sound" }} />;
  return null;
}

// "check now": when the feed was last asked, and asking it again.
function CheckNow({ state }: { state: SettingsState }): JSX.Element {
  const showBanner = useBanner();
  const { updates, isAsking, setAsking } = state;
  const checkedAt = updates.status?.checked_at;
  return (
    <span class="upd-check">
      {checkedAt && <span class="set-quiet">{t("last asked at {time}", { time: timeText(checkedAt * 1000) })}</span>}
      <button type="button" class="btn small tonal" disabled={isAsking}
        onClick={() => { setAsking(true); updates.check().catch((e) => showBanner.error(e)).finally(() => setAsking(false)); }}>
        {isAsking ? t("checking…") : t("check now")}</button>
    </span>
  );
}

// The forge prompts are written for by default: the server's list, imported ones too.
function TargetModel({ state, row }: ControlProps): JSX.Element {
  const forges = useForges();
  return <SelectBox label={tw(row.label)} value={(valueOf(state, "target_model") as string | undefined) ?? "qwen"}
    options={targetOptions(forges)} onChange={(e) => state.formState.pick("target_model", e.currentTarget.value)} />;
}

// The rows drawn their own way, by id.
function OwnControl({ state, row }: ControlProps): JSX.Element | null {
  switch (row.id) {
    case "comfy_host": return <HostPicker state={state} row={row} />;
    case "comfy_api_key": return <ComfyKey state={state} row={row} />;
    case "search_provider": return <SearchProviderCards state={state} />;
    case "search_api_key": return <SearchKey state={state} row={row} keyState={state.tavilyKey} />;
    case "search_service_key": return <SearchKey state={state} row={row} keyState={state.serviceKey} />;
    case "target_model": return <TargetModel state={state} row={row} />;
    case "forges": return <ForgesControl />;
    case "programs": return <button type="button" class="btn small text" onClick={() => state.setTab("programs")}>{t("go to programs →")}</button>;
    case "theme": return <ThemeChoice state={state} />;
    case "language":
      return <SelectBox label={t("language")} value={language} options={LANGUAGES.map((each) => [each.id, each.name])}
        onChange={(e) => setLanguage(e.currentTarget.value as Language)} />; // the options are the languages
    case "check_now": return <CheckNow state={state} />;
    case "selection_tiles": return <SelectionTilesChoice />;
    case "open_game_in": return <GameWindowChoice />;
    default:
      if (SOUND_ROWS.includes(row.id)) return <SoundControl id={row.id} />;
      return <KindControl state={state} row={row} />;
  }
}

type SettingLineProps = { state: SettingsState; id: string; crumb?: string | null };

// One setting's row: its words, its mark (saved, or why not) and its control.
export function SettingLine({ state, id, crumb = null }: SettingLineProps): JSX.Element {
  const row = state.rowById[id];
  const { isSaved, refused } = state.formState;
  const error = searchError(state, id) ?? refused(id);
  return (
    <SettingRow label={<>{tw(row.label)}<ExperimentalMark item={row} /><RowHelp id={id} label={tw(row.label)} /></>} hint={row.hint && tw(row.hint)} warn={searchWarn(state, id)}
      crumb={crumb} saved={isSaved(id)} error={error} wide={!!row.wide}><OwnControl state={state} row={row} /></SettingRow>
  );
}
