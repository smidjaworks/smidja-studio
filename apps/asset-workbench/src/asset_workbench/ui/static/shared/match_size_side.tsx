// Match size's two columns (shared/match_size.tsx is the dialog): the side, where the reference
// is chosen (a picture, or the catalog character's standing height) with the anchor, the
// resample and the facts; and the main, the picture before and after (one picture) or the
// table of the pictures matched with how they are kept (several).

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { t, tn } from "../lib/i18n.js";
import { AnchorGrid } from "../ui/anchor_grid.js";
import { Facts } from "../ui/facts.js";
import { Select } from "../ui/select.js";
import { Segmented } from "../ui/toggles.js";
import { PickOneDialog, nameOf } from "./picker.js";
import { MatchFigure, MatchTable, ReferenceStrip, scaleText } from "./match_size_parts.js";
import type { Anchor, Resample } from "./match_size_parts.js";
import type { Matching } from "./match_size.js";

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

// The reference as a picture: the character's pictures, and any other from the assets.
function ByPicture({ state }: { state: Matching }): JSX.Element {
  const [choosing, setChoosing] = useState(false);
  const { character, offered, knobs, set, choose, ids } = state;
  return (
    <>
      <p class="hint">
        {character ? t("{name}'s pictures (the same character first) · or", { name: character.name })
          : t("this picture is of no catalog character · choose the reference")}{" "}
        <button type="button" class="btn text small" onClick={() => setChoosing(true)}>{t("choose from assets…")}</button>
      </p>
      {offered.length > 0 && <ReferenceStrip pictures={offered} chosen={knobs.refId} onChoose={(id) => set({ refId: id })} />}
      {/* *choose from assets…*: any still of the assets as the reference, one click */}
      {choosing && <PickOneDialog title={t("choose the reference")} places={["library"]} starredFirst={true}
        keep={(item) => (item.kind || "still") === "still" && !ids.includes(item.id)}
        onPick={(item) => { choose({ id: item.id, label: nameOf(item) }); setChoosing(false); }} onClose={() => setChoosing(false)} />}
    </>
  );
}

// The reference as the catalog character's standing height.
function ByStanding({ state }: { state: Matching }): JSX.Element {
  const { character } = state;
  if (!character) return <p class="hint">{t("this picture is of no catalog character; make it a character's portrait or reference in the catalog to match to its standing height.")}</p>;
  if (!character.standing) return <p class="hint">{t("{name} has no standing height in the catalog yet.", { name: character.name })}</p>;
  return (
    <>
      <div class="match-standing">{t("{name} · stands {n} px", { name: character.name, n: character.standing })}</div>
      <p class="hint">{t("the character's standing height from the catalog; every picture of it lands on the same number.")}</p>
    </>
  );
}

// The facts under the knobs: this picture's height, the target, the scale and the canvas.
function MatchFacts({ state, isSeveral }: { state: Matching; isSeveral: boolean }): JSX.Element {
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

type ColumnProps = { state: Matching; isSeveral: boolean };

export function MatchSide({ state, isSeveral }: ColumnProps): JSX.Element {
  const { knobs, set } = state;
  return (
    <div class="match-side">
      <div class="field-cap">{t("match to")}</div>
      <Segmented label={t("match to")} wide value={knobs.by}
        options={[["picture", t("a picture")], ["standing", t("the standing height")]]} onChange={(by) => set({ by })} />
      {knobs.by === "picture" ? <ByPicture state={state} /> : <ByStanding state={state} />}
      <div class="field-cap">{t("place")}</div>
      <AnchorGrid label={t("anchor")} value={knobs.anchor} options={anchorCells()} onChange={(anchor) => set({ anchor: anchor as Anchor })} /* the cells are Anchors */
        caption={keptWords(knobs.anchor)} />
      <Select label={t("resample")} value={knobs.resample} options={resamples()}
        onChange={(e) => set({ resample: e.currentTarget.value as Resample })} /* the options are the Resample values */ />
      <MatchFacts state={state} isSeveral={isSeveral} />
      <p class="hint">{t("The picture keeps its canvas; only the character is scaled. Room that opens is see-through, what passes the edge is cut.")}</p>
    </div>
  );
}

const keptWords = (anchor: Anchor): string => (anchor === "feet" ? t("feet kept") : anchor === "centre" ? t("centre kept") : t("top kept"));

// One picture: this one, the reference, and this one after, the box's anchor where it was.
function MatchFigures({ state }: { state: Matching }): JSX.Element {
  const { measured, reference, target, knobs, character, offered } = state;
  const one = measured!.pictures[0]; // drawn once the pictures are measured
  const scale = target && one.height ? target / one.height : null;
  const isStanding = knobs.by === "standing";
  return (
    <div class="match-figs">
      <MatchFigure height={one} caption={t("this picture · measured {n} px tall", { n: one.height })} />
      {!isStanding && reference && <MatchFigure height={reference}
        caption={t("reference · {name} · {n} px tall", { name: reference.label, n: reference.height })} />}
      {isStanding && character && target && offered.length > 0 && <MatchFigure showBox={false}
        height={{ ...one, id: offered[0].id, label: offered[0].label }}
        caption={t("{name} · the catalog's {n} px", { name: character.name, n: target })} />}
      {scale && <MatchFigure height={one} scale={scale} anchor={knobs.anchor}
        caption={t("after · {n} px tall, {kept}", { n: target || 0, kept: keptWords(knobs.anchor) })} />}
    </div>
  );
}

// Several: each picture, measured and matched, and whether they are kept as new or in place.
function MatchSeveral({ state }: { state: Matching }): JSX.Element {
  const { measured, target, knobs, set } = state;
  const pictures = measured!.pictures; // drawn once the pictures are measured
  return (
    <>
      <div class="field-cap">{tn(pictures.length, "{n} picture, matched to the reference", "{n} pictures, each matched to the reference")}</div>
      <MatchTable pictures={pictures} target={target} />
      <div class="match-keep">
        <span class="hint">{t("keep as")}</span>
        <Segmented label={t("keep as")} value={knobs.keep}
          options={[["new", t("new assets")], ["replace", t("in their place")]]} onChange={(keep) => set({ keep })} />
      </div>
    </>
  );
}

export function MatchMain({ state, isSeveral }: ColumnProps): JSX.Element {
  return <div class="match-main">{isSeveral ? <MatchSeveral state={state} /> : <MatchFigures state={state} />}</div>;
}
