// Prompts handed to generate from the assets. A variant (make from canvas 2026-11-15, 2B): the
// picture is the row's source and the prompt its words, in a tab whose pipeline takes a picture:
// the active one, else an open one, else a new tab on the first pipeline that does.
// "More like this" (TODO canvas 2026-12-19, 11): the words go to the pipeline that made the asset:
// the active tab when it is on it, else an open tab on it, else a new tab on it; a pipeline no
// longer in the game lands in a tab of the same kind (the active one first), else the active tab.
// Only the words go, never the seed or the settings; the picture goes as the source only when the
// tab's pipeline takes one. Several assets: one row each, one tab per pipeline.

import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { canEdit } from "../shared/edit_render.js";
import { kindOf } from "../shared/pipeline_kind.js";
import { pipelineTitle } from "../stages/generate_tabs.js";
import { offerPrompt, takeOfferedPrompts } from "../state/prompt_offer.js";
import type { OfferSource, PromptOffer } from "../state/prompt_offer.js";
import type { GenerateTabsAnswer, Workflow } from "./generate_tabs.js";
import type { Shell } from "./shell.js";

// The row's label and words, the picture (a held render, or a library entry) and its own prompt.
// From the assets also the pipeline that made it (`workflow`, a ref or a file name), what it is
// (`media`: image, video, audio), a track's lyrics and its seed as said (`seed 3`).
export type VariantHandoff = {
  label: string;
  prompt: string;
  own?: string;
  lyrics?: string;
  picture?: { render?: string; library?: string; name?: string } | null;
  workflow?: string | null;
  media?: string | null;
  seed?: string;
};
type Ways = Pick<Shell, "core" | "generateTabs">;
type Tab = GenerateTabsAnswer["tabs"][number];
// Where a row lands: an open tab (the active one when `isActive`), or a new tab on `pipeline`; `made`
// the pipeline that made it, absent when it is gone from the game; `workflow` the landing tab's.
export type Landing = { tab?: Tab; pipeline?: string; isActive?: boolean; made?: Workflow; workflow?: Workflow };
// What the viewer says of it: the pipeline and the tab.
export type GoesTo = { pipeline: string; tab: string };

const pipelineOf = (workflows: ReadonlyArray<Workflow>, ref: string | null | undefined): Workflow | undefined =>
  (ref ? workflows.find((one) => one.ref === ref || one.name === ref) : undefined);

// The picture as a row's source: a library picture is copied into the project's references first.
async function sourceOf({ picture, own, prompt }: VariantHandoff): Promise<OfferSource | undefined> {
  if (!picture) return undefined;
  if (picture.render) return { render_id: picture.render, prompt: own ?? prompt };
  const kept = await api.generate.keepSource({ library_id: picture.library });
  return { render_id: kept.id, prompt: own ?? prompt, label: picture.name || kept.label };
}

// Whether a tab's pipeline is an image pipeline that takes a picture.
function fits({ generateTabs }: Ways, tab: Tab | undefined): boolean {
  const pipeline = pipelineOf(generateTabs.workflows, tab?.pipeline);
  return !!pipeline && canEdit(pipeline);
}

// The rows left for the prompts step, and the step opened: of the active tab, of `open`, or of a
// new tab on `pipeline`.
async function land(ways: Ways, offers: PromptOffer[], open: Tab | undefined, pipeline: string | null): Promise<void> {
  const { core, generateTabs } = ways;
  core.place.setPlace("projects");
  if (pipeline) {
    offerPrompt(offers, true);
    await generateTabs.add("blank", { pipeline });
  } else if (open) {
    const answer = await api.generate.openTab(open.id);
    offerPrompt(offers, true);
    generateTabs.takeTabs(answer, "prompts");
  } else {
    offerPrompt(offers);
    core.steps.setStage(core.activeId, "prompts");
  }
}

// A variant: to a tab whose pipeline takes its picture.
export async function sendVariant(ways: Ways, handoff: VariantHandoff): Promise<void> {
  const { tabs, workflows } = ways.generateTabs;
  const { showBanner } = ways.core;
  const active = tabs?.tabs.find((tab) => tab.id === tabs.active);
  const isActiveFit = fits(ways, active);
  const open = isActiveFit ? undefined : tabs?.tabs.find((tab) => fits(ways, tab));
  const fresh = isActiveFit || open ? null : workflows.find(canEdit)?.ref ?? null;
  if (!isActiveFit && !open && !fresh) {
    showBanner.error(t("no pipeline takes a picture; import one in the game's pipelines"));
    return;
  }
  try {
    const source = await sourceOf(handoff);
    await land(ways, [{ label: handoff.label, prompt: handoff.prompt, source }], open, fresh);
  } catch (error) {
    takeOfferedPrompts();
    showBanner.error(error as Error);
  }
}

// Where "more like this" puts one asset's row (see the head of this file).
export function landingOf({ generateTabs }: Ways, handoff: VariantHandoff): Landing {
  const { tabs, workflows } = generateTabs;
  const open = tabs?.tabs ?? [];
  const active = open.find((tab) => tab.id === tabs?.active);
  const made = pipelineOf(workflows, handoff.workflow);
  const workflowOf = (tab: Tab | undefined) => pipelineOf(workflows, tab?.pipeline);
  const kind = handoff.media || "image";
  const isTaker = made
    ? (tab: Tab) => workflowOf(tab)?.ref === made.ref
    : (tab: Tab) => { const workflow = workflowOf(tab); return !!workflow && kindOf(workflow.type) === kind; };
  const taker = active && isTaker(active) ? active : open.find(isTaker);
  if (taker) return { tab: taker, isActive: taker === active, made, workflow: workflowOf(taker) };
  if (made) return { pipeline: made.ref, made, workflow: made };
  return { tab: active, isActive: true, workflow: workflowOf(active) };
}

