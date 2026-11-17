// "Mirrored copy…" in the set bar: the open frame set flipped into a set of its own, so a
// walk facing right gets its left-facing twin without rendering it again. The copy opens,
// with picks, cutouts and sheets of its own (POST /build/frames/mirror).

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { Segmented, Switch } from "../ui/toggles.js";
import { Captioned, TextField } from "../ui/fields.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { useAction } from "../ui/action.js";
import { useReplaceAsk } from "./replace_set.js";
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
  const [replace, setReplace] = useState(false);
  const { busy, problem, run } = useAction({ inline: true });
  const isClash = taken.has(name.trim());
  const mirror = () => run(() => api.build.mirror({ name: name.trim(), flip, mode: isClash && replace ? "replace" : "new", source: set }), { onDone });
  // Replacing a set drops its picks, cutouts and hand work: asked first (replace_set.tsx).
  const replaceAsk = useReplaceAsk();
  const make = () => (isClash && replace ? replaceAsk.ask(name.trim(), mirror) : mirror());

  return (
    <><Dialog label={t("mirrored copy")} locked={busy} onClose={onClose}>
      <DialogHeader title={t("a mirrored copy of {set}", { set })} onClose={onClose} />
      <div class="dialog-body mirror-body">
        <Segmented label={t("flip")} value={flip} onChange={(id: Flip) => choose(id)}
          options={FLIPS.map(([id, label]) => [id, tw(label)])} />
        <Captioned label={t("new frame set")}>
          <TextField bare label={t("new frame set")} title={t("the mirrored copy's name")} value={name}
            onInput={(e) => type(e.currentTarget.value)} /></Captioned>
        {isClash && <Switch label={t("replace the set called {name}", { name: name.trim() })}
          title={t("the old set stays until the new one is complete")}
          checked={replace} onChange={(e) => setReplace((e.currentTarget as HTMLInputElement).checked)} />}
        <p class="hint">{t("Every frame is flipped and keeps its render, seed, prompt and marks. The copy opens with picks, cutouts and sheets of its own; {set} is left as it is.", { set })}</p>
        <DialogError error={problem} />
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={busy || !name.trim() || (isClash && !replace)}
          title={isClash && !replace ? t("that name is taken; pick another or replace it") : ""}
          onClick={make}>{busy ? t("mirroring…") : name.trim() ? t("make {name}", { name: name.trim() }) : t("make it")}</button>
      </div>
    </Dialog>{replaceAsk.dialog}</>
  );
}

// What a host says once the mirrored copy is made.
export const mirroredLine = (result: Answer<"mirrorFrameSet">): string =>
  t("made {name}: {n} frames mirrored from {from}", { name: result.name, n: result.frames.length, from: result.source?.set ?? "" });
