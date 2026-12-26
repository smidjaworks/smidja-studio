// The status panel's built-in rows (state/status_sources.ts; canvas 2026-11-21, S3): ComfyUI,
// from the health the page asks every few seconds (state/comfy.tsx), each other connection check
// (state/checks.tsx), and a newer version of the app (state/updates.tsx). Each says its state in
// one line and offers one action; ComfyUI's line also offers to change the host. While more than
// one host (or LLM connection) is kept, its row has a select of them naming the one in use, and
// picking another puts it in use at once (state/saved_services.ts). Another saved host some pipeline
// runs on has a row of its own under it (state/comfy_hosts.tsx).

import { agoText, joined, msText } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";
import { pref } from "../lib/prefs.js";
import { openSettings } from "../lib/settings_link.js";
import { useBanner } from "../ui/banner.js";
import type { Toaster } from "../ui/banner.js";
import { checkName, checkReason, everyName, providerOf, useChecks } from "../state/checks.js";
import type { CheckState } from "../state/checks.js";
import { downWord, healthOf, isKeyTrouble, useComfyHealth } from "../state/comfy.js";
import type { ComfyHealth } from "../state/comfy.js";
import { useComfyHosts } from "../state/comfy_hosts.js";
import type { ComfyHostNow } from "../state/comfy_hosts.js";
import { offered, UPDATE_SEEN_PREF, useUpdates } from "../state/updates.js";
import { registerStatusFeed } from "../state/status_sources.js";
import { switchConnection, switchHost, useSavedServices } from "../state/saved_services.js";
import type { SavedServices } from "../state/saved_services.js";
// A game inside its Godot project adds its own row (shared/godot_status.ts).
import "../shared/godot_status.js";
import type { StatusChoice, StatusSource } from "../state/status_sources.js";

// ComfyUI: checking, running where and how fast, why it does not answer, or that it would not
// take the key (a hosted one: "key refused", "needs a key").
function comfyLine(health: ComfyHealth): string {
  const { ok, host, version, error, code, ms } = health;
  if (ok === null) return t("checking {host}…", { host: host || "ComfyUI" });
  if (ok) return joined(t("running at {host}", { host }), version, msText(ms));
  if (isKeyTrouble(code)) return joined(downWord(code, ""), error);
  return t("no answer: {reason}", { reason: error || t("not reachable at {host}", { host }) });
}

// Which saved host is in use, and switching to another; ComfyUI is asked again at once. None while
// only one is kept.
function hostChoice(saved: SavedServices, recheck: () => void, showBanner: Toaster): StatusChoice | undefined {
  if (saved.hosts.length < 2) return undefined;
  return {
    label: t("ComfyUI host in use"), value: saved.hostId, options: saved.hosts.map((host) => [host.id, host.name]),
    onPick: (id) => { switchHost(id).then(recheck).catch((error) => showBanner.error(error)); },
  };
}

// A host some pipeline runs on though another is in use: how many run there, and how it stands.
function otherHostRow(host: ComfyHostNow, isChecking: boolean, recheck: (id: string) => void): StatusSource {
  const { ok, error, version, ms, code } = healthOf(host);
  const runs = tn(host.pipelines.length, "{n} pipeline runs here", "{n} pipelines run here");
  const stands = ok === null ? t("checking…") : ok ? (version ? joined(version, msText(ms)) : t("responds")) : joined(downWord(code, t("no answer")), error);
  return {
    id: `comfyui:${host.id}`, group: "connections", name: joined("ComfyUI", host.name), line: joined(runs, host.url, stands),
    tone: ok === null ? "unknown" : ok ? "ok" : "danger", isChecking: ok === null,
    action: { label: isChecking ? t("checking…") : t("check again"), run: () => recheck(host.id), isBusy: isChecking },
    more: ok === false ? { label: t("ComfyUI settings…"), run: () => openSettings("comfyui"), leaves: true } : undefined,
  };
}

function useComfyFeed(): StatusSource[] {
  const showBanner = useBanner();
  const health = useComfyHealth();
  const saved = useSavedServices();
  const { ok, code, checking, recheck } = health;
  const { hosts, isChecking, recheck: recheckHost } = useComfyHosts();
  const others = hosts.filter((host) => !host.in_use && host.pipelines.length > 0);
  const inUse = others.length > 0 && hosts.find((host) => host.in_use);
  const more = isKeyTrouble(code) ? t("ComfyUI settings…") : t("change host…");
  return [{
    id: "comfyui", group: "connections", name: joined("ComfyUI", inUse && inUse.name), line: joined(inUse && t("in use"), comfyLine(health)),
    tone: ok === null ? "unknown" : ok ? "ok" : "danger", isChecking: ok === null,
    action: { label: checking ? t("checking…") : t("check again"), run: recheck, isBusy: checking },
    more: { label: more, run: () => openSettings("comfyui"), leaves: true },
    choice: hostChoice(saved, recheck, showBanner),
  }, ...others.map((host) => otherHostRow(host, isChecking, recheckHost))];
}

// Which saved LLM connection is in use, and switching to another; its check is asked again at once.
function connectionChoice(saved: SavedServices, ask: () => void, showBanner: Toaster): StatusChoice | undefined {
  if (saved.connections.length < 2) return undefined;
  return {
    label: t("LLM connection in use"), value: saved.connectionId, options: saved.connections.map((each) => [each.id, each.name]),
    onPick: (id) => { switchConnection(id).then(ask).catch((error) => showBanner.error(error)); },
  };
}

function checkLine(check: CheckState, isAsking: boolean): string {
  const { last } = check;
  if (isAsking) return t("asking…");
  if (!last) return joined(providerOf(check), t("not asked yet"), everyName(check.every));
  if (!last.ok) return joined(t("no answer: {reason}", { reason: checkReason(check) }), t("checked {ago}", { ago: agoText(last.at) }));
  return joined(providerOf(check), msText(last.latency_ms), everyName(check.every));
}

function checkTone(check: CheckState): StatusSource["tone"] {
  if (!check.last) return "unknown";
  return check.last.ok ? "ok" : "danger";
}

// Every check but ComfyUI's, whose row follows the health asked more often.
function useChecksFeed(): StatusSource[] {
  const showBanner = useBanner();
  const { checks, asking, runNow } = useChecks();
  const saved = useSavedServices();
  return checks.filter((check) => check.kind !== "comfy").map((check) => {
    const isAsking = asking.has(check.id) || (check.running && !check.last);
    const ask = (): void => { runNow(check.id).catch((error) => showBanner.error(error)); };
    return {
      id: `check:${check.id}`, group: "connections", name: checkName(check), tone: checkTone(check), line: checkLine(check, isAsking),
      action: { label: t("check now"), isBusy: isAsking, run: ask },
      choice: check.kind === "llm" ? connectionChoice(saved, ask, showBanner) : undefined,
    };
  });
}

// A newer version, while one is out and not skipped; news until settings › updates is opened.
function useUpdatesFeed(): StatusSource[] {
  const { status } = useUpdates();
  const newer = offered(status);
  if (!newer || !status) return [];
  return [{
    id: "updates", group: "app", name: t("updates"), tone: "info", isSeen: pref(UPDATE_SEEN_PREF, null) === newer.version,
    line: t("{version} is out; this is {mine}", { version: newer.version, mine: status.version }),
    action: { label: t("see what's new →"), run: () => openSettings("updates"), leaves: true },
  }];
}

registerStatusFeed(useComfyFeed);
registerStatusFeed(useChecksFeed);
registerStatusFeed(useUpdatesFeed);
