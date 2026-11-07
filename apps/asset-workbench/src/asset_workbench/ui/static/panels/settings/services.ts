// The services settings (settings.tsx): ComfyUI's host and its test, the LLM's provider, key and
// test, and the board chat's web search key. The connection tests are little state machines beside the form, so a result stays on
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
export type Test = { status: "idle" | "testing" | "ok" | "err"; version?: string | null; ms?: number; model?: string; error?: string; hint?: string;
  at?: string; remembered?: boolean };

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
        : answer.ok ? { status: "ok", version: answer.version, ms: answer.ms } : { status: "err", error: errorText(answer.error) }))
      .catch((e) => setComfyTest({ status: "err", error: errorText(e) }));
  };
  const comfy: Test = comfyTest.status !== "idle" ? comfyTest
    : health.ok == null || health.host !== settings?.comfy_host ? { status: "idle" }
      : health.ok ? { status: "ok", version: health.version } : { status: "err", error: health.error as string };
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
    hasStoredKey: !!settings?.keys_set?.[provider],
    needsKey: !!providers.find((each) => each.id === provider)?.needs_key,
  };
}

export type LlmState = ReturnType<typeof useLlm>;

// The web search key (Tavily): stored, replaced or removed as the LLM key is, one for every provider.
export function useSearchKey({ settings, formState, onChanged }: UseLlmOptions) {
  const showBanner = useBanner();
  const keyField = useKeyField();
  const { key, setKey, setReplacing } = keyField;
  const storeKey = () => formState.keep({ search_api_key: key }, ["search_api_key"])
    .then((isOk) => { if (isOk) { setKey(""); setReplacing(false); showBanner.done(t("key stored")); } });
  const clearKey = () => api.settings.clearSearchKey()
    .then((answer) => { showBanner.done(t("key removed")); onChanged(answer); })
    .catch((e) => showBanner.error(e));
  return { ...keyField, storeKey, clearKey, hasStoredKey: !!settings?.search_key_set };
}

export type SearchKeyState = ReturnType<typeof useSearchKey>;
