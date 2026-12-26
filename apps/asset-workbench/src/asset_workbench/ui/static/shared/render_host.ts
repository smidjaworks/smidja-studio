// Which saved ComfyUI a generate tab's renders go to: where its pipeline runs, or the one chosen
// beside the render button. The tab keeps that choice for as long as it is on that pipeline, in
// this game only: a hosted ComfyUI is paid for, so a choice never follows into another game, or
// onto another pipeline.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { ownPref, setPref, tabKey } from "../lib/prefs.js";
import { useSavedServices } from "../state/saved_services.js";
import { hostFor, useComfyHosts } from "../state/comfy_hosts.js";
import type { ComfyHostNow } from "../state/comfy_hosts.js";

type Kept = { pipeline: string; host: string };

const keptOf = (value: unknown): Kept | null =>
  (value && typeof value === "object" && typeof (value as Kept).host === "string" ? value as Kept : null);

export type RenderHost = {
  // The host asked for, sent with each render; null while they go where the pipeline runs.
  asked: string | null;
  // Where the pipeline runs, whether that is only the host in use, where the renders go now, and
  // every host but the pipeline's own; null and none while only one is kept.
  home: ComfyHostNow | null;
  isInUse: boolean;
  at: ComfyHostNow | null;
  others: ComfyHostNow[];
  choose: (id: string) => void;
};

// `runsOn` is the pipeline's own host when its preset is at hand, known before the hosts are asked.
export function useRenderHost(tab: string, pipeline: string | null | undefined, runsOn?: string | null): RenderHost {
  const key = tabKey(tab, "host");
  const saved = useSavedServices().hosts;
  const { hosts } = useComfyHosts();
  const [kept, setKept] = useState<Kept | null>(() => keptOf(ownPref(key)));
  const own = hostFor(hosts, { pipeline, host: runsOn });
  const home = own ?? hosts.find((host) => host.in_use) ?? null;
  const keep = (next: Kept | null): void => { setKept(next); setPref(key, next); };
  // The pipeline's own host is no choice of the tab's. Until the hosts have answered (a page just
  // opened) the one in use only stands in for it: whatever is picked then is kept, the one in use
  // too, and let go once it turns out to be where the pipeline runs.
  const isKnown = !!own || hosts.some((host) => host.health);
  const wasEarly = useRef(false);
  const isOwn = !!kept && kept.pipeline === pipeline
    && (own ? kept.host === own.id : isKnown && wasEarly.current && kept.host === home?.id);
  useEffect(() => { if (isOwn) keep(null); }, [isOwn]);
  const isKept = !!kept && kept.pipeline === pipeline && saved.length > 1 && saved.some((host) => host.id === kept.host);
  const asked = isKept ? kept.host : null;
  const choose = (id: string): void => {
    wasEarly.current = !isKnown;
    keep(!pipeline || (isKnown && id === home?.id) ? null : { pipeline, host: id });
  };
  return { asked, home, isInUse: !own, at: hosts.find((host) => host.id === asked) ?? home,
    others: hosts.filter((host) => host.id !== home?.id), choose };
}
