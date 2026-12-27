// The services settings (settings.tsx): ComfyUI's host in use, its test and a hosted one's key,
// the LLM connection in use and its test (the saved lists are saved_lists.ts), and the board chat's
// web search: its provider, each provider's key, and its test. The connection tests are little
// state machines beside the form, so a result stays on screen until the user edits and tests again. The key is write-only here -- the server keeps it
// in the OS keyring and never sends it back; it waits for "store key", so a secret is never
// written because the focus happened to move.

import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { useComfyHealth } from "../../state/comfy.js";
import { errorText, t } from "../../lib/i18n.js";
import type { Patch, SettingsFormState } from "./form.js";
import type { SettingsAnswer } from "./sections.js";
import type { ConnectionList } from "./saved_lists.js";

// Where a connection stands: idle, testing, ok (with what it answered) or err (and why);
// `remembered` when it is the server's record of an earlier test (`at`), not one run just now.
// `code` is a failed answer's code, where the word for it depends on it (ComfyUI's key).
export type Test = { status: "idle" | "testing" | "ok" | "err"; version?: string | null; ms?: number; model?: string; error?: string; code?: string; hint?: string;
  at?: string; remembered?: boolean; reads?: boolean; detail?: string };

// A test that could not even be asked.
export const failedTest = (error: unknown): Test => ({ status: "err", error: errorText(error) });

// What a ComfyUI host's test (or its health, asked again) answered, as a connection test.
export const hostTestOf = (answer: Answer<"testComfyHost"> | Answer<"checkComfy">): Test => (answer.ok
  ? { status: "ok", version: answer.version, ms: answer.ms }
  : { status: "err", error: errorText(answer.error), code: answer.error?.code });

// What one tiny completion from an LLM connection answered.
export const llmTestOf = (answer: Answer<"testWriter">): Test => (answer.ok
  ? { status: "ok", model: answer.model, ms: answer.ms }
  : { status: "err", error: errorText(answer.error), hint: answer.hint });

// The tests run here since the page opened, one for each saved thing or provider, by its id.
export function useTests() {
  const [tests, setTests] = useState<Record<string, Test>>({});
  const setTest = (id: string, test: Test): void => setTests((now) => ({ ...now, [id]: test }));
  return { tests, setTest };
}

// ComfyUI's test asks the host in use again (its health, which the title bar follows); until a
// test here, or once another host is in use, what the page already knows of the one in use.
export function useComfyTest(settings: SettingsAnswer | null) {
  const health = useComfyHealth();
  const [comfyTest, setComfyTest] = useState<Test & { host?: string }>({ status: "idle" });
  const runComfyTest = (): void => {
    const host = settings?.comfy_host;
    setComfyTest({ status: "testing", host });
    api.comfy.health(true)
      .then((answer) => setComfyTest({ ...hostTestOf(answer), host }))
      .catch((e) => setComfyTest({ ...failedTest(e), host }));
  };
  const comfy: Test = comfyTest.status !== "idle" && comfyTest.host === settings?.comfy_host ? comfyTest
    : health.ok == null || health.host !== settings?.comfy_host ? { status: "idle" }
      : health.ok ? { status: "ok", version: health.version } : { status: "err", error: health.error as string, code: health.code };
  return { comfy, comfyTest, runComfyTest };
}

type UseLlmOptions = { settings: SettingsAnswer | null; formState: SettingsFormState; onChanged: (saved: SettingsAnswer) => void };

// A key typed, and whether a stored one is being replaced or removed. `held`: the key of a dialog
// that keeps what is typed as it closes; one there already shows its field, never a hidden key.
export function useKeyField(held: { key: string; setKey: (key: string) => void } | null = null) {
  const [typed, setTyped] = useState("");
  const [isReplacing, setReplacing] = useState(!!held?.key);
  const [isForgetting, setForgetting] = useState(false);
  return { ...(held ?? { key: typed, setKey: setTyped }), isReplacing, setReplacing, isForgetting, setForgetting };
}

// The LLM connection in use, for the section's head, its mark in the side list and settings ›
// connections: its name, its provider's, and its test (the connection list's).
export function useLlm(settings: SettingsAnswer | null, list: ConnectionList) {
  const inUse = list.connections.find((each) => each.id === list.inUse);
  const provider = (settings?.providers ?? []).find((each) => each.id === inUse?.provider);
  const test = list.testOf(list.inUse);
  return {
    test, runTest: (): void => { list.test(list.inUse); },
    label: inUse?.name ?? "", providerLabel: provider?.label ?? inUse?.provider ?? "", model: inUse?.model ?? "",
  };
}

// A web search key: Tavily's (`search_api_key`) or smidja-search's (`search_service_key`).
type SearchKeyId = "search_api_key" | "search_service_key";

// The web search's providers, by the ids the server knows them by (workbench-websearch).
export const TAVILY = "tavily";
const SMIDJA_SEARCH = "smidja-search";

// Which setting holds each web search provider's key (settings_registry.SEARCH_KEYS), and the
// provider each provider-only row belongs to (the rows of the provider not chosen are not drawn,
// and a search does not find them).
const KEY_OF: Record<string, SearchKeyId> = { [TAVILY]: "search_api_key", [SMIDJA_SEARCH]: "search_service_key" };
const PROVIDER_ROWS: Record<string, string> = { search_api_key: TAVILY, search_address: SMIDJA_SEARCH, search_service_key: SMIDJA_SEARCH };

