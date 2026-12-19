// What each picture slot of an edit's pipeline gets (edit_pictures.tsx, variant canvas VA). The
// picture the pipeline works on gets the render; a reference beside it gets nothing (it is taken
// out of the graph, as generate leaves an unfilled reference out), the render again, or another
// picture chosen with the picker generate's source slots use: a render, or a kept picture from
// assets or disk (a `ref:` id). The body says it per node (`slots`).

import type { ComponentChildren, JSX } from "preact";
import { DialogStage } from "../ui/two_pane.js";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/toggles.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { ImagePicker } from "./imagepicker.js";
import { SourcePicture, useKeptSources } from "./kept_sources.js";
import type { SourceImage } from "./kept_sources.js";
import { isPicture } from "./pipeline_kind.js";
import { useRenders } from "./renders.js";

type Slot = Schema<"SourceField">;
type Render = Schema<"Render">;
// What a reference gets; "other" is the picture chosen for it.
type Gets = "none" | "render" | "other";
type SlotChoice = { gets: Gets; picture: SourceImage | null };

const NOTHING: SlotChoice = { gets: "none", picture: null };
export const isReference = (slot: Slot): boolean => slot.role === "reference";
const nameOf = (picture: SourceImage): string => picture.label || picture.prompt || t("a render");

// What the body sends for every slot: the picture itself, nothing, or another picture's id.
export function slotsBody(slots: ReadonlyArray<Slot>, chosen: Record<string, SlotChoice>): Record<string, string> {
  return Object.fromEntries(slots.map((slot) => {
    const choice = isReference(slot) ? chosen[slot.node] || NOTHING : { gets: "render" as Gets, picture: null };
    if (choice.gets === "other" && choice.picture) return [slot.node, choice.picture.id];
    return [slot.node, choice.gets === "none" ? "none" : "picture"];
  }));
}

// A look's slots (edit_modes.ts, LOOK): the character is the picture; each item goes, in order,
// into a reference left with nothing, so one set of renders holds her with all of them.
export function lookSlotsBody(slots: ReadonlyArray<Slot>, chosen: Record<string, SlotChoice>, items: ReadonlyArray<string>): Record<string, string> {
  const body = slotsBody(slots, chosen);
  const left = [...items];
  for (const slot of slots) if (isReference(slot) && body[slot.node] === "none" && left.length) body[slot.node] = left.shift() as string;
  return body;
}

// The pictures among the renders, asked for when the picker opens; none when they could not be
// read (the banner says why).
function usePictureRenders(isWanted: boolean): Render[] | null {
  const renders = useRenders(isWanted);
  if (renders.error) return [];
  return renders.answer && renders.answer.filter(isPicture);
}

// The choice of every reference, by node; a new pipeline starts with nothing chosen.
export function usePictureSlots(slots: ReadonlyArray<Slot>, workflow: string | null | undefined) {
  const [chosen, setChosen] = useState<Record<string, SlotChoice>>({});
  const [picking, setPicking] = useState<string | null>(null);
  useEffect(() => setChosen({}), [workflow]);
  const choose = (node: string, choice: SlotChoice) => setChosen((now) => ({ ...now, [node]: choice }));
  return {
    slots, chosen, picking, setPicking, renders: usePictureRenders(picking != null),
    choiceOf: (node: string): SlotChoice => chosen[node] || NOTHING,
    // "another picture…" opens the picker until one is chosen; chosen, it shows in the row.
    setGets: (node: string, gets: Gets) => (gets === "other" ? setPicking(node) : choose(node, { gets, picture: null })),
    pick: (picture: SourceImage) => { if (picking) choose(picking, { gets: "other", picture }); setPicking(null); },
  };
}

export type PictureSlots = ReturnType<typeof usePictureSlots>;

// The slots a look's two pictures go into (lookSlotsBody): the one worked on, and the first
// reference left with nothing, which takes the item. Null where the pipeline has none.
export function lookSlots(state: PictureSlots): { main: Slot | null; item: Slot | null } {
  const main = state.slots.find((slot) => !isReference(slot)) || null;
  const item = state.slots.find((slot) => isReference(slot) && state.choiceOf(slot.node).gets === "none") || null;
  return { main, item };
}

// What the picture being edited is called in the rows: a render (a picture's edit, a variant) or the
// frame (a frame set's edit, every frame in turn).
export type SlotSubject = "render" | "frame";
type SubjectWords = { itself: string; gets: string; edited: string; again: string };

const wordsOf = (subject: SlotSubject): SubjectWords => (subject === "frame"
  ? { itself: t("the frame"), gets: t("← the frame"), edited: t("← the frame · edited"), again: t("the frame again, as a reference") }
  : { itself: t("the render"), gets: t("← the render"), edited: t("← the render · edited"), again: t("the render again, as a reference") });

const getsOf = (words: SubjectWords): [Gets, string][] => [["none", t("nothing")], ["render", words.itself], ["other", t("another picture…")]];

type ReferenceRowProps = { slot: Slot; state: PictureSlots; words: SubjectWords };

