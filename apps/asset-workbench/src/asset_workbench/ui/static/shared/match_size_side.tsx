// Match size's two panes (shared/match_size.tsx is the dialog; a tool, approved 2026-12-19, D21):
// the left, what you look at: this picture and the one it is matched to on a stage, the reference
// a slot holding "choose from assets…" until it is filled (one picture), or the table of the
// pictures matched under the reference (several); the right, a 320 column of what is decided:
// what it is matched to, the place that stays, the resample, the facts.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { t, tn } from "../lib/i18n.js";
import { AnchorGrid } from "../ui/anchor_grid.js";
import { Facts } from "../ui/facts.js";
import { Select } from "../ui/select.js";
import { Segmented } from "../ui/toggles.js";
import { DialogStage, PaneBar, PaneScroll } from "../ui/two_pane.js";
import { PickOneDialog, nameOf } from "./picker.js";
import { MatchFigure, MatchTable, ReferenceStrip, scaleText } from "./match_size_parts.js";
import type { Anchor, Resample } from "./match_size_parts.js";
import type { Matching } from "./match_size.js";

const STAGE = 292; // px: the longest side a picture stands at on the stage

// Where the box stays put, as AnchorGrid's cells: the top-centre, the centre, the bottom-centre.
const anchorCells = (): Record<number, { value: Anchor; label: string }> => ({
  1: { value: "top", label: t("top") },
  4: { value: "centre", label: t("centre") },
  7: { value: "feet", label: t("feet") },
});
const resamples = (): Choice[] => [
  { value: "nearest", label: t("nearest (pixel art)") },
  { value: "smooth", label: t("smooth (Lanczos)") },
];
const keptWords = (anchor: Anchor): string => (anchor === "feet" ? t("feet kept") : anchor === "centre" ? t("centre kept") : t("top kept"));

// "choose from assets…": any still of the assets as the reference, one click.
function useChooser(state: Matching) {
  const [isChoosing, setChoosing] = useState(false);
  const { ids, choose } = state;
  const picker = isChoosing && <PickOneDialog title={t("choose the reference")} places={["library"]} starredFirst={true}
    keep={(item) => (item.kind || "still") === "still" && !ids.includes(item.id)}
    onPick={(item) => { choose({ id: item.id, label: nameOf(item) }); setChoosing(false); }} onClose={() => setChoosing(false)} />;
  return { open: () => setChoosing(true), picker };
}

// The reference on the stage: the picture with its line and "choose another…", or the empty slot.
function ReferenceSlot({ state, onChoose, side = STAGE }: { state: Matching; onChoose: () => void; side?: number }): JSX.Element {
  const { reference, character } = state;
  if (reference) {
    return <MatchFigure height={reference} side={side}
      caption={t("the reference · {name} · {n} px tall", { name: reference.label, n: reference.height })}>
      <button type="button" class="btn text small" onClick={onChoose}>{t("choose another…")}</button>
    </MatchFigure>;
  }
  return (
    <figure class="match-fig">
      <div class="match-slot" style={`width:${side}px;height:${side}px`}>
        <span class="hint">{character ? t("choose the picture its character is matched to")
          : t("this picture is of no catalog character, so the reference is chosen by hand")}</span>
        <button type="button" class="btn tonal" onClick={onChoose}>{t("choose from assets…")}</button>
      </div>
      <figcaption>{t("the reference")}</figcaption>
    </figure>
  );
}

// The catalog character's standing height beside this picture, drawn on this picture's canvas.
function StandingFigure({ state }: { state: Matching }): JSX.Element {
  const { character, target, offered, measured } = state;
  if (!character) return <p class="hint match-stage-words">{t("this picture is of no catalog character; make it a character's portrait or reference in the catalog to match to its standing height.")}</p>;
  if (!target) return <p class="hint match-stage-words">{t("{name} has no standing height in the catalog yet.", { name: character.name })}</p>;
  const one = measured!.pictures[0]; // drawn once the pictures are measured
  // The character's first other picture stands for it; with none, this picture itself does.
  const shown = offered.length ? { ...one, id: offered[0].id, label: offered[0].label } : one;
  return <MatchFigure showBox={false} side={STAGE} height={shown}
    caption={t("{name} · stands {n} px", { name: character.name, n: target })} />;
}

