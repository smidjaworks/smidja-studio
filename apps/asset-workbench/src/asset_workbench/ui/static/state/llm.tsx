// Whether a model is ready to be asked, for the whole page, as state/comfy.tsx is for ComfyUI: so
// every action that asks the settings' model (the story's writer, the prompt writer, likeness,
// looks, tags) can say so before it is tried (shared/model_status.tsx). Nothing is asked of the
// model for it: it is read off the settings the server answers (GET /settings.json), which hold
// the provider, whether its key is stored, and what its last connection test showed
// (settings › LLM's *test*). The shell hands its settings in as it reads or changes them
// (`takeModelSettings`), and they are read again when the settings dialog closes
// (`recheckModel`), since a test there is remembered by the server only.
//
// `ok` is false when the provider needs a key and has none, or its last test failed; true when
// its last test passed at the base URL it is asked at now; null when it was never tested there
// (or the settings are not read yet), which nobody can call ready or not.

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";

type Settings = Answer<"getSettings">;

export type ModelWhy = "no_key" | "failed" | "untested" | "";
export type ModelReady = { ok: boolean | null; why: ModelWhy; provider: string; model: string };

const UNKNOWN: ModelReady = { ok: null, why: "", provider: "", model: "" };
const sameUrl = (one: string, other: string): boolean => one.trim().replace(/\/+$/, "") === other.trim().replace(/\/+$/, "");

// What the settings say of their model.
export function modelReadyOf(settings: Settings | null): ModelReady {
  if (!settings) return UNKNOWN;
  const preset = (settings.providers ?? []).find((each) => each.id === settings.llm_provider);
  const said = { provider: preset?.label ?? settings.llm_provider, model: settings.llm_model || preset?.default_model || "" };
  if (preset?.needs_key && !settings.keys_set?.[settings.llm_provider]) return { ...said, ok: false, why: "no_key" };
  const tested = settings.llm_tested?.[settings.llm_provider];
  if (!tested || !sameUrl(tested.base_url, settings.llm_base_url)) return { ...said, ok: null, why: "untested" };
  return tested.ok ? { ...said, ok: true, why: "" } : { ...said, ok: false, why: "failed" };
}

let ready: ModelReady = UNKNOWN;
const listeners = new Set<() => void>();

export function takeModelSettings(settings: Settings | null): void {
  ready = modelReadyOf(settings);
  for (const hear of listeners) hear();
}

// The settings read again (a test in settings is remembered by the server only).
export function recheckModel(): void {
  api.settings.read().then(takeModelSettings).catch(() => { /* the server not answering is not the model's state */ });
}

// `{ ok, why, provider, model }`, drawn again when the settings change.
export function useModelReady(): ModelReady {
  const [, bump] = useState(0);
  useEffect(() => {
    const hear = (): void => bump((count: number) => count + 1);
    listeners.add(hear);
    return () => { listeners.delete(hear); };
  }, []);
  return ready;
}
