// The services settings (settings.tsx): ComfyUI's host, its test and a hosted one's key, the LLM's provider, key and
// test, and the board chat's web search: its provider, each provider's key, and its test. The connection tests are little state machines beside the form, so a result stays on
// screen until the user edits and tests again. The key is write-only here -- the server keeps it
// in the OS keyring and never sends it back; it waits for "store key", so a secret is never
// written because the focus happened to move.

import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { useComfyHealth } from "../../state/comfy.js";
import { errorText, t } from "../../lib/i18n.js";
import type { Patch, SettingsFormState } from "./form.js";
import type { SettingsAnswer } from "./sections.js";

// Where a connection stands: idle, testing, ok (with what it answered) or err (and why);
// `remembered` when it is the server's record of an earlier test (`at`), not one run just now.
// `code` is a failed answer's code, where the word for it depends on it (ComfyUI's key).
export type Test = { status: "idle" | "testing" | "ok" | "err"; version?: string | null; ms?: number; model?: string; error?: string; code?: string; hint?: string;
  at?: string; remembered?: boolean; reads?: boolean; detail?: string };

// The provider's last test as the server remembers it (settings.llm_tested), shown until a fresh one.
function remembered(record: Schema<"ProviderTest"> | undefined): Test {
  if (!record) return { status: "idle" };
  return { status: record.ok ? "ok" : "err", model: record.model, at: record.at, remembered: true };
}

// ComfyUI is asked at the host kept in settings, so a host typed and not yet kept is kept first
// (as leaving the field would); a refused host says why under its field instead. Until a test
// here, what the page already knows of the host kept.
export function useComfyTest(settings: SettingsAnswer | null, keepField: SettingsFormState["keepField"]) {
  const health = useComfyHealth();
  const [comfyTest, setComfyTest] = useState<Test>({ status: "idle" });
  const runComfyTest = (): void => {
    setComfyTest({ status: "testing" });
    keepField("comfy_host")
      .then((isKept) => (isKept ? api.comfy.health(true) : null))
      .then((answer) => setComfyTest(answer === null ? { status: "idle" }
        : answer.ok ? { status: "ok", version: answer.version, ms: answer.ms } : { status: "err", error: errorText(answer.error), code: answer.error?.code }))
      .catch((e) => setComfyTest({ status: "err", error: errorText(e) }));
  };
  const comfy: Test = comfyTest.status !== "idle" ? comfyTest
    : health.ok == null || health.host !== settings?.comfy_host ? { status: "idle" }
      : health.ok ? { status: "ok", version: health.version } : { status: "err", error: health.error as string, code: health.code };
  return { comfy, comfyTest, runComfyTest };
}

type UseLlmOptions = { settings: SettingsAnswer | null; formState: SettingsFormState; onChanged: (saved: SettingsAnswer) => void };

// The key typed for the provider, and whether a stored one is being replaced or removed.
function useKeyField() {
  const [key, setKey] = useState("");
  const [isReplacing, setReplacing] = useState(false);
  const [isForgetting, setForgetting] = useState(false);
  return { key, setKey, isReplacing, setReplacing, isForgetting, setForgetting };
}

