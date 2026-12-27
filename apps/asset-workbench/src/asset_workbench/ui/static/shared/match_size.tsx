// Match size (TODO canvas 2026-11-18-b, S1 S2 S4): a picture whose character got bigger (a video
// that zoomed in) scaled so its character is as tall as a reference's, on the canvas it had,
// standing where it stood. The reference is another picture (the strip offers the pictures of
// the catalog character it is of; *choose from assets…* any other) or that character's standing
// height. The measuring is the server's (`POST /assets/picture/measure`, sprite_workbench.size);
// the pictures here are drawn from it, moved with CSS.
//
// One picture (the edit page of one picture, S1): *match size* hands the choice back
// (`onChoose`) and the page lays it on as the picture is kept. Several (the assets' selection,
// S2): the dialog matches them itself (`POST /assets/picture/match`), as new assets or in their
// place, and says what it made (`onMatched`).
//
// A tool (approved 2026-12-19, D21): this picture and the reference on a stage on the left, the
// reference a slot holding "choose from assets…" until it is filled; what it is matched to, the
// place that stays, the resample and the facts in the column on the right.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { errorText, t, tn } from "../lib/i18n.js";
import { useAction } from "../ui/action.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { DialogError } from "../ui/dialog_error.js";
import { CouldNotLoad, Loading } from "../ui/empty.js";
import { TwoPane } from "../ui/two_pane.js";
import { MatchMain, MatchSide } from "./match_size_side.js";
import type { Anchor, Resample } from "./match_size_parts.js";

type By = "picture" | "standing";
type Keep = "new" | "replace";
type Measured = Answer<"measurePictures">;
type Height = Schema<"PictureHeight">;

// What the edit page of one picture lays on as it keeps it, and the words its chip says.
export type MatchChoice = { target: number; anchor: Anchor; resample: Resample; said: string };

type MatchKnobs = { by: By; refId: string | null; anchor: Anchor; resample: Resample; keep: Keep };
export type Offered = { id: string; label: string };

const OFFERED = 12; // the most of the character's pictures the strip offers

// The pictures of the catalog character offered as the reference (none of those being matched),
// and one chosen from the assets put first; the first is chosen while nothing is.
function useOffered(character: Measured["character"] | null, ids: string[], knobs: MatchKnobs, set: (patch: Partial<MatchKnobs>) => void) {
  const [picked, setPicked] = useState<Offered | null>(null);
  const [found] = useAnswer(() => (character ? api.assets.search(`character:${character.id} kind:still`, { limit: OFFERED + ids.length }) : null),
    [character ? character.id : null], { empty: null });
  const own = (found ? found.entries : []).filter((entry) => !ids.includes(entry.id)).slice(0, OFFERED)
    .map((entry) => ({ id: entry.id, label: entry.label || entry.id }));
  const offered = picked && !own.some((one) => one.id === picked.id) ? [picked, ...own] : own;
  useEffect(() => { if (!knobs.refId && offered.length) set({ refId: offered[0].id }); }, [offered.length]);
  const choose = (one: Offered) => { setPicked(one); set({ refId: one.id }); };
  return { offered, choose };
}

// The reference's own measure, once it has answered for the reference chosen now, and why a
// chosen reference could not be measured.
function useReference(refId: string | null): { reference: Height | null; refused: string } {
  const asked = useAnswer(() => (refId ? api.assets.measure([refId]) : null), [refId], { empty: null });
  const found = asked.answer ? asked.answer.pictures[0] : null;
  const why = asked.error ?? found?.error;
  const refused = refId && why ? t("the reference could not be measured: {why}", { why: errorText(why) }) : "";
  return { reference: found && found.id === refId ? found : null, refused };
}

