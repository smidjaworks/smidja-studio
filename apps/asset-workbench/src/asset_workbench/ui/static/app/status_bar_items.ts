// What the status bar's right holds (desktop look canvas 2026-12-04, T5), in order: ComfyUI (a
// dot and the host in use), the LLM (a dot and the connection in use, or *not answering*), what
// else needs a look (only while something does: a game's engine behind, another check down, a
// newer version), and the app's version. An entry is a hook answering its item now, or null to
// show none, and what a press opens: the status panel under it, or a call of its own. A later
// item is one more line in ITEMS; the bar (ui/status_bar.tsx) never changes for it. The hooks run
// in this order on every render.

import { t, tn } from "../lib/i18n.js";
import { openSettings } from "../lib/settings_link.js";
import type { StatusBarItem } from "../ui/status_bar.js";
import { useChecks } from "../state/checks.js";
import type { CheckState } from "../state/checks.js";
import { useComfyHealth } from "../state/comfy.js";
import { useSavedServices } from "../state/saved_services.js";
import { statusSum, useStatusSources } from "../state/status_sources.js";
import { useUpdates } from "../state/updates.js";

type ItemNow = Omit<StatusBarItem, "id" | "isOpen">;

export type StatusBarEntry = { id: string; use: () => ItemNow | null; opens: "status" | (() => void) };

function useComfyItem(): ItemNow {
  const { ok, host } = useComfyHealth();
  const saved = useSavedServices();
  const name = saved.hosts.find((each) => each.id === saved.hostId)?.name || host || "";
  const said = ok === null ? t("checking…") : ok ? name : t("not answering");
  return { text: ["ComfyUI", said].filter(Boolean).join(" · "), tone: ok === null ? "unknown" : ok ? "ok" : "danger" };
}

const llmCheck = (checks: ReadonlyArray<CheckState>): CheckState | undefined => checks.find((check) => check.kind === "llm");

function useLlmItem(): ItemNow | null {
  const check = llmCheck(useChecks().checks);
  const saved = useSavedServices();
  if (!check) return null;
  const name = saved.connections.find((each) => each.id === saved.connectionId)?.name || check.label.split(" · ").slice(1).join(" · ");
  const { last } = check;
  const said = !last ? t("not asked yet") : last.ok ? name : t("not answering");
  return { text: [t("LLM"), said].filter(Boolean).join(" · "), tone: !last ? "unknown" : last.ok ? "ok" : "danger" };
}

// The panel's other rows, said only while one needs a look or tells news not looked at.
function useOthersItem(): ItemNow | null {
  const llm = llmCheck(useChecks().checks);
  const others = useStatusSources().filter((source) => source.id !== "comfyui" && source.id !== `check:${llm?.id}`);
  const { count, tone } = statusSum(others);
  if (count) return { text: tn(count, "{n} more needs a look", "{n} more need a look"), tone: tone === "danger" ? "danger" : "warn" };
  return tone === "info" ? { text: t("something new"), tone: "info" } : null;
}

function useVersionItem(): ItemNow | null {
  const version = useUpdates().status?.version;
  if (!version) return null;
  return { text: version, label: t("version {version} · about the app", { version }), title: t("about the app") };
}

export const ITEMS: ReadonlyArray<StatusBarEntry> = [
  { id: "comfyui", use: useComfyItem, opens: "status" },
  { id: "llm", use: useLlmItem, opens: "status" },
  { id: "others", use: useOthersItem, opens: "status" },
  { id: "version", use: useVersionItem, opens: () => openSettings("about") },
];

// The items to show now, each with its entry.
export function useStatusBarItems(): { item: StatusBarItem; entry: StatusBarEntry }[] {
  const now = ITEMS.map((entry) => ({ entry, item: entry.use() }));
  return now.flatMap(({ entry, item }) => (item ? [{ entry, item: { ...item, id: entry.id } }] : []));
}
