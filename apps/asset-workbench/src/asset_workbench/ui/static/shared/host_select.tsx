// Which saved ComfyUI work goes to (canvas 2026-12-26, version A), shown only while more than one
// is kept: *runs on*, where every render of a pipeline goes (the pipeline step's card, the
// pipelines table), and the switch beside the render button, this tab's own. Each host stands with
// its dot, its address and what it last said.

import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { joined, msText } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import { SelectBox } from "../ui/select.js";
import type { DotTone } from "../ui/anchored_list.js";
import { downWord, healthOf } from "../state/comfy.js";
import { useComfyHosts } from "../state/comfy_hosts.js";
import type { ComfyHostNow } from "../state/comfy_hosts.js";
import type { Workflow } from "./pipelines_model.js";
import type { RenderHost } from "./render_host.js";

export function hostTone(host: ComfyHostNow): DotTone {
  const { ok } = healthOf(host);
  return ok === null ? "unknown" : ok ? "ok" : "danger";
}

// "http://127.0.0.1:8188 · 0.3.99 · 4 ms", or why it does not answer.
export function hostLine(host: ComfyHostNow): string {
  const { ok, version, ms, code } = healthOf(host);
  if (ok === null) return joined(host.url, t("checking…"));
  if (!ok) return joined(host.url, downWord(code, t("not reachable")));
  return joined(host.url, version ? joined(version, msText(ms)) : t("responds"));
}

const hostOption = (host: ComfyHostNow, ...before: (string | false)[]): Choice =>
  ({ value: host.id, label: host.name, detail: joined(...before, hostLine(host)), dot: hostTone(host) });

type RunsOnProps = { workflow: Workflow; onHost: (host: string | null) => void };

// Where a pipeline runs: the host in use (whichever it is by then), or one of the saved ones always.
export function RunsOnSelect({ workflow, onHost }: RunsOnProps): JSX.Element | null {
  const { hosts } = useComfyHosts();
  const inUse = hosts.find((host) => host.in_use);
  if (!inUse) return null;
  const follows: Choice = { value: "", label: t("in use · {name}", { name: inUse.name }), detail: t("follows the switch in settings"), dot: hostTone(inUse) };
  return <SelectBox className="host-select" size="sm" label={t("{name} runs on", { name: workflow.name })} value={workflow.host ?? ""}
    options={[follows, ...hosts.map((host) => hostOption(host))]} onChange={(event) => onHost(event.currentTarget.value || null)} />;
}

// Setting it: the pipelines as they are listed then, and a toast that says where it runs now.
export function useSetHost(onListed: (workflows: Workflow[]) => void): (workflow: Workflow, host: string | null) => Promise<void> {
  const showBanner = useBanner();
  const { hosts, reload } = useComfyHosts();
  return ({ ref, name }, host) => api.generate.setHost(ref, host).then((answer) => {
    onListed(answer.workflows);
    reload();
    const saved = hosts.find((each) => each.id === host);
    showBanner(saved ? t("{name} runs on {host} now", { name, host: saved.name }) : t("{name} runs on the ComfyUI in use now", { name }));
  }).catch((error) => { showBanner.error(error); });
}

// Beside the render button: where this tab's renders go, the pipeline's own host first.
export function RenderHostSelect({ to }: { to: RenderHost }): JSX.Element | null {
  const { home, at, others } = to;
  if (!home || !at) return null;
  const option = (host: ComfyHostNow): Choice =>
    hostOption(host, host.id === home.id && !to.isInUse && t("where this pipeline runs"), host.in_use && t("the one in use"));
  return <span class="render-host row gap-8"><span class="hint" aria-hidden="true">{t("runs on")}</span>
    <SelectBox className="host-select" label={t("the ComfyUI it renders on")} value={at.id} options={[home, ...others].map(option)}
      onChange={(event) => to.choose(event.currentTarget.value)} /></span>;
}
