// The generate step's words and sums (generate.tsx): the seed's choices, the source pictures
// chosen for each node of the pipeline, the optional parameters changed, and what is in the way
// of a render. Pure.

import { pad } from "../../lib/format.js";
import { paramKind } from "../../shared/param_kinds.js";
import type { Prompt, Slot, SlotPicture, Source } from "../generate_sources.js";
import type { Overrides } from "../generate_track.js";
import { t } from "../../lib/i18n.js";

export type Render = Schema<"Render">;
export type Field = Schema<"RenderField">;
// The choice of each node, by the node.
export type Chosen = Record<string, Slot>;
// Which picker is open: a node's one picture (`index` null) or one prompt's, and who hears the choice.
export type Picking = { node: string; index: number | null; onChosen?: (id: string) => void };

// Suggestions only: the size box accepts any WxH.
export const SIZES = ["512x512", "768x768", "1024x1024", "768x1152", "1152x768"];
export const STRATEGIES: Choice[] = [
  ["increment", t("increment"), t("seed + 1 per image")],
  ["fixed", t("fixed"), t("same seed every image")],
  ["random", t("random"), t("new seed each time")],
];
export const SCOPES: Choice[] = [
  ["image", t("image"), t("a seed per image")],
  ["prompt", t("prompt"), t("one seed per prompt")],
  ["batch", t("batch"), t("one seed for all")],
];
export const among = (list: ReadonlyArray<Choice>) => (value: unknown): boolean => list.some((choice) => Array.isArray(choice) && choice[0] === value);
// A tab keeps its knobs under its own keys (lib/prefs.ts tabKey). A tab that never chose one starts
// on the first tab's.
export const sizeName = (kind: string): string => `size.${kind === "video" ? "video" : "image"}`;

// Same range comfy-batch draws its own random seeds from.
export const randomSeed = (): number => crypto.getRandomValues(new Uint32Array(1))[0];

const EMPTY: Slot = { mode: "all", one: null, many: {} };
export const slotIn = (chosen: Chosen, node: string): Slot => chosen[node] || EMPTY;

// Going to one-per-prompt starts every empty prompt with the single choice.
export function withMode(chosen: Chosen, node: string, mode: Slot["mode"], prompts: number): Chosen {
  const slot = slotIn(chosen, node);
  const many = { ...slot.many };
  if (mode === "each" && slot.one) for (let i = 0; i < prompts; i += 1) if (!many[i]) many[i] = slot.one;
  return { ...chosen, [node]: { ...slot, mode, many } };
}

export const withMany = (chosen: Chosen, node: string, many: Slot["many"]): Chosen =>
  ({ ...chosen, [node]: { ...(chosen[node] || { mode: "each", one: null }), mode: "each", many } });
export const withOne = (chosen: Chosen, node: string, id: string): Chosen =>
  ({ ...chosen, [node]: { ...(chosen[node] || { mode: "all", many: {} }), one: id } });

// What the picker chose, on the node's one picture or on one prompt's.
export function withPicked(chosen: Chosen, { node, index }: Picking, id: string): Chosen {
  const slot = slotIn(chosen, node);
  return { ...chosen, [node]: index == null ? { ...slot, one: id } : { ...slot, many: { ...slot.many, [index]: id } } };
}

export function without(chosen: Chosen, node: string): Chosen {
  const rest = { ...chosen };
  delete rest[node];
  return rest;
}

// A kept picture held in the gallery too: wherever it is chosen, the gallery image stands in for it.
export function withSwapped(chosen: Chosen, from: string, to: string): Chosen {
  const swap = (id: string): string => (id === from ? to : id);
  return Object.fromEntries(Object.entries(chosen).map(([node, slot]) => [node, {
    ...slot, one: slot.one == null ? slot.one : swap(slot.one),
    many: Object.fromEntries(Object.entries(slot.many).map(([at, id]) => [at, swap(id)])),
  }]));
}

type ImageOf = (id: string | null | undefined) => SlotPicture | null;

// How many pictures a slot still lacks: its one, or each prompt's.
export const gapsOf = (slot: Slot, prompts: ReadonlyArray<Prompt>, imageOf: ImageOf): number =>
  (slot.mode === "all" ? (imageOf(slot.one) ? 0 : 1) : prompts.filter((_, i) => !imageOf(slot.many[i])).length);

// What goes to the server for each slot: one image for every prompt, or a list by prompt.
export const sourcesOf = (sources: ReadonlyArray<Source>, chosen: Chosen, prompts: ReadonlyArray<Prompt>): Schema<"Sources"> =>
  Object.fromEntries(sources.map((source) => {
    const slot = slotIn(chosen, source.node);
    // a prompt with no picture of its own goes as a hole the server refuses, as before
    return [source.node, slot.mode === "all" ? slot.one as string : prompts.map((_, i) => slot.many[i])];
  }));

// The prompts that still need a picture in a one-per-prompt slot, as their numbers.
export function missingNumbers(missing: ReadonlyArray<Source>, chosen: Chosen, prompts: ReadonlyArray<Prompt>, imageOf: ImageOf): string[] {
  const gaps = missing.flatMap((source) => {
    const slot = slotIn(chosen, source.node);
    return slot.mode === "each" ? prompts.map((_, i) => i).filter((i) => !imageOf(slot.many[i])) : [];
  });
  return [...new Set(gaps)].sort((a, b) => a - b).map((i) => pad(i + 1));
}

type BlockerInput = { pipeline: string | null | undefined; prompts: number; paletteBlock: string | null; missing: number; numbers: string[] };

// What stops render, in words, or null.
export function blockerOf({ pipeline, prompts, paletteBlock, missing, numbers }: BlockerInput): string | null {
  if (!pipeline) return t("choose a pipeline in the pipeline step first");
  if (prompts === 0) return t("write prompts in the prompts step first");
  if (paletteBlock) return paletteBlock;
  if (missing === 0) return null;
  if (!numbers.length) return t("choose a source image");
  return numbers.length === 1 ? t("prompt {n} still needs a source image", { n: numbers[0] })
    : t("prompts {list} still need a source image", { list: numbers.join(", ") });
}

export const paramKey = (field: { node: string; widget: string }): string => `${field.node}::${field.widget}`;

// Only what was changed from the workflow's saved value is sent; the rest renders as saved.
export const isChanged = (field: Field, values: Record<string, unknown>): boolean =>
  String(values[paramKey(field)] ?? "") !== String(field.value ?? "");

// The changed parameters as overrides on their nodes, with the knobs' own after them.
export function overridesOf(changed: ReadonlyArray<Field>, values: Record<string, unknown>, knobs: Overrides): Overrides {
  const overrides: Overrides = {};
  for (const field of changed) {
    const raw = values[paramKey(field)];
    if (raw === "" || raw == null) continue;
    const value = paramKind(field.kind).parse(raw as string); // a field's value is what its input typed
    if (value === undefined) continue;
    (overrides[field.node] || (overrides[field.node] = {}))[field.widget] = value;
  }
  for (const [node, widgets] of Object.entries(knobs)) overrides[node] = { ...(overrides[node] || {}), ...widgets };
  return overrides;
}

// How long one render took, over the last few that say so.
export function averageSeconds(images: ReadonlyArray<Render>): number | null {
  const timed = images.slice(-16).map((image) => image.params && image.params.render_seconds)
    .filter((seconds): seconds is number => typeof seconds === "number" && seconds > 0);
  return timed.length ? timed.reduce((a, b) => a + b, 0) / timed.length : null;
}