const tabNameOf = ({ generateTabs }: Ways, tab: Tab | undefined): string => (tab ? generateTabs.names[tab.id] || `tab ${tab.id}` : "");

// The viewer's "goes to": the pipeline that made it, and the tab its row lands in.
export function goesTo(ways: Ways, handoff: VariantHandoff): GoesTo {
  const landing = landingOf(ways, handoff);
  const tab = tabNameOf(ways, landing.tab);
  const pipeline = handoff.workflow ? pipelineTitle(ways.generateTabs.workflows, handoff.workflow) : t("none recorded");
  if (landing.pipeline) return { pipeline, tab: t("a new tab on it") };
  if (!landing.made) return { pipeline, tab: t("{tab}, of the same kind: this pipeline is no longer in the game", { tab }) };
  return { pipeline, tab: landing.isActive ? t("{tab}, open now", { tab }) : t("{tab}, already on it", { tab }) };
}

// What the toast says of where the rows went.
function whereOf(ways: Ways, landing: Landing): string {
  const tab = tabNameOf(ways, landing.tab);
  if (!landing.made) return t("in {tab}: the pipeline that made it is no longer in the game", { tab });
  const pipeline = pipelineTitle(ways.generateTabs.workflows, landing.made.ref);
  return landing.pipeline ? t("in a new tab on {pipeline}, the pipeline that made it", { pipeline })
    : t("in {tab}, on {pipeline}, the pipeline that made it", { tab, pipeline });
}

// One asset's row: its words, its picture only when the landing pipeline takes one, and where it came from.
async function offerOf(ways: Ways, handoff: VariantHandoff, landing: Landing): Promise<PromptOffer> {
  const takesPicture = !!landing.workflow && canEdit(landing.workflow);
  const source = takesPicture ? await sourceOf(handoff) : undefined;
  const made = handoff.workflow ? t("made by {pipeline}", { pipeline: pipelineTitle(ways.generateTabs.workflows, handoff.workflow) }) : "";
  const line = [handoff.seed, made].filter(Boolean).join(" · ");
  return { label: handoff.label, prompt: handoff.prompt, lyrics: handoff.lyrics, source,
    origin: { line, where: whereOf(ways, landing), seed: handoff.seed || t("this asset") } };
}

type Group = { landing: Landing; handoffs: VariantHandoff[] };

// The assets by the tab their rows land in: one group per open tab, or per new tab's pipeline.
function groupsOf(ways: Ways, handoffs: VariantHandoff[]): Group[] {
  const groups = new Map<string, Group>();
  for (const handoff of handoffs) {
    const landing = landingOf(ways, handoff);
    const key = landing.pipeline ? "new:" + landing.pipeline : "tab:" + (landing.tab?.id ?? "");
    const group = groups.get(key) ?? { landing, handoffs: [] };
    group.handoffs.push(handoff);
    groups.set(key, group);
  }
  return [...groups.values()];
}

const offersOf = (ways: Ways, { landing, handoffs }: Group): Promise<PromptOffer[]> =>
  Promise.all(handoffs.map((handoff) => offerOf(ways, handoff, landing)));

// A row as the server keeps it in a batch.
const rowOf = ({ label, prompt, lyrics, source }: PromptOffer) =>
  ({ label, prompt, axes: [], yours: true, ...(lyrics ? { lyrics } : {}), ...(source ? { source } : {}) });

// The rows of a tab not shown, written into it on the server: a new tab is made with them, an open
// one has them added after its own. Called from the assets, where no prompts step is up to save over them.
async function writeInto(ways: Ways, group: Group): Promise<void> {
  const rows = (await offersOf(ways, group)).map(rowOf);
  const { landing } = group;
  if (landing.pipeline) {
    ways.generateTabs.takeTabs(await api.generate.newTab("blank", { pipeline: landing.pipeline, prompts: rows }));
    return;
  }
  if (!landing.tab) return;
  const answer = await api.generate.openTab(landing.tab.id);
  const state = await api.prompts.read();
  await api.prompts.edit([...state.prompts, ...rows] as BodyOf<"editPrompts">["prompts"]);
  ways.generateTabs.takeTabs(answer);
}

// "More like this" of one asset or several. The step opens on the active tab's group when there is
// one, else the last; the other groups are written into their tabs first (which moves the active
// tab, so the shown one is opened again), and a toast says how many tabs took the rest.
export async function sendMoreLike(ways: Ways, handoffs: VariantHandoff[]): Promise<void> {
  const groups = groupsOf(ways, handoffs);
  const shown = groups.find((group) => group.landing.isActive) ?? groups[groups.length - 1];
  if (!shown) return;
  const others = groups.filter((group) => group !== shown);
  try {
    for (const group of others) await writeInto(ways, group);
    const { landing } = shown;
    const open = landing.isActive && !others.length ? undefined : landing.tab;
    await land(ways, await offersOf(ways, shown), open, landing.pipeline ?? null);
    if (others.length) ways.core.showBanner.info(tn(others.length, "{n} more tab took the rest, on the pipeline that made them", "{n} more tabs took the rest, each on the pipeline that made them"));
  } catch (error) {
    takeOfferedPrompts();
    ways.core.showBanner.error(error as Error);
  }
}
