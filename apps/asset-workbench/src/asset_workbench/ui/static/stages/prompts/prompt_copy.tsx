// The prompts step's "copy to tab" (prompts/): its kept prompts copied to another generate tab,
// or to a new one.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { MenuButton } from "../../ui/menus.js";
import { IconChevronDown, IconPlus } from "../../ui/icons.js";
import { PipelineIcon } from "../../shared/pipeline_kind.js";
import { tabNames } from "../generate_tabs.js";
import type { GenerateTab, TabName, Workflow } from "../generate_tabs.js";
import { t, tn, tw, w } from "../../lib/i18n.js";

// What a pipeline of each kind wants of a prompt copied to it, beside the tab's name.
const WANTS: Record<string, string> = { image: "", video: w("needs a start picture each"), audio: w("needs lyrics") };

// The fields of a prompt that travel to another tab.
export type CopiedPrompt = { prompt: string; label?: string; axes?: unknown; lyrics?: string | null; source?: unknown };

const copyOf = (prompts: ReadonlyArray<CopiedPrompt>): CopiedPrompt[] =>
  prompts.map(({ prompt, label, axes, lyrics, source }) => ({ prompt, label, axes, lyrics, source }));

// The menu: every other tab, then a new one.
function copyItems(others: ReadonlyArray<GenerateTab>, names: Record<string, TabName>): MenuItem[] {
  return [
    ...others.map((tab) => {
      const kind = names[tab.id].kind;
      return {
        id: tab.id, label: names[tab.id].name, desc: (kind && tw(WANTS[kind])) || tn(tab.prompts, "{n} prompt", "{n} prompts"),
        icon: kind && <span class={"k-icon k-" + kind}><PipelineIcon type={kind} size="sm" /></span>,
      };
    }),
    ...(others.length ? ["divider" as const] : []),
    { id: "new", label: t("a new tab with these prompts…"), icon: <IconPlus size="sm" />, desc: t("choose its pipeline next") },
  ];
}

type CopyToTabProps = {
  tabs: Answer<"getGenerateTabs">;
  workflows: Workflow[];
  prompts: CopiedPrompt[];
  onDone: (tabs: Answer<"getGenerateTabs">, step?: string) => void;
};

// "copy to tab ▾" (canvas 2026-10-24, D): this tab's kept prompts go after another tab's own,
// or start a new tab, which opens on its pipeline step. The prompts stay here too.
export function CopyToTab({ tabs, workflows, prompts, onDone }: CopyToTabProps): JSX.Element {
  const showBanner = useBanner();
  const names = tabNames(tabs.tabs, workflows);
  const others = tabs.tabs.filter((tab) => tab.id !== tabs.active);
  const count = prompts.length;
  const fail = (error: Error) => showBanner.error(error);
  const handlePick = (id: string) => {
    // the body's prompts are loose objects on the wire; these are the fields a prompt carries
    const body = copyOf(prompts) as Array<Record<string, unknown>>;
    if (id === "new") {
      api.generate.newTab("blank", { prompts: body }).then((answer) => onDone(answer, "pipeline")).catch(fail);
      return;
    }
    api.generate.copyPrompts(id, body)
      .then((answer) => { onDone(answer); showBanner.done(tn(count, "copied {n} prompt to {tab}", "copied {n} prompts to {tab}", { tab: names[id].name })); })
      .catch(fail);
  };
  return <MenuButton title={count < 1 ? t("copy the prompts to another tab") : tn(count, "copy this prompt to another tab", "copy these {n} prompts to another tab")}
    disabled={count === 0} label={<>{t("copy to tab")} <IconChevronDown size="sm" /></>} items={copyItems(others, names)} onPick={handlePick} />;
}