// The pictures measured, the knobs, the reference and the height it all comes to.
function useMatch(ids: string[]) {
  const [knobs, setKnobs] = useState<MatchKnobs>({ by: "picture", refId: null, anchor: "feet", resample: "nearest", keep: "new" });
  const set = (patch: Partial<MatchKnobs>) => setKnobs((now: MatchKnobs) => ({ ...now, ...patch }));
  const asked = useAnswer<Measured>(() => api.assets.measure(ids), [ids.join(",")]);
  const measured = asked.answer;
  const { reference, refused } = useReference(knobs.refId);
  const character = measured ? measured.character : null;
  const { offered, choose } = useOffered(character, ids, knobs, set);
  const target = knobs.by === "standing" ? (character && character.standing) || null : reference ? reference.height || null : null;
  // The first picture no character was found in, said before the match would refuse it.
  const unfound = errorText(measured?.pictures.find((p) => p.error)?.error);
  const changing = measured ? measured.pictures.filter((p) => p.height > 0 && target && p.height !== target).length : 0;
  return { ids, knobs, set, measured, unread: measured ? null : asked.error, reread: asked.reload,
    reference, refused, unfound, character, target, changing, offered, choose };
}

export type Matching = ReturnType<typeof useMatch>;

type MatchSizeProps = {
  ids: string[];
  onClose: () => void;
  // One picture: the choice handed back to lay on as it is kept.
  onChoose?: (choice: MatchChoice) => void;
  // Several: what the match made, once it is made.
  onMatched?: (answer: Answer<"matchPictures">) => void;
};

// The words the footer and the edit page's chip say of a choice.
function saidOf(state: Matching): string {
  const { knobs, character, target } = state;
  return knobs.by === "standing" && character
    ? t("matched to {name}'s standing {n} px as it is kept", { name: character.name, n: target || 0 })
    : t("matched to the reference's {n} px as it is kept", { n: target || 0 });
}

export function MatchSizeDialog({ ids, onClose, onChoose, onMatched }: MatchSizeProps): JSX.Element {
  const state = useMatch(ids);
  const action = useAction({ inline: true });
  const isSeveral = !onChoose;
  const { measured, target, knobs, changing } = state;
  const confirm = () => action.run(async () => {
    if (!target) return;
    if (onChoose) { onChoose({ target, anchor: knobs.anchor, resample: knobs.resample, said: saidOf(state) }); onClose(); return; }
    const answer = await api.assets.match({ library_ids: ids, target, anchor: knobs.anchor, resample: knobs.resample, keep: knobs.keep });
    if (onMatched) onMatched(answer);
    onClose();
  });
  const title = isSeveral ? t("match size to one picture") : t("match size to another picture");
  const heading = isSeveral ? tn(ids.length, "match {n} picture to one picture", "match {n} pictures to one picture")
    : measured ? t("match {name} to another picture", { name: measured.pictures[0].label }) : title;
  return (
    <Dialog label={title} size="tool" locked={action.busy} onClose={onClose} className="match-dialog">
      <DialogHeader onClose={onClose} title={heading} />
      {measured
        ? <TwoPane main={<MatchMain state={state} isSeveral={isSeveral} />}
          side={<><MatchSide state={state} isSeveral={isSeveral} /><DialogError error={action.problem || state.unfound || state.refused} /></>} />
        : <div class="dialog-body"><Unmeasured state={state} /></div>}
      <DialogFoot outcome={footerText(state, isSeveral)} onCancel={onClose} onCommit={confirm}
        commit={isSeveral ? severalLabel(changing, knobs.keep) : t("match size")}
        disabled={!target || !changing} busy={action.busy} />
    </Dialog>
  );
}

// While the pictures are measured; a failed measure says why, with a retry.
function Unmeasured({ state }: { state: Matching }): JSX.Element {
  if (state.unread) return <CouldNotLoad inline title={t("could not measure the pictures")} error={state.unread} onRetry={state.reread} />;
  return <Loading inline>{t("measuring the character…")}</Loading>;
}

function severalLabel(changing: number, keep: Keep): string {
  return keep === "new"
    ? tn(changing, "match {n} picture · new asset", "match {n} pictures · new assets")
    : tn(changing, "match {n} picture · in its place", "match {n} pictures · in their place");
}

function footerText(state: Matching, isSeveral: boolean): string {
  if (isSeveral) return t("each picture keeps its canvas; its character is scaled to the reference's height.");
  return state.knobs.by === "standing"
    ? t("its character becomes as tall as the catalog says when the picture is saved")
    : t("its character becomes as tall as the reference's when the picture is saved");
}
