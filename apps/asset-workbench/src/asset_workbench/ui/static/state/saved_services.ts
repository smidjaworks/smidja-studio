// The ComfyUI hosts and LLM connections kept, for whoever switches the one in use outside
// settings (the title bar's status, app/status_feeds.ts), as state/llm.tsx is for the model: read
// off the settings the shell holds. The shell hands them in as it reads or changes them
// (`takeSavedServices`, app/settings_dialog.ts) with the way to hand a changed answer back, so a
// switch made here is the shell's settings at once.

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";

type Settings = Answer<"getSettings">;

export type SavedServices = {
  hosts: Schema<"ComfyHost">[];
  hostId: string;
  connections: Schema<"LlmConnection">[];
  connectionId: string;
};

const NONE: SavedServices = { hosts: [], hostId: "", connections: [], connectionId: "" };

let saved: SavedServices = NONE;
let handBack: (answer: Settings) => void = () => {};
const listeners = new Set<() => void>();

export function takeSavedServices(settings: Settings | null, onChanged: (answer: Settings) => void): void {
  saved = settings
    ? { hosts: settings.comfy_hosts, hostId: settings.comfy_host_id, connections: settings.llm_connections, connectionId: settings.llm_connection_id }
    : NONE;
  handBack = onChanged;
  for (const hear of listeners) hear();
}

// Put another saved host or connection in use; the shell's settings follow the answer.
export const switchHost = (id: string): Promise<void> => api.comfyHosts.use(id).then((answer) => handBack(answer));
export const switchConnection = (id: string): Promise<void> => api.llmConnections.use(id).then((answer) => handBack(answer));

// What is kept and which is in use, drawn again when the settings change.
export function useSavedServices(): SavedServices {
  const [, bump] = useState(0);
  useEffect(() => {
    const hear = (): void => bump((count: number) => count + 1);
    listeners.add(hear);
    return () => { listeners.delete(hear); };
  }, []);
  return saved;
}
