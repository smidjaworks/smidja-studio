// "Mirrored copy…" in the set bar: the open frame set flipped into a set of its own, so a
// walk facing right gets its left-facing twin without rendering it again. The copy opens,
// with picks, cutouts and sheets of its own (POST /build/frames/mirror).

import type { JSX } from "preact";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { FormNote, FormRow, FormRows } from "../ui/form_rows.js";
import { Segmented } from "../ui/toggles.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { useAction } from "../ui/action.js";
import { IfTakenRow, SetNameRow, takenLine, useSetName } from "./replace_set.js";
import type { SetMode } from "./replace_set.js";
import { t, tn, tw, w } from "../lib/i18n.js";

type Flip = BodyOf<"mirrorFrameSet">["flip"];

// Each flip: its id, its label, and the suffix the suggested name takes.
const FLIPS: [Flip, string, string][] = [
  ["horizontal", w("left ↔ right"), "-left"],
  ["vertical", w("upside down"), "-flipped"],
];

const suffixOf = (flip: Flip): string => FLIPS.find(([id]) => id === flip)![2]; // every Flip is in FLIPS

type MirrorSheetProps = {
  set: string;
  taken: Set<string>;
  onClose: () => void;
  onDone: (result: Answer<"mirrorFrameSet">) => void;
};

// `set` is the set mirrored (the open one, or any of the game's), `taken` the names already used, `onDone(result)` the opened copy.
// A form of three rows (approved 2026-12-19, D8): flip, the new set's name, what a taken name does;
// the foot says a new set is made and the first stays.
export function MirrorSheet({ set, taken, onClose, onDone }: MirrorSheetProps): JSX.Element {
  const [flip, setFlip] = usePref<Flip>("mirror.flip", "horizontal", { valid: (f) => FLIPS.some(([id]) => id === f) });
  // A name typed by hand stays; the suggested one follows the flip.
  const setName = useSetName({ given: taken, suggest: set + suffixOf(flip) });
  const { busy, problem, run } = useAction({ inline: true });
  const { clean, sent } = setName;
  // The chips are the answer to a taken name (replace_set.tsx): nothing is asked again.
  const make = () => run(() => api.build.mirror({ name: clean, flip, mode: sent, source: set }), { onDone });
  return (
    <Dialog size="rows" label={t("mirrored copy")} locked={busy} onClose={onClose}>
      <DialogHeader title={t("mirror {set}", { set })} onClose={onClose} />
      <FormRows>
        <FormRow label={t("flip")}>
          <Segmented label={t("flip")} value={flip} onChange={(id: Flip) => setFlip(id)} options={FLIPS.map(([id, label]) => [id, tw(label)])} />
        </FormRow>
        <SetNameRow set={setName} label={t("new frame set")} title={t("the mirrored copy's name")} />
        <IfTakenRow set={setName} />
        <FormNote>{t("Every frame is flipped and keeps its render, seed, prompt and marks. The copy opens with picks, cutouts and sheets of its own; {set} is left as it is.", { set })}</FormNote>
        <DialogError error={problem} />
      </FormRows>
      <DialogFoot outcome={takenLine(setName) || t("a new set · {set} stays as it is", { set })} onCancel={onClose}
        commit={makeLabel(clean, sent)} disabled={!clean || setName.needsChoice} busy={busy} busyLabel={t("mirroring…")} onCommit={make} />
    </Dialog>
  );
}

// The yes, by what it does to the name: make it, add to it, or replace it.
function makeLabel(name: string, mode: SetMode): string {
  if (!name) return t("make it");
  return mode === "replace" ? t("replace {name}", { name }) : mode === "add" ? t("add to {name}", { name }) : t("make {name}", { name });
}

// What a host says once the mirrored copy is made.
export const mirroredLine = (result: Answer<"mirrorFrameSet">): string =>
  tn(result.frames.length, "made {name}: {n} frame mirrored from {from}", "made {name}: {n} frames mirrored from {from}", { name: result.name, from: result.source?.set ?? "" });
