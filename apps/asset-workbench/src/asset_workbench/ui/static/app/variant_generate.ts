// A picture handed to generate as a prompt row of its own (make from canvas 2026-11-15, 2B): the
// picture is the row's source and the prompt its words. A variant's "open in generate" and the
// viewer's "more like this" both come here. The row goes to a tab whose pipeline takes a
// picture: the active one, else an open one, else a new tab on the first pipeline that does.
// "More like this" stays in the active tab, and hands the words alone when its pipeline takes none.

import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { canEdit } from "../shared/edit_render.js";
import { offerPrompt, takeOfferedPrompt } from "../state/prompt_offer.js";
import type { PromptOffer } from "../state/prompt_offer.js";
import type { GenerateTabsAnswer } from "./generate_tabs.js";
import type { Shell } from "./shell.js";

// The row's label and words, the picture (a held render, or a library entry) and its own prompt.
export type VariantHandoff = {
  label: string;
  prompt: string;
  own?: string;
  picture?: { render?: string; library?: string; name?: string } | null;
};
type Ways = Pick<Shell, "core" | "generateTabs">;
type Tab = GenerateTabsAnswer["tabs"][number];

// The picture as a row's source: a library picture is copied into the project's references first.
async function sourceOf({ picture, own, prompt }: VariantHandoff): Promise<PromptOffer["source"]> {
  if (!picture) return undefined;
  if (picture.render) return { render_id: picture.render, prompt: own ?? prompt };
  const kept = await api.generate.keepSource({ library_id: picture.library });
  return { render_id: kept.id, prompt: own ?? prompt, label: picture.name || kept.label };
}

// Whether a tab's pipeline is an image pipeline that takes a picture.
function fits({ generateTabs }: Ways, tab: Tab | undefined): boolean {
  const pipeline = generateTabs.workflows.find((one) => one.ref === tab?.pipeline);
  return !!pipeline && canEdit(pipeline);
}

// The row left for the prompts step, and the step opened: of the active tab, of `open` (an open
// tab that takes a picture), or of a new tab on `pipeline`.
async function land(ways: Ways, offer: PromptOffer, open: Tab | undefined, pipeline: string | null): Promise<void> {
  const { core, generateTabs } = ways;
  core.place.setPlace("projects");
  if (pipeline) {
    offerPrompt(offer, true);
    await generateTabs.add("blank", { pipeline });
  } else if (open) {
    const answer = await api.generate.openTab(open.id);
    offerPrompt(offer, true);
    generateTabs.takeTabs(answer, "prompts");
  } else {
    offerPrompt(offer);
    core.steps.setStage(core.activeId, "prompts");
  }
}

// `isStaying`: the active tab takes the row whatever its pipeline (the words alone when it takes
// no picture), as "more like this" always did.
export async function sendVariant(ways: Ways, handoff: VariantHandoff, isStaying = false): Promise<void> {
  const { tabs, workflows } = ways.generateTabs;
  const { showBanner } = ways.core;
  const active = tabs?.tabs.find((tab) => tab.id === tabs.active);
  const isActiveFit = fits(ways, active);
  const open = isActiveFit || isStaying ? undefined : tabs?.tabs.find((tab) => fits(ways, tab));
  const fresh = isActiveFit || isStaying || open ? null : workflows.find(canEdit)?.ref ?? null;
  if (!isActiveFit && !isStaying && !open && !fresh) {
    showBanner.error(t("no pipeline takes a picture; import one in the game's pipelines"));
    return;
  }
  try {
    const source = isStaying && !isActiveFit ? undefined : await sourceOf(handoff);
    await land(ways, { label: handoff.label, prompt: handoff.prompt, source }, open, fresh);
  } catch (error) {
    takeOfferedPrompt();
    showBanner.error(error as Error);
  }
}
