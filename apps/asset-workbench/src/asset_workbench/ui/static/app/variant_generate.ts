// Prompts handed to generate from the assets. A variant (make from canvas 2026-11-15, 2B): the
// picture is the row's source and the prompt its words, in a tab whose pipeline takes a picture:
// the active one, else an open one, else a new tab on the first pipeline that does.
// "More like this" (TODO canvas 2026-12-19, 11): the words go to the pipeline that made the asset:
// the active tab when it is on it, else an open tab on it, else a new tab on it; a pipeline no
// longer in the game lands in a tab of the same kind (the active one first), else the active tab.
// The tab takes the asset's settings (its size, changed knobs and pictures; the first asset's when
// there are several), never its seed (TODO 2026-12-21). The row's source is the picture itself, or
// the one a clip started from, when the tab's pipeline takes one. Several assets: one row each,
// one tab per pipeline.

import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { setPref, tabKey } from "../lib/prefs.js";
import { canEdit } from "../shared/edit_render.js";
import { kindOf } from "../shared/pipeline_kind.js";
import { sizeName } from "../stages/generate/generate_model.js";
import { isPaletteSlot } from "../stages/generate_palette.js";
import { pipelineTitle } from "../stages/generate_tabs.js";
import { offerPrompt, takeOfferedPrompts } from "../state/prompt_offer.js";
import type { OfferSource, PromptOffer } from "../state/prompt_offer.js";
import type { GenerateTabsAnswer, Workflow } from "./generate_tabs.js";
import type { Shell } from "./shell.js";

// The row's label and words, the picture (a held render, or a library entry) and its own prompt.
// From the assets also the pipeline that made it (`workflow`, a ref or a file name), what it is
// (`media`: image, video, audio), a track's lyrics, its seed as said (`seed 3`) and the asset.
export type VariantHandoff = {
  label: string;
  prompt: string;
  own?: string;
  lyrics?: string;
  picture?: { render?: string; library?: string; name?: string } | null;
  workflow?: string | null;
  media?: string | null;
  seed?: string;
  asset?: { render?: string; library?: string };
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

// The picture a clip started from, as its row's source: only for a pipeline that needs exactly one
// (which one a row's is for cannot be told of several; the tab's settings carry those), and only
// while this game still holds it.
async function startOf({ asset }: VariantHandoff, { made, workflow }: Landing): Promise<OfferSource | undefined> {
  if (!asset || !made || !workflow?.needs?.length) return undefined;
  const [asked, { sources }] = await Promise.all([api.generate.madeWith(asset), api.generate.sources(made.ref)]);
  const needed = sources.filter((source) => source.role !== "reference" && !isPaletteSlot(source));
  if (needed.length !== 1) return undefined;
  const id = asked.made_with?.sources?.[needed[0].node];
  return id && !asked.missing.includes(id) ? { render_id: id, prompt: "" } : undefined;
}

// The tab set to render as the asset did, and whether it was: a pipeline no longer in the game, or
// an asset from before its settings were kept, leaves the tab's own.
async function takeSettings(tabId: string, { made }: Landing, { asset }: VariantHandoff): Promise<boolean> {
  if (!made || !asset) return false;
  const { taken, size } = await api.generate.takeSettings(tabId, asset);
  if (taken) setPref(tabKey(tabId, sizeName(kindOf(made.type))), size ?? "");
  return taken;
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
async function offerOf(ways: Ways, handoff: VariantHandoff, landing: Landing, isTaken: boolean): Promise<PromptOffer> {
  const takesPicture = !!landing.workflow && canEdit(landing.workflow);
  const source = handoff.picture ? (takesPicture ? await sourceOf(handoff) : undefined) : await startOf(handoff, landing);
  const where = whereOf(ways, landing);
  const made = handoff.workflow ? t("made by {pipeline}", { pipeline: pipelineTitle(ways.generateTabs.workflows, handoff.workflow) }) : "";
  const line = [handoff.seed, made].filter(Boolean).join(" · ");
  return { label: handoff.label, prompt: handoff.prompt, lyrics: handoff.lyrics, source,
    origin: { line, where: isTaken ? t("{where}, with its settings", { where }) : where, seed: handoff.seed || t("this asset") } };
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

const offersOf = (ways: Ways, { landing, handoffs }: Group, isTaken = false): Promise<PromptOffer[]> =>
  Promise.all(handoffs.map((handoff) => offerOf(ways, handoff, landing, isTaken)));

// A row as the server keeps it in a batch.
const rowOf = ({ label, prompt, lyrics, source }: PromptOffer) =>
  ({ label, prompt, axes: [], yours: true, ...(lyrics ? { lyrics } : {}), ...(source ? { source } : {}) });

// The rows of a tab not shown, written into it on the server: a new tab is made with them, an open
// one has them added after its own. Called from the assets, where no prompts step is up to save over them.
async function writeInto(ways: Ways, group: Group): Promise<void> {
  const rows = (await offersOf(ways, group)).map(rowOf);
  const { landing } = group;
  if (landing.pipeline) {
    const made = await api.generate.newTab("blank", { pipeline: landing.pipeline, prompts: rows });
    await takeSettings(made.active, landing, group.handoffs[0]);
    ways.generateTabs.takeTabs(made);
    return;
  }
  if (!landing.tab) return;
  const answer = await api.generate.openTab(landing.tab.id);
  await takeSettings(landing.tab.id, landing, group.handoffs[0]);
  const state = await api.prompts.read();
  await api.prompts.edit([...state.prompts, ...rows] as BodyOf<"editPrompts">["prompts"]);
  ways.generateTabs.takeTabs(answer);
}

// The group shown: its tab opened or made, set to render as its first asset did, and the prompts
// step opened on its rows. `isMoved`: another tab was opened meanwhile, so its own is again.
async function showGroup(ways: Ways, group: Group, isMoved: boolean): Promise<void> {
  const { core, generateTabs } = ways;
  const { landing } = group;
  const answer = landing.pipeline ? await api.generate.newTab("blank", { pipeline: landing.pipeline })
    : landing.tab && (isMoved || !landing.isActive) ? await api.generate.openTab(landing.tab.id) : null;
  const tabId = answer?.active ?? landing.tab?.id;
  const isTaken = !!tabId && await takeSettings(tabId, landing, group.handoffs[0]);
  const offers = await offersOf(ways, group, isTaken);
  core.place.setPlace("projects");
  offerPrompt(offers, !!answer);
  if (answer) generateTabs.takeTabs(answer, "prompts");
  else core.steps.setStage(core.activeId, "prompts");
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
    await showGroup(ways, shown, others.length > 0);
    if (others.length) ways.core.showBanner.info(tn(others.length, "{n} more tab took the rest, on the pipeline that made them", "{n} more tabs took the rest, each on the pipeline that made them"));
  } catch (error) {
    takeOfferedPrompts();
    ways.core.showBanner.error(error as Error);
  }
}
