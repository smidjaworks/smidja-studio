// The title bar's mark for each watched connection whose last check found no answer
// (state/checks.tsx), beside ComfyUI's and drawn as it is (`.comfy-status.down`): a red dot, the
// name and "no answer". Its menu says why and offers to ask again or to open settings ›
// connections. Nothing while every watched check answers; ComfyUI's own check feeds ComfyUI's
// mark (shared/comfy_status.tsx), so it has none here.

import type { JSX } from "preact";
import { MenuButton } from "../ui/menus.js";
import { useBanner } from "../ui/banner.js";
import { IconChevronDown } from "../ui/icons.js";
import { checkName, checkReason, isFailing, useChecks } from "../state/checks.js";
import type { CheckState } from "../state/checks.js";
import { t } from "../lib/i18n.js";

type CheckMarkProps = { check: CheckState; isAsking: boolean; onAsk: () => void; onSettings: () => void };

function CheckMark({ check, isAsking, onAsk, onSettings }: CheckMarkProps): JSX.Element {
  const name = checkName(check);
  const reason = checkReason(check);
  const items: MenuItem[] = [
    { id: "check", label: isAsking ? t("checking…") : t("check now"), desc: reason, disabled: isAsking },
    { id: "settings", label: t("open settings →"), desc: t("settings › connections") },
  ];
  const mark = <><span class="cdot"></span>
    <span class="comfy-status-label">{name}</span>
    <span class="comfy-status-off">{t("no answer")}</span>
    <IconChevronDown size="sm" /></>;
  return <MenuButton className={"comfy-status down check-status" + (isAsking ? " checking" : "")}
    icon={mark} title={`${name}: ${reason}`} items={items} label={t("{name}: no answer", { name })}
    onPick={(id) => (id === "settings" ? onSettings() : onAsk())} />;
}

type CheckMarksProps = { onSettings: () => void };

export function CheckMarks({ onSettings }: CheckMarksProps): JSX.Element {
  const showBanner = useBanner();
  const { checks, asking, runNow } = useChecks();
  const failing = checks.filter((check) => check.kind !== "comfy" && isFailing(check));
  return <>{failing.map((check) => <CheckMark key={check.id} check={check} isAsking={asking.has(check.id)}
    onAsk={() => { runNow(check.id).catch((error) => showBanner.error(error)); }} onSettings={onSettings} />)}</>;
}