// A reference's row: what it gets, the picture chosen for it, and what nothing means.
function ReferenceRow({ slot, state, words }: ReferenceRowProps): JSX.Element {
  const choice = state.choiceOf(slot.node);
  return <div class="fedit-slot">
    <span>{slot.label} · {slot.node}</span>
    <Segmented label={t("what {what} gets", { what: slot.label })} value={choice.gets} options={getsOf(words)}
      onChange={(gets: Gets) => state.setGets(slot.node, gets)} />
    {choice.gets === "other" && choice.picture
      ? <button type="button" class="btn text small fedit-slot-pick" title={t("choose another picture")} onClick={() => state.setPicking(slot.node)}>
        <SourcePicture image={choice.picture} w={64} /><span>{nameOf(choice.picture)}</span></button>
      : <span class="hint">{choice.gets === "none" ? t("a reference; left empty, it is taken out") : words.again}</span>}
  </div>;
}

// The picker of a reference's other picture: a render, or a picture kept from assets or disk.
export function SlotPicker({ state }: { state: PictureSlots }): JSX.Element | null {
  const showBanner = useBanner();
  const keep = useKeptSources();
  const slot = state.slots.find((each) => each.node === state.picking);
  if (!slot || !state.renders) return null;
  const showError = (error: unknown) => { showBanner.error(error as Error); };
  const onPick = (id: string) => {
    const render = state.renders?.find((each) => each.id === id);
    state.pick({ id, label: render?.label || undefined, prompt: render?.prompt || undefined });
  };
  return <ImagePicker images={state.renders} title={t("choose {what}", { what: slot.label })}
    current={state.choiceOf(slot.node).picture?.id} onPick={onPick}
    onLibrary={(item) => keep.keepLibrary(item).then(state.pick).catch(showError)}
    onTake={(file) => file && keep.keepFile(file).then(state.pick).catch(showError)}
    onClose={() => state.setPicking(null)} />;
}

// The pipeline's picture slots, each with what it gets; `subject` names the picture edited.
export function PictureSlotRows({ state, subject = "render" }: { state: PictureSlots; subject?: SlotSubject }): JSX.Element | null {
  if (!state.slots.length) return null;
  const words = wordsOf(subject);
  return <div class="fedit-slots">
    <span class="field-cap">{t("pictures")}</span>
    {state.slots.map((slot) => (isReference(slot)
      ? <ReferenceRow key={slot.node} slot={slot} state={state} words={words} />
      : <div class="fedit-slot" key={slot.node}><span>{slot.label} · {slot.node}</span>
        <span class="fedit-gets">{slot.role === "edit" ? words.edited : words.gets}</span></div>))}
    <SlotPicker state={state} />
  </div>;
}

// A picture slot on the stage (a tool's, approved 2026-12-19, D22): the picture with what it is
// and the node it goes into under it.
export function SlotFigure({ main, caption, slot, children }: { main: boolean; caption: string; slot: Slot | null; children: ComponentChildren }): JSX.Element {
  return (
    <figure class={"fedit-fig " + (main ? "fedit-fig-main" : "fedit-fig-ref")}>
      {children}
      <figcaption>{caption}{slot && <><br /><span class="mono">{slot.label} · {slot.node}</span></>}</figcaption>
    </figure>
  );
}

type RefFigureProps = { slot: Slot; at: number; state: PictureSlots; words: SubjectWords; picture: () => JSX.Element };

// A reference on the stage: the empty slot, the picture again, or the other picture (a click
// chooses another), and under it the switch of what it gets.
function ReferenceFigure({ slot, at, state, words, picture }: RefFigureProps): JSX.Element {
  const choice = state.choiceOf(slot.node);
  const other = choice.gets === "other" && choice.picture;
  return (
    <div class="fedit-ref">
      <SlotFigure main={false} slot={slot} caption={t("picture {n} · a reference", { n: at })}>
        {other ? <button type="button" class="fedit-slot-pick" title={t("choose another picture")} onClick={() => state.setPicking(slot.node)}>
          <SourcePicture image={other} w={256} /></button>
          : choice.gets === "render" ? picture()
            : <div class="fedit-empty"><span class="hint">{t("no reference: the slot is taken out of the pipeline")}</span></div>}
      </SlotFigure>
      <Segmented label={t("what {what} gets", { what: slot.label })} value={choice.gets} options={getsOf(words)}
        onChange={(gets: Gets) => state.setGets(slot.node, gets)} />
    </div>
  );
}

type SlotStageProps = { state: PictureSlots; subject?: SlotSubject; picture: () => JSX.Element };

// The pictures the pipeline takes, standing on the stage in its order: the one worked on large
// (`picture` draws it), each reference a slot with its switch. Before a pipeline, the picture alone.
export function SlotStage({ state, subject = "render", picture }: SlotStageProps): JSX.Element {
  const words = wordsOf(subject);
  const edited = (at: number, slot: Slot | null) => (
    <SlotFigure main slot={slot} key={slot ? slot.node : "picture"}
      caption={slot && slot.role !== "edit" ? t("picture {n} · {what}", { n: at, what: words.itself }) : t("picture {n} · {what}, as edited", { n: at, what: words.itself })}>
      {picture()}</SlotFigure>
  );
  return (
    <DialogStage>
      {state.slots.length ? state.slots.map((slot, at) => (isReference(slot)
        ? <ReferenceFigure key={slot.node} slot={slot} at={at + 1} state={state} words={words} picture={picture} />
        : edited(at + 1, slot))) : edited(1, null)}
      <SlotPicker state={state} />
    </DialogStage>
  );
}