export const shownForProvider = (rowId: string, provider: string): boolean => !(rowId in PROVIDER_ROWS) || PROVIDER_ROWS[rowId] === provider;

const keyHeld = (settings: SettingsAnswer | null, id: SearchKeyId | undefined): boolean =>
  id === "search_api_key" ? !!settings?.search_key_set : id === "search_service_key" ? !!settings?.search_service_key_set : false;

// Whether a web search provider's key is in the keyring.
export const searchKeyHeld = (settings: SettingsAnswer | null, provider: string): boolean => keyHeld(settings, KEY_OF[provider]);

// A key that is one for every game, stored, replaced or removed as the LLM key is; `onKept`
// hears it stored or removed, and `withKey` is what is kept along with it.
function useStoredKey({ formState, onChanged }: UseLlmOptions, id: SearchKeyId | "comfy_api_key", onKept?: () => void, withKey?: () => Patch) {
  const showBanner = useBanner();
  const keyField = useKeyField();
  const { key, setKey, setReplacing } = keyField;
  const storeKey = () => formState.keep({ ...withKey?.(), [id]: key } as Patch, [id])
    .then((isOk) => { if (isOk) { setKey(""); setReplacing(false); showBanner.done(t("key stored")); onKept?.(); } });
  const clearKey = () => api.settings.clearStoredKey(id)
    .then((answer) => { showBanner.done(t("key removed")); onChanged(answer); onKept?.(); })
    .catch((e) => showBanner.error(e));
  return { ...keyField, id, storeKey, clearKey };
}

// A web search key: its provider's, and whether the keyring holds it.
export function useSearchKey(options: UseLlmOptions, id: SearchKeyId) {
  return { ...useStoredKey(options, id), provider: PROVIDER_ROWS[id], hasStoredKey: keyHeld(options.settings, id) };
}

export type SearchKeyState = ReturnType<typeof useSearchKey>;

// The key a hosted ComfyUI asks for (Comfy Cloud) of the host in use, where a search finds it
// (a saved host's own is typed in its dialog, host_list.tsx); one of your own takes none. It is
// kept for the host in use (the server keeps one per host and sends it nowhere else), so the
// host goes along with it. ComfyUI is asked again as the key is stored or removed, so its mark
// says at once whether the key is taken.
export function useComfyKey(options: UseLlmOptions) {
  const { recheck } = useComfyHealth();
  const host = (): Patch => ({ comfy_host: options.settings?.comfy_host ?? "" });
  return { ...useStoredKey(options, "comfy_api_key", recheck, host), hasStoredKey: !!options.settings?.comfy_key_set };
}

export type ComfyKeyState = ReturnType<typeof useComfyKey>;

// What the server's web search test answered, as a connection test.
function searchTestOf(answer: Schema<"SearchTest">): Test {
  return answer.status === "down" ? { status: "err", error: answer.detail }
    : { status: "ok", reads: answer.reads, detail: answer.detail };
}

// What a provider that answered can do: Tavily's key works; a service of your own reads pages, or not.
export const searchAnswers = (provider: string, test: Test): string =>
  (provider === TAVILY ? t("key works") : test.reads ? t("reads pages") : t("reads no pages"));

// A provider's last test as the server remembers it (settings.search_tested), shown until a fresh
// one; a test at another address than the one kept now says nothing of this one.
function rememberedSearch(settings: SettingsAnswer | null, id: string): Test | undefined {
  const record = settings?.search_tested?.[id];
  if (!record || (record.address && record.address !== settings?.search_address)) return undefined;
  return record.ok ? { status: "ok", reads: record.reads, at: record.at, remembered: true }
    : { status: "err", error: record.detail, at: record.at, remembered: true };
}

// The web search's provider (settings.search_provider, kept when picked) and a test of each, run
// here: the address typed is kept first (as leaving the field would), the key is the stored one.
export function useSearch({ settings, formState, onChanged }: UseLlmOptions) {
  const { form, pick, keepField } = formState;
  const { tests, setTest } = useTests();
  const provider = String(form.search_provider ?? settings?.search_provider ?? TAVILY);
  const runTest = (): void => {
    const chosen = provider;
    setTest(chosen, { status: "testing" });
    (chosen === SMIDJA_SEARCH ? keepField("search_address") : Promise.resolve(true))
      .then((isKept) => (isKept ? api.settings.testSearch({ search_provider: chosen }) : null))
      .then((answer) => setTest(chosen, answer === null ? { status: "idle" } : searchTestOf(answer)))
      // The server kept what the test showed: read it, so a later look agrees with this one.
      .then(() => api.settings.read().then(onChanged).catch(() => {}))
      .catch((e) => setTest(chosen, failedTest(e)));
  };
  const testOf = (id: string): Test | undefined => tests[id] ?? rememberedSearch(settings, id);
  const providers = settings?.search_providers ?? [];
  const labelOf = (id: string): string => providers.find((each) => each.id === id)?.label ?? id;
  return {
    provider, providers, pickProvider: (id: string) => pick("search_provider", id), label: labelOf(provider), labelOf,
    test: testOf(provider) ?? { status: "idle" }, testOf, runTest,
  };
}

export type SearchState = ReturnType<typeof useSearch>;
