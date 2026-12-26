// The saved ComfyUI hosts as they stand now (GET /comfy/hosts): which is in use, whether each
// answers, and which pipelines run on each whichever is in use. Asked only while more than one is
// kept: with one there is nothing to choose between, `hosts` is empty, and every part that offers a
// choice shows nothing. Asked again every few seconds, sooner while a host some pipeline runs on is
// down, and at once when the settings change. The host in use has its own check, asked more often
// (state/comfy.tsx).

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { usePolling } from "../lib/hooks.js";
import { useSavedServices } from "./saved_services.js";
import type { SavedServices } from "./saved_services.js";

const UP_MS = 15000;
const DOWN_MS = 5000;

type Listed = Schema<"ComfyHostListed">;
// A saved host; `health` is null until it was asked.
export type ComfyHostNow = Omit<Listed, "health"> & { health: Listed["health"] | null };

export type ComfyHosts = {
  hosts: ComfyHostNow[];
  isChecking: boolean;
  recheck: (id: string) => void;
  reload: () => void;
};

const NONE: ComfyHosts = { hosts: [], isChecking: false, recheck() {}, reload() {} };
const ComfyHostsContext = createContext<ComfyHosts>(NONE);

// The saved hosts, each with what the last answer said of it: a rename or a switch shows at once.
const nowOf = (saved: SavedServices, answered: Listed[]): ComfyHostNow[] => saved.hosts.map((host) => {
  const said = answered.find((each) => each.id === host.id);
  return { ...host, in_use: host.id === saved.hostId, health: said?.health ?? null, pipelines: said?.pipelines ?? [] };
});

function useHostsCheck(saved: SavedServices, isOn: boolean) {
  const [answered, setAnswered] = useState<Listed[]>([]);
  const [asked, setAsked] = useState(0);
  const [isChecking, setChecking] = useState(false);
  const newest = useRef(0);
  const reload = useCallback(async () => {
    if (!isOn) return;
    const turn = ++newest.current;
    try {
      const { hosts } = await api.comfy.hosts();
      if (turn === newest.current) setAnswered(hosts); // an older answer never lands over a newer one
    } catch {
      // Not answered: keep what was known; the server not answering has its own notice.
    } finally {
      setAsked((count) => count + 1);
    }
  }, [isOn]);
  const recheck = useCallback((id: string) => {
    setChecking(true);
    api.comfy.health(true, id).catch(() => {}).then(reload).finally(() => setChecking(false));
  }, [reload]);
  useEffect(() => { reload(); }, [saved, reload]);
  const isWantedDown = answered.some((host) => host.pipelines.length > 0 && !host.health.ok);
  usePolling(reload, asked, isWantedDown ? DOWN_MS : UP_MS, isOn);
  return { answered, isChecking, recheck, reload };
}

export function ComfyHostsProvider({ children }: { children: Children }): JSX.Element {
  const saved = useSavedServices();
  const isOn = saved.hosts.length > 1;
  const { answered, ...check } = useHostsCheck(saved, isOn);
  const hosts = useMemo(() => (isOn ? nowOf(saved, answered) : NONE.hosts), [saved, isOn, answered]);
  return <ComfyHostsContext.Provider value={{ ...check, hosts }}>{children}</ComfyHostsContext.Provider>;
}

// `{ hosts, isChecking, recheck(id), reload() }`; `hosts` is empty while only one is kept.
export const useComfyHosts = (): ComfyHosts => useContext(ComfyHostsContext);

// Where work goes: to the `host` asked for, else to the one its `pipeline` (a ref) runs on.
export type ComfyTarget = { pipeline?: string | null; host?: string | null };

// A pipeline saved before scopes were is named without one.
const isNamed = (refs: ReadonlyArray<string>, pipeline: string): boolean =>
  refs.some((ref) => ref === pipeline || ref.slice(ref.indexOf(":") + 1) === pipeline);

// The saved host work goes to, null for the one in use (as the server settles it, `host_for`).
export function hostFor(hosts: ReadonlyArray<ComfyHostNow>, { pipeline, host }: ComfyTarget): ComfyHostNow | null {
  const asked = host ? hosts.find((each) => each.id === host) : undefined;
  return asked ?? (pipeline ? hosts.find((each) => isNamed(each.pipelines, pipeline)) : undefined) ?? null;
}
