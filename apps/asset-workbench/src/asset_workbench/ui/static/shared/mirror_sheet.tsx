// "Mirrored copy…" in the set bar: the open frame set flipped into a set of its own, so a
// walk facing right gets its left-facing twin without rendering it again. The copy opens,
// with picks, cutouts and sheets of its own (POST /build/frames/mirror).

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { Segmented } from "../ui/toggles.js";
import { Captioned, TextField } from "../ui/fields.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { useAction } from "../ui/action.js";
import { IfTaken, modeFor } from "./replace_set.js";
import type { SetMode } from "./replace_set.js";
import { t, tw, w } from "../lib/i18n.js";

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

// The copy's flip and name: a name typed by hand stays; the suggested one follows the flip.
function useMirrorName(set: string) {
  const [flip, setFlip] = usePref<Flip>("mirror.flip", "horizontal", { valid: (f) => FLIPS.some(([id]) => id === f) });
  const [name, setName] = useState(() => set + suffixOf(flip));
  const [isEdited, setEdited] = useState(false);
  const choose = (id: Flip) => {
    setFlip(id);
    if (!isEdited) setName(`${set}${suffixOf(id)}`);
  };
  const type = (typed: string) => { setName(typed); setEdited(true); };
  return { flip, name, choose, type };
}

// `set` is the set mirrored (the open one, or any of the game's), `taken` the names already used, `onDone(result)` the opened copy.
export function MirrorSheet({ set, taken, onClose, onDone }: MirrorSheetProps): JSX.Element {
  const { flip, name, choose, type } = useMirrorName(set);
  const [mode, setMode] = useState<SetMode>("new");
  const { busy, problem, run } = useAction({ inline: true });
  const clean = name.trim();
  const isClash = taken.has(clean);
  // The chips are the answer to a taken name (replace_set.tsx): nothing is asked again.
  const make = () => run(() => api.build.mirror({ name: clean, flip, mode: modeFor(isClash, mode), source: set }), { onDone });

  return (
    <Dialog label={t("mirrored copy")} locked={busy} onClose={onClose}>
      <DialogHeader title={t("a mirrored copy of {set}", { set })} onClose={onClose} />
      <div class="dialog-body mirror-body">
        <Segmented label={t("flip")} value={flip} onChange={(id: Flip) => choose(id)}
          options={FLIPS.map(([id, label]) => [id, tw(label)])} />
        <Captioned label={t("new frame set")}>
          <TextField bare label={t("new frame set")} title={t("the mirrored copy's name")} value={name}
            onInput={(e) => type(e.currentTarget.value)} /></Captioned>
        <IfTaken name={clean} isTaken={isClash} mode={mode} onMode={setMode} />
        <p class="hint">{t("Every frame is flipped and keeps its render, seed, prompt and marks. The copy opens with picks, cutouts and sheets of its own; {set} is left as it is.", { set })}</p>
        <DialogError error={problem} />
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={busy || !clean || (isClash && mode === "new")}
          title={isClash && mode === "new" ? t("that name is taken: pick add or replace, or another name") : ""}
          onClick={make}>{busy ? t("mirroring…") : makeLabel(clean, modeFor(isClash, mode))}</button>
      </div>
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
  t("made {name}: {n} frames mirrored from {from}", { name: result.name, n: result.frames.length, from: result.source?.set ?? "" });