// One picture: this one and the reference on the stage, the character's other pictures under it.
function MatchStage({ state }: { state: Matching }): JSX.Element {
  const { measured, target, knobs, character, offered, set } = state;
  const chooser = useChooser(state);
  const one = measured!.pictures[0]; // drawn once the pictures are measured
  const caption = target && one.height && target !== one.height
    ? t("this picture · {n} px tall, becomes {m} px", { n: one.height, m: target })
    : t("this picture · measured {n} px tall", { n: one.height });
  return (
    <>
      <PaneBar><span class="field-cap">{t("this picture and the one it is matched to")}</span><span class="grow"></span>
        <span class="hint">{t("the line is the top of the character")}</span></PaneBar>
      <DialogStage>
        <MatchFigure height={one} side={STAGE} caption={caption} />
        {knobs.by === "standing" ? <StandingFigure state={state} /> : <ReferenceSlot state={state} onChoose={chooser.open} />}
      </DialogStage>
      {knobs.by === "picture" && character && offered.length > 1 && <div class="match-strip">
        <span class="field-cap">{t("{name}'s pictures", { name: character.name })}</span>
        <ReferenceStrip pictures={offered} chosen={knobs.refId} onChoose={(id) => set({ refId: id })} />
      </div>}
      {chooser.picker}
    </>
  );
}

// Several: the reference over the table of the pictures, each measured and matched.
function MatchSeveral({ state }: { state: Matching }): JSX.Element {
  const { measured, target, knobs } = state;
  const chooser = useChooser(state);
  const pictures = measured!.pictures; // drawn once the pictures are measured
  return (
    <>
      {knobs.by === "picture" && <div class="match-several-ref"><ReferenceSlot state={state} side={180} onChoose={chooser.open} /></div>}
      <PaneBar><span class="field-cap">{tn(pictures.length, "{n} picture, matched to the reference", "{n} pictures, each matched to the reference")}</span></PaneBar>
      <PaneScroll><MatchTable pictures={pictures} target={target} /></PaneScroll>
      {chooser.picker}
    </>
  );
}

type PaneProps = { state: Matching; isSeveral: boolean };

export function MatchMain({ state, isSeveral }: PaneProps): JSX.Element {
  return isSeveral ? <MatchSeveral state={state} /> : <MatchStage state={state} />;
}

// The facts under the knobs: this picture's height, the target, the scale and the canvas.
function MatchFacts({ state, isSeveral }: PaneProps): JSX.Element {
  const { target, knobs, measured } = state;
  const tall = (n: number | null) => (n ? t("{n} px tall", { n }) : null);
  const targetTerm = knobs.by === "standing" ? t("target") : t("reference");
  if (isSeveral) return <Facts items={[[targetTerm, tall(target), { mono: true }], [t("canvas"), t("each its own"), { mono: true }]]} />;
  const one = measured!.pictures[0]; // the side is drawn once the pictures are measured
  return (
    <Facts items={[
      [t("this one"), one.height ? tall(one.height) : t("nothing to measure"), { mono: true }],
      [targetTerm, tall(target), { mono: true }],
      [t("scale"), target && one.height ? scaleText(one.height, target) : null, { mono: true }],
      [t("canvas"), t("{size} · kept", { size: `${one.canvas_width}×${one.canvas_height}` }), { mono: true }],
    ]} />
  );
}

// A word over its control, in the column.
function Field({ label, children }: { label: string; children: ComponentChildren }): JSX.Element {
  return <div class="field-col"><div class="field-cap">{label}</div>{children}</div>;
}

export function MatchSide({ state, isSeveral }: PaneProps): JSX.Element {
  const { knobs, set } = state;
  return (
    <>
      <Field label={t("match to")}><Segmented label={t("match to")} wide value={knobs.by}
        options={[["picture", t("a picture")], ["standing", t("the standing height")]]} onChange={(by) => set({ by })} /></Field>
      <Field label={t("place")}><AnchorGrid label={t("anchor")} value={knobs.anchor} options={anchorCells()} onChange={(anchor) => set({ anchor })}
        caption={keptWords(knobs.anchor)} /></Field>
      <Select label={t("resample")} value={knobs.resample} options={resamples()}
        onChange={(e) => set({ resample: e.currentTarget.value as Resample })} /* the options are the Resample values */ />
      {isSeveral && <Field label={t("keep as")}><Segmented label={t("keep as")} wide value={knobs.keep}
        options={[["new", t("new assets")], ["replace", t("in their place")]]} onChange={(keep) => set({ keep })} /></Field>}
      <MatchFacts state={state} isSeveral={isSeveral} />
      <p class="hint match-note">{t("The picture keeps its canvas; only the character is scaled. Room that opens is see-through, what passes the edge is cut.")}</p>
    </>
  );
}
