// One setting's row and its control (settings.tsx): a section draws them in order, a search the
// ones it found. By kind, for a setting the registry describes: a text field kept when left, a
// folder kept with "use this folder" (as every folder field: FolderField), a choice or a switch
// kept when made. By id, the rows drawn their own way: a host with its test, the key (a secret
// has no kind control: it is written only on "store key"), a choice named from the list the
// prompts stage shares, and the page's own rows.

import type { JSX } from "preact";
import { useBanner } from "../../ui/banner.js";
import { Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { TARGET_MODELS } from "../../lib/target_models.js";
import { OptionCards } from "../../ui/options.js";
import { SettingRow } from "../../ui/setting_row.js";
import { CheckGrid } from "../../ui/check_grid.js";
import { THEMES } from "../../lib/hooks.js";
import type { Everyday } from "../../lib/hooks.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import { language, LANGUAGES, t, tw } from "../../lib/i18n.js";
import type { Language } from "../../lib/i18n.js";
import { setLanguage } from "../../lib/language.js";
import { searchKeyHeld } from "./services.js";
import type { LlmState, SearchKeyState, Test } from "./services.js";
import type { SettingRowDef } from "./sections.js";
import type { SettingsState } from "./state.js";

type StatusProps = { test: Test; ok: string; testing: string; err: string; pill?: boolean };

// Where a connection stands: a dot and a word, the detail after it in mono. At the end of the
// field it tested (ComfyUI), or as a pill in a section's head (`pill`, the LLM).
export function Status({ test, ok, testing, err, pill = false }: StatusProps): JSX.Element | null {
  if (test.status === "idle") return null;
  const words = test.status === "ok" ? t("connected") : test.status === "testing" ? testing : err;
  return (
    <span class={"conn " + (test.status === "testing" ? "run" : test.status) + (pill ? " pill" : "")} role="status">
      <span class="conn-dot" aria-hidden="true"></span>{words}
      {test.status === "ok" && ok && <span class="conn-meta">{ok}</span>}
    </span>
  );
}

type FolderSettingProps = { name: string; value: string; kept: string; onChange: (value: string) => void; onKeep: () => void };

// A folder setting, chosen the way every folder is (FolderField: a path to type, browse… for
// the list under it), kept with "use this folder". `kept` is the value in settings.
function FolderSetting({ name, value, kept, onChange, onKeep }: FolderSettingProps): JSX.Element {
  const folder = useFolder("folder", { value, onChange });
  return (
    <>
      <FolderField folder={folder} name={name} className="set-browse" />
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
    <span class={"theme-art " + look}>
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
export function TextSetting({ state, row }: ControlProps): JSX.Element {
  const { setField, keepField } = state.formState;
  return <TextField bare className="" type="text" label={tw(row.label)}
    value={textValue(state, row.id)} onInput={(e) => setField(row.id, e.currentTarget.value)}
    onBlur={() => keepField(row.id)} onEnter={() => keepField(row.id)} />;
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
  if (row.kind === "switch") return <Switch ariaLabel={tw(row.label)} checked={!!valueOf(state, row.id)} onChange={(e) => pick(row.id, (e.currentTarget as HTMLInputElement).checked)} />; // a switch is a check box
  if (row.kind === "check grid") {
    return <CheckGrid label={tw(row.label)} value={(valueOf(state, row.id) as Schema<"ShowGrid"> | undefined) || {}} // a check grid row holds a grid
      rows={named(row.rows)} columns={named(row.columns)} onChange={(value) => pick(row.id, value)} />;
  }
  return null;
}

// ComfyUI's host, with where it stands and its test.
function ComfyHost({ state }: { state: SettingsState }): JSX.Element {
  const { comfy, comfyTest, runComfyTest } = state;
  const okWords = comfy.version ? `${comfy.version}${comfy.ms != null ? ` · ${comfy.ms} ms` : ""}` : comfy.ms != null ? `${comfy.ms} ms` : "";
  return (
    <>
      <div class="set-input-end">
        <TextSetting state={state} row={state.rowById.comfy_host} />
        <Status test={comfy} ok={okWords} testing={t("asking…")} err={t("not reachable")} />
      </div>
      <button type="button" class="btn tonal" aria-label={t("test connection")} title={t("asks this host for its version")}
        disabled={comfyTest.status === "testing"} onClick={runComfyTest}>{comfyTest.status === "testing" ? t("testing…") : t("test")}</button>
    </>
  );
}

// What a provider's last connection test says on its card (settings.llm_tested).
const testWord = (record: Schema<"ProviderTest"> | undefined): string =>
  !record ? t("not tested") : record.ok ? t("works") : t("test failed");

// The provider cards, each saying whether it needs a key and whether one is stored, and whether
// its last test passed (the board chat offers only a provider that works).
export function ProviderCards({ state }: { state: SettingsState }): JSX.Element {
  const { llm, settings } = state;
  const keyWord = (provider: { id: string; needs_key: boolean }): string =>
    !provider.needs_key ? t("no key needed") : settings?.keys_set?.[provider.id] ? t("key stored") : t("needs a key");
  return <OptionCards label={t("LLM provider")} columns={3} className="set-providers" value={llm.provider}
    options={llm.providers.map((provider) => ({
      id: provider.id, title: provider.label,
      body: `${keyWord(provider)} · ${testWord(settings?.llm_tested?.[provider.id])}`,
    }))} onChange={llm.pickProvider} />;
}

// A key kept in the keyring: "stored", and replace or remove it.
function StoredKey({ keyState }: { keyState: SearchKeyState | LlmState }): JSX.Element {
  return (
    <>
      <span class="set-stored">{t("stored")}</span>
      <span class="grow"></span>
      <button type="button" class="btn small tonal" onClick={() => keyState.setReplacing(true)}>{t("replace…")}</button>
      <button type="button" class="btn small text danger" onClick={() => keyState.setForgetting(true)}>{t("remove…")}</button>
    </>
  );
}

type KeyFieldProps = { state: SettingsState; keyState: SearchKeyState | LlmState; id: string; label: string; placeholder: string };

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

// The LLM key: none needed, stored (replace or remove), or a field and "store key".
function ApiKey({ state }: { state: SettingsState }): JSX.Element {
  const { llm } = state;
  const { provider } = llm;
  if (!llm.needsKey) return <span class="set-quiet">{t("{provider} needs no key", { provider })}</span>;
  if (llm.hasStoredKey && !llm.isReplacing) return <StoredKey keyState={llm} />;
  return <KeyField state={state} keyState={llm} id="llm_api_key" label={t("LLM API key")} placeholder={t("paste a {provider} key", { provider })} />;
}

// What a web search provider's card says: where the query goes, its key, and a test run here.
function searchCardBody(state: SettingsState, provider: Schema<"SearchProvider">): string {
  const where = provider.sends_queries_away ? t("what is searched for is sent to {provider}", { provider: provider.label })
    : t("your own search service; the query stays with it");
  const key = searchKeyHeld(state.settings, provider.id) ? t("key stored") : t("needs a key");
  const test = state.search.testOf(provider.id);
  const tested = test?.status === "ok" ? t("works") : test?.status === "err" ? t("test failed") : "";
  return [where, key, tested].filter(Boolean).join(" · ");
}

// The web search's providers as cards (provider settings canvas, A); the chosen one's rows
// follow (pages.tsx draws only those).
function SearchProviderCards({ state }: { state: SettingsState }): JSX.Element {
  const { search } = state;
  return <OptionCards label={t("web search by")} columns={2} value={search.provider}
    options={search.providers.map((provider) => ({ id: provider.id, title: provider.label, body: searchCardBody(state, provider) }))}
    onChange={search.pickProvider} />;
}

// The web search's test: where it stands, and the button (it searches nothing).
function SearchTest({ state }: { state: SettingsState }): JSX.Element {
  const { provider, test, runTest } = state.search;
  const okWords = provider === "tavily" ? t("key works") : test.reads ? t("reads pages") : t("reads no pages");
  return (
    <>
      <Status test={test} ok={okWords} testing={t("asking…")} err={t("failed")} />
      <button type="button" class="btn tonal" aria-label={t("test connection")}
        title={provider === "tavily" ? t("asks Tavily for the key's usage; spends no search") : t("asks the service for its health; searches nothing")}
        disabled={test.status === "testing"} onClick={runTest}>{test.status === "testing" ? t("testing…") : t("test")}</button>
    </>
  );
}

// A web search key: stored, or a field and "store key"; Tavily's carries the test, having no
// address to carry it.
function SearchKey({ state, keyState }: { state: SettingsState; keyState: SearchKeyState }): JSX.Element {
  const tavily = keyState.id === "search_api_key";
  const label = tavily ? t("web search key (Tavily)") : t("service key");
  const placeholder = tavily ? t("paste a Tavily key") : t("paste the service's key");
  return (
    <>
      {keyState.hasStoredKey && !keyState.isReplacing ? <StoredKey keyState={keyState} />
        : <KeyField state={state} keyState={keyState} id={keyState.id} label={label} placeholder={placeholder} />}
      {tavily && <SearchTest state={state} />}
    </>
  );
}

// The search service's address, with where it stands and its test, as ComfyUI's host has them.
function ServiceAddress({ state }: { state: SettingsState }): JSX.Element {
  return (
    <div class="set-input-end">
      <TextSetting state={state} row={state.rowById.search_address} />
      <SearchTest state={state} />
    </div>
  );
}

// Why the web search test failed, under the row that carries it; and a service that answers but
// reads no page, said as a warning.
function searchError(state: SettingsState, id: string): string | null {
  const { provider, test } = state.search;
  const carries = provider === "tavily" ? "search_api_key" : "search_address";
  return id === carries && test.status === "err" ? test.error ?? null : null;
}

function searchWarn(state: SettingsState, id: string): string | null {
  const { provider, test } = state.search;
  return id === "search_address" && provider !== "tavily" && test.status === "ok" && !test.reads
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

// "check now": when the feed was last asked, and asking it again.
function CheckNow({ state }: { state: SettingsState }): JSX.Element {
  const showBanner = useBanner();
  const { updates, isAsking, setAsking } = state;
  const checkedAt = updates.status?.checked_at;
  return (
    <span class="upd-check">
      {checkedAt && <span class="set-quiet">{t("last asked at {time}", { time: new Date(checkedAt * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) })}</span>}
      <button type="button" class="btn small tonal" disabled={isAsking}
        onClick={() => { setAsking(true); updates.check().catch((e) => showBanner.error(e)).finally(() => setAsking(false)); }}>
        {isAsking ? t("checking…") : t("check now")}</button>
    </span>
  );
}

// The rows drawn their own way, by id.
function OwnControl({ state, row }: ControlProps): JSX.Element | null {
  const { pick } = state.formState;
  switch (row.id) {
    case "comfy_host": return <ComfyHost state={state} />;
    case "llm_provider": return <ProviderCards state={state} />;
    case "llm_api_key": return <ApiKey state={state} />;
    case "search_provider": return <SearchProviderCards state={state} />;
    case "search_api_key": return <SearchKey state={state} keyState={state.tavilyKey} />;
    case "search_address": return <ServiceAddress state={state} />;
    case "search_service_key": return <SearchKey state={state} keyState={state.serviceKey} />;
    case "target_model":
      return <SelectBox label={tw(row.label)} value={(valueOf(state, "target_model") as string | undefined) ?? "qwen"}
        options={TARGET_MODELS.map(([id, name, what]) => [id, name, tw(what)])} onChange={(e) => pick("target_model", e.currentTarget.value)} />;
    case "programs": return <button type="button" class="btn small text" onClick={() => state.setTab("programs")}>{t("go to programs →")}</button>;
    case "theme": return <ThemeChoice state={state} />;
    case "language":
      return <SelectBox label={t("language")} value={language} options={LANGUAGES.map((each) => [each.id, each.name])}
        onChange={(e) => setLanguage(e.currentTarget.value as Language)} />; // the options are the languages
    case "check_now": return <CheckNow state={state} />;
    default: return <KindControl state={state} row={row} />;
  }
}

type SettingLineProps = { state: SettingsState; id: string; crumb?: string | null };

// One setting's row: its words, its mark (saved, or why not) and its control.
export function SettingLine({ state, id, crumb = null }: SettingLineProps): JSX.Element {
  const row = state.rowById[id];
  const { isSaved, refused } = state.formState;
  const error = id === "comfy_host" && state.comfyTest.status === "err" ? state.comfyTest.error : searchError(state, id) ?? refused(id);
  return (
    <SettingRow label={tw(row.label)} hint={row.hint && tw(row.hint)} warn={searchWarn(state, id)}
      crumb={crumb} saved={isSaved(id)} error={error} wide={!!row.wide}><OwnControl state={state} row={row} /></SettingRow>
  );
}