export function useLlm({ settings, formState, onChanged }: UseLlmOptions) {
  const showBanner = useBanner();
  const { form, setForm, keep } = formState;
  const keyField = useKeyField();
  const { key, setKey, setReplacing } = keyField;
  const [test, setTest] = useState<Test>({ status: "idle" });
  const provider = (form.llm_provider as string | undefined) ?? "local"; // the form holds what the settings sent
  const providers = settings?.providers ?? [];
  // Picking a known provider fills in its endpoint and a default model (both still editable),
  // and is kept at once; "custom" leaves whatever is there for the user to set.
  const pickProvider = (id: string): void => {
    setTest({ status: "idle" });
    // A typed key belongs to the provider it was typed for; carrying it over would store (or
    // test) one vendor's key against another's endpoint.
    setKey("");
    setReplacing(false);
    const preset = providers.find((each) => each.id === id);
    const patch: Patch = { llm_provider: id };
    if (preset && id !== "custom") {
      patch.llm_base_url = preset.base_url;
      // Keep the user's model when the preset has no opinion of its own.
      if (preset.default_model) patch.llm_model = preset.default_model;
    }
    setForm((now) => ({ ...now, ...patch }));
    keep(patch);
  };
  const clearKey = () => api.settings.clearKey(provider)
    .then((answer) => { showBanner.done(t("key removed")); onChanged(answer); })
    .catch((e) => showBanner.error(e));
  const storeKey = () => keep({ llm_provider: provider, llm_api_key: key }, ["llm_api_key"])
    .then((isOk) => { if (isOk) { setKey(""); setReplacing(false); showBanner.done(t("key stored")); } });
  // Test the values in the form, so an endpoint or a key can be checked before it is kept.
  // A typed key goes along; a blank one lets the server fall back to the keyring.
  const runTest = (): void => {
    setTest({ status: "testing" });
    const body: BodyOf<"testWriter"> = { llm_provider: provider, llm_base_url: (form.llm_base_url as string) ?? "", llm_model: (form.llm_model as string) ?? "" };
    if (key) body.llm_api_key = key;
    api.settings.test(body)
      .then((answer) => setTest(answer.ok ? { status: "ok", model: answer.model, ms: answer.ms } : { status: "err", error: errorText(answer.error), hint: answer.hint }))
      .catch((e) => setTest({ status: "err", error: errorText(e) }));
  };
  return {
    ...keyField, provider, providers, pickProvider, clearKey, storeKey, runTest,
    test: test.status !== "idle" ? test : remembered(settings?.llm_tested?.[provider]),
    isTesting: test.status === "testing",
    label: providers.find((each) => each.id === provider)?.label ?? provider,
    hasStoredKey: !!settings?.keys_set?.[provider],
    needsKey: !!providers.find((each) => each.id === provider)?.needs_key,
  };
}

export type LlmState = ReturnType<typeof useLlm>;

// A web search key: Tavily's (`search_api_key`) or smidja-search's (`search_service_key`).
export type SearchKeyId = "search_api_key" | "search_service_key";

// Which setting holds each web search provider's key (settings_registry.SEARCH_KEYS), and the
// provider each provider-only row belongs to (the rows of the provider not chosen are not drawn,
// and a search does not find them).
const KEY_OF: Record<string, SearchKeyId> = { tavily: "search_api_key", "smidja-search": "search_service_key" };
const PROVIDER_ROWS: Record<string, string> = { search_api_key: "tavily", search_address: "smidja-search", search_service_key: "smidja-search" };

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

// The key a hosted ComfyUI asks for (Comfy Cloud); one of your own takes none. It is kept for
// the host in the form (the server keeps one per host and sends it nowhere else), so the host
// goes along with it. ComfyUI is asked again as the key is stored or removed, so its mark says
// at once whether the key is taken.
export function useComfyKey(options: UseLlmOptions) {
  const { recheck } = useComfyHealth();
  const host = (): Patch => ({ comfy_host: options.formState.form.comfy_host as string }); // the form holds what the settings sent
  return { ...useStoredKey(options, "comfy_api_key", recheck, host), hasStoredKey: !!options.settings?.comfy_key_set };
}

export type ComfyKeyState = ReturnType<typeof useComfyKey>;

// What the server's web search test answered, as a connection test.
function searchTestOf(answer: Schema<"SearchTest">): Test {
  return answer.status === "down" ? { status: "err", error: answer.detail }
    : { status: "ok", reads: answer.reads, detail: answer.detail };
}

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
  const [tests, setTests] = useState<Record<string, Test>>({});
  const provider = String(form.search_provider ?? settings?.search_provider ?? "tavily");
  const setTest = (id: string, test: Test): void => setTests((now) => ({ ...now, [id]: test }));
  const runTest = (): void => {
    const chosen = provider;
    setTest(chosen, { status: "testing" });
    (chosen === "smidja-search" ? keepField("search_address") : Promise.resolve(true))
      .then((isKept) => (isKept ? api.settings.testSearch({ search_provider: chosen }) : null))
      .then((answer) => setTest(chosen, answer === null ? { status: "idle" } : searchTestOf(answer)))
      // The server kept what the test showed: read it, so a later look agrees with this one.
      .then(() => api.settings.read().then(onChanged).catch(() => {}))
      .catch((e) => setTest(chosen, { status: "err", error: errorText(e) }));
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
