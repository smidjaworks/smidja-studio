// The saved ComfyUI hosts and LLM connections on settings › ComfyUI and › LLM (host_list.tsx,
// connection_list.tsx; canvas Fn4GGNfo, H1): the list, the one in use, each one's test, and the
// dialog that adds or edits one (`editing`: "new", an id, or null) and the question before one is
// removed. Every change answers the settings, handed up through `onChanged`.

import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { useComfyHealth } from "../../state/comfy.js";
import { errorText, t } from "../../lib/i18n.js";
import type { Test } from "./services.js";
import type { SettingsAnswer } from "./sections.js";

type ListOptions = { settings: SettingsAnswer | null; onChanged: (saved: SettingsAnswer) => void };

export type ComfyHost = Schema<"ComfyHost">;
export type LlmConnection = Schema<"LlmConnection">;

// Which one a dialog is open for, which is being asked whether it answers, and which removed.
function useListState() {
  const [editing, setEditing] = useState<string | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const [tests, setTests] = useState<Record<string, Test>>({});
  const setTest = (id: string, test: Test): void => setTests((now) => ({ ...now, [id]: test }));
  return { editing, setEditing, removing, setRemoving, tests, setTest };
}

// What a host's test answered, as a connection test.
const hostTestOf = (answer: Answer<"testComfyHost">): Test => (answer.ok
  ? { status: "ok", version: answer.version, ms: answer.ms }
  : { status: "err", error: errorText(answer.error), code: answer.error?.code });

export function useHostList({ settings, onChanged }: ListOptions) {
  const showBanner = useBanner();
  const { recheck } = useComfyHealth();
  const list = useListState();
  const hosts = settings?.comfy_hosts ?? [];
  const inUse = settings?.comfy_host_id ?? "";
  const changed = (answer: SettingsAnswer): void => { onChanged(answer); recheck(); };
  const test = (id: string): void => {
    list.setTest(id, { status: "testing" });
    api.comfyHosts.test(id).then((answer) => list.setTest(id, hostTestOf(answer)))
      .catch((e) => list.setTest(id, { status: "err", error: errorText(e) }));
  };
  const use = (id: string): void => {
    api.comfyHosts.use(id).then((answer) => { changed(answer); showBanner.done(t("renders go to {name} now", { name: nameOf(hosts, id) })); })
      .catch((e) => showBanner.error(e));
  };
  const remove = (id: string): Promise<void> => api.comfyHosts.remove(id).then(changed);
  // The dialog's save: a new host, or the one edited; answers whether it was kept.
  const save = (body: BodyOf<"addComfyHost">): Promise<void> => (list.editing === "new"
    ? api.comfyHosts.add(body) : api.comfyHosts.edit(list.editing ?? "", body)).then(changed);
  return { ...list, hosts, inUse, test, use, remove, save };
}

export type HostList = ReturnType<typeof useHostList>;

// What a connection's last test showed, as the server keeps it (settings.llm_tested, by id).
function rememberedTest(settings: SettingsAnswer | null, id: string): Test | undefined {
  const record = settings?.llm_tested?.[id];
  return record ? { status: record.ok ? "ok" : "err", model: record.model, at: record.at, remembered: true } : undefined;
}

export function useConnectionList({ settings, onChanged }: ListOptions) {
  const showBanner = useBanner();
  const list = useListState();
  const connections = settings?.llm_connections ?? [];
  const inUse = settings?.llm_connection_id ?? "";
  // A connection's test is kept by the server as its own: read the settings again after it.
  const test = (id: string): Promise<void> => {
    list.setTest(id, { status: "testing" });
    return api.settings.test({ llm_connection: id })
      .then((answer) => list.setTest(id, answer.ok ? { status: "ok", model: answer.model, ms: answer.ms } : { status: "err", error: errorText(answer.error), hint: answer.hint }))
      .then(() => api.settings.read().then(onChanged).catch(() => {}))
      .catch((e) => list.setTest(id, { status: "err", error: errorText(e) }));
  };
  const use = (id: string): void => {
    api.llmConnections.use(id).then((answer) => { onChanged(answer); showBanner.done(t("prompts are written with {name} now", { name: nameOf(connections, id) })); })
      .catch((e) => showBanner.error(e));
  };
  const remove = (id: string): Promise<void> => api.llmConnections.remove(id).then(onChanged);
  const save = (body: BodyOf<"addLlmConnection">): Promise<void> => (list.editing === "new"
    ? api.llmConnections.add(body) : api.llmConnections.edit(list.editing ?? "", body)).then(onChanged);
  const testOf = (id: string): Test => list.tests[id] ?? rememberedTest(settings, id) ?? { status: "idle" };
  return { ...list, connections, inUse, test, testOf, use, remove, save, handBack: onChanged };
}

export type ConnectionList = ReturnType<typeof useConnectionList>;

export const nameOf = (entries: ReadonlyArray<{ id: string; name: string }>, id: string): string => entries.find((each) => each.id === id)?.name ?? id;
