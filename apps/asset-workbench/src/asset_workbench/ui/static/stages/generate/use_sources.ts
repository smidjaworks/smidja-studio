// The generate step's source pictures (generate.tsx, generate_sources.tsx): a workflow that starts
// from a picture asks for one per LoadImage node, and the person picks each from the gallery,
// from disk or from the library ({node: what was chosen}). A pipeline's source picture titled
// "palette" is where a palette's strip goes; it is not one to choose.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { unreadOf, useAnswer } from "../../lib/hooks.js";
import { keptPicture, useKeptSources } from "../../shared/kept_sources.js";
import type { KeptPicture } from "../../shared/kept_sources.js";
import { isKeptId } from "../../shared/sources.js";
import * as api from "../../lib/api.js";
import { isPaletteSlot } from "../generate_palette.js";
import type { Prompt, Slot, SlotPicture, Source } from "../generate_sources.js";
import { gapsOf, slotIn, withMany, withMode, withOne, withPicked, withSwapped, without } from "./generate_model.js";
import type { Chosen, Picking, Render } from "./generate_model.js";
import { t } from "../../lib/i18n.js";

const isReference = (source: Source): boolean => source.role === "reference";

// The pipeline's slots, and which of them show: a reference beside the picture to edit is
// optional, hidden until "+ add a reference picture", and a render without it leaves its node out.
function useSlots(pipeline: string | null | undefined) {
  const read = useAnswer<Source[]>(() => (pipeline ? api.generate.sources(pipeline).then((answer) => answer.sources) : null), [pipeline],
    { initial: [], empty: [] });
  const all = read.answer || [];
  const sources = all.filter((source) => !isPaletteSlot(source));
  const [added, setAdded] = useState<string[]>([]);
  useEffect(() => setAdded([]), [pipeline]);
  return {
    sources, unread: unreadOf(read), added, setAdded, hasPaletteSlot: all.some(isPaletteSlot),
    shownSources: sources.filter((source) => !isReference(source) || added.includes(source.node)),
    hiddenRefs: sources.filter((source) => isReference(source) && !added.includes(source.node)),
    // The pictures a render cannot do without; a prompt's own picture and a paste go to the first.
    toEdit: sources.filter((source) => !isReference(source)),
  };
}

type UseSourcesOptions = { pipeline: string | null | undefined; prompts: Prompt[]; images: Render[]; setImages: (change: (now: Render[]) => Render[]) => void;
  // The pictures of the asset the tab took its settings from, by node ("more like this").
  start?: Schema<"Sources"> | null };

// Clip prompts written from pictures (stages/clip_sources.tsx) carry the render each starts
// from. With one picture to edit, those are the choice until the person changes it (references
// beside it are not); with several needed, which node a picture is for cannot be told, so
// nothing is filled in.
function usePromptPictures(toEdit: Source[], prompts: Prompt[], sources: Source[], setChosen: (change: (now: Chosen) => Chosen) => void) {
  const fromPrompts: Record<number, string> = Object.fromEntries(prompts
    .map((prompt, i): [number, string | undefined] => [i, prompt.source && prompt.source.render_id])
    .filter((pair): pair is [number, string] => !!pair[1]));
  const count = Object.keys(fromPrompts).length;
  useEffect(() => {
    if (toEdit.length !== 1 || count === 0) return;
    const node = toEdit[0].node;
    setChosen((all) => (all[node] ? all : { ...all, [node]: { mode: "each", one: null, many: { ...fromPrompts } } }));
  }, [sources, prompts]);
  return { fromPrompts, promptPictures: count };
}

// The pictures an asset was made with fill the slots nothing else does: several pictures to edit,
// and the references beside them, which then show. One picture to edit is the row's own.
function useStartPictures(slots: ReturnType<typeof useSlots>, start: UseSourcesOptions["start"], setChosen: (change: (now: Chosen) => Chosen) => void) {
  const { sources, toEdit, setAdded } = slots;
  useEffect(() => {
    if (!start) return;
    const filled = sources.filter((source) => typeof start[source.node] === "string" && (isReference(source) || toEdit.length > 1));
    if (!filled.length) return;
    setAdded((now) => [...new Set([...now, ...filled.filter(isReference).map((source) => source.node)])]);
    setChosen((all) => filled.reduce((now, { node }) => (now[node] ? now : withOne(now, node, start[node] as string)), all));
  }, [sources.map((source) => source.node).join(" "), start]);
}

export function useSources({ pipeline, prompts, images, setImages, start = null }: UseSourcesOptions) {
  const showBanner = useBanner();
  const slots = useSlots(pipeline);
  const [chosen, setChosen] = useState<Chosen>({});
  const [picking, setPicking] = useState<Picking | null>(null);
  // Source pictures from disk or the library, kept in the project and chosen by a `ref:` id.
  const keep = useKeptSources();
  useStartPictures(slots, start, setChosen);
  const fromPrompts = usePromptPictures(slots.toEdit, prompts, slots.sources, setChosen);
  // A render only while it is in the gallery; a kept picture by its id, named as this page kept it
  // or as the prompt written from it says.
  const keptLabel = (id: string) => prompts.map((prompt) => prompt.source).find((source) => source && source.render_id === id)?.label;
  const imageOf = (id: string | null | undefined): SlotPicture | null => (!id ? null
    : images.find((image) => image.id === id) || keep.kept[id] || (isKeptId(id) ? keptPicture(id, keptLabel(id)) : null));
  const slot = (node: string): Slot => slotIn(chosen, node);
  const showError = (error: unknown) => { showBanner.error(error as Error); }; // whatever a keep or a picker threw
  // The filmstrip passes its own `onChosen`, which also moves its selection on.
  const chooseId = (id: string) => {
    if (picking && picking.onChosen) picking.onChosen(id); else if (picking) setChosen((all) => withPicked(all, picking, id));
    setPicking(null);
  };
  const toGallery = (picture: KeptPicture) => api.generate.sourceToGallery(picture.id, picture.label).then((answer) => {
    setImages((now) => (now.some((image) => image.id === answer.image.id) ? now : [...now, answer.image]));
    setChosen((all) => withSwapped(all, picture.id, answer.image.id));
    showBanner(t("{name} is in assets now", { name: picture.label }));
  }).catch(showError);
  return {
    ...slots, ...fromPrompts, chosen, picking, setPicking, keep, imageOf, slot, showError, chooseId, toGallery,
    gaps: (source: Source) => gapsOf(slot(source.node), prompts, imageOf),
    setMode: (node: string, mode: Slot["mode"]) => setChosen((all) => withMode(all, node, mode, prompts.length)),
    setMany: (node: string, many: Slot["many"]) => setChosen((all) => withMany(all, node, many)),
    setOne: (node: string, id: string) => setChosen((all) => withOne(all, node, id)),
    // A reference taken out is hidden again, and what was chosen for it is forgotten.
    takeOut: (node: string) => { slots.setAdded((now) => now.filter((each) => each !== node)); setChosen((all) => without(all, node)); },
    isReference,
  };
}

export type Sources = ReturnType<typeof useSources>;
