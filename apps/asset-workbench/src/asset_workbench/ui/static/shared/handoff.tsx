// "Build sprites": the hand-off from the make half to the build half. The
// renders chosen in the gallery are copied into a frame set (the renders
// themselves are never touched), and the build page opens on it. The dialog is
// D9 (approved 2026-12-19), a tool in two panes: the frames as they will arrive
// are the pickers' grid on the left, with its S M L switch, scrolling there; the
// name, a taken name's answer, the order, the match check and where to land are
// the column on the right. "Check they match" asks the describe pipeline whether
// the renders show the same character (handoff_match.tsx), every frame, in batches
// of 32 with the foot saying which, on the game's default describe pipeline; the frames that differ
// are marked where they stand, and "differ" beside the count shows only them, each
// with why and "leave out". The order and the notes are handoff_model.ts's.

import type { JSX } from "preact";
import { OptionCards } from "../ui/options.js";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { PaneBar, PaneScroll, TwoPane } from "../ui/two_pane.js";
import { Segmented } from "../ui/toggles.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { ChipGroup } from "../ui/chip.js";
import { renderRef, Thumb } from "./thumb.js";
import { ImageTile } from "./imagetile.js";
import { TileSize, tileClass, useTileSize } from "./tilesize.js";
import { useAction } from "../ui/action.js";
import { pad } from "../lib/format.js";
import { Captioned } from "../ui/fields.js";
import { MatchField, checkingLine, useMatchCheck } from "./handoff_match.js";
import type { OddRender } from "./handoff_match.js";
import { ORDERS, THEN, ordered, sizeNote } from "./handoff_model.js";
import type { HandoffImage } from "./handoff_model.js";
import { IfTaken, SetNameField, freeName, takenLine, useSetName } from "./replace_set.js";
import { t, tn, tw, w } from "../lib/i18n.js";

// What the sheet holds: the name, the order, what is left out, where it lands, and the build.
function useBuildSheet(images: ReadonlyArray<HandoffImage>, onBuilt: BuildSheetProps["onBuilt"]) {
  const setName = useSetName({ suggest: (taken) => freeName("frames", taken) });
  const [order, setOrder] = usePref("handoff.order", "prompt", { valid: (id: unknown) => ORDERS.some((one) => one.id === id) });
  const [then, setThen] = usePref("handoff.then", "pick", { valid: (id: unknown) => THEN.some((one) => one.id === id) });
  const { busy, problem, run } = useAction({ inline: true });
  // Renders the check found odd and the person chose to leave out of the set.
  const [leftOut, setLeftOut] = useState<Set<string>>(() => new Set());
  const staying = images.filter((image) => !leftOut.has(image.id));
  const match = useMatchCheck(staying.map((image) => image.id));
  const frames = ordered(staying, order);
  const cleanName = setName.clean;
  // Always a new set to begin with; the chips are the answer to a taken name (replace_set.tsx).
  const submit = () =>
    run(() => api.build.make({ render_ids: frames.map((frame) => frame.id), name: cleanName, order: order as "prompt", mode: setName.sent }),
      { onDone: (result) => onBuilt(result, then) });
  return {
    setName, order, setOrder, then, setThen, busy, problem, leftOut, setLeftOut, match, frames,
    cleanName, submit, isBlocked: !cleanName || setName.needsChoice || frames.length === 0,
  };
}

type Sheet = ReturnType<typeof useBuildSheet>;

// The order's words beside the count.
const ORDER_WORDS: Record<string, string> = {
  prompt: w("in prompt order"), seed: w("lowest seed first"), given: w("as selected in assets"),
};
// A choice's words and how many it holds.
const counted = (words: string, n: number): JSX.Element => <>{words} <span class="mono">{n}</span></>;

type FrameTileProps = { image: HandoffImage; index: number; odd: OddRender | null; isWhy: boolean; onLeaveOut: () => void };

// One frame as it will arrive: its number and seed; one that differs is marked in place, and under
// the "differ" filter it says why and can be left out.
function FrameTile({ image, index, odd, isWhy, onLeaveOut }: FrameTileProps): JSX.Element {
  return (
    <ImageTile pick thumb={<Thumb item={renderRef(image.id)} w={320} alt={image.prompt || ""} />} title={image.prompt || undefined}
      caption={<><span class="mono">{pad(index, 3)}</span> · {t("seed {seed}", { seed: image.seed ?? "" })}</>}
      badge={odd && <span class="lk-differs" title={odd.reason}>{t("differs")}</span>}
      foot={odd && isWhy && <>
        <span class="lk-reason">{odd.reason || t("the model did not say why")}</span>
        <button type="button" class="btn tonal small" onClick={onLeaveOut}>{t("leave out")}</button>
      </>} />
  );
}

// The left pane: the count and the order, "all · differ" once a check found some, the size; the grid.
function FramesPane({ sheet }: { sheet: Sheet }): JSX.Element {
  const { frames, match, leftOut, setLeftOut, order } = sheet;
  const [size, setSize] = useTileSize("handoff", "global");
  const [isOnlyOdd, setOnlyOdd] = useState(false);
  const odd = frames.filter((image) => match.checked(image.id) && match.oddOf(image.id));
  const isWhy = isOnlyOdd && odd.length > 0;
  const shown = isWhy ? odd : frames;
  return (
    <>
      <PaneBar>
        <span class="field-cap">{tn(frames.length, "arrives as {n} frame", "arrives as {n} frames")}</span>
        <span class="hint">{tw(ORDER_WORDS[order] || ORDER_WORDS.prompt)}</span>
        {odd.length > 0 && <Segmented label={t("which frames")} value={isWhy} onChange={setOnlyOdd}
          options={[[false, counted(t("all"), frames.length)], [true, counted(t("differ"), odd.length)]]} />}
        {leftOut.size > 0 && <span class="hint lk-out">{t("{n} left out", { n: leftOut.size })} ·
          {" "}<button type="button" class="btn text small" onClick={() => setLeftOut(new Set())}>{t("put back")}</button></span>}
        <span class="grow"></span>
        <TileSize value={size} onChange={setSize} />
      </PaneBar>
      <PaneScroll><div class={"pkr handoff-grid " + tileClass(size)}><div class="pkr-grid">
        {shown.map((image) => <FrameTile key={image.id} image={image} index={frames.indexOf(image)} odd={match.checked(image.id) ? match.oddOf(image.id) : null}
          isWhy={isWhy} onLeaveOut={() => setLeftOut((now) => new Set([...now, image.id]))} />)}
      </div></div></PaneScroll>
    </>
  );
}

// The right column, in the order it is decided: name, a taken name, order, the check, then open.
function HandoffSide({ sheet, note }: { sheet: Sheet; note: string }): JSX.Element {
  const { then, setThen, setName, cleanName, order, setOrder } = sheet;
  return (
    <>
      <SetNameField set={setName} label={t("frame set name")} maxLength={64} />
      <IfTaken name={cleanName} isTaken={setName.isTaken} mode={setName.mode} onMode={setName.setMode} />
      <Captioned label={t("order")}>
        <ChipGroup className="handoff-choices" label={t("order")} value={order} onChange={setOrder}
          options={ORDERS.map((one) => ({ value: one.id, label: tw(one.label), title: tw(one.hint) }))} />
      </Captioned>
      <MatchField match={sheet.match}
        hint={t("the describe pipeline reads each image and says whether they show the same character")} />
      <Captioned label={t("then open")}>
        <OptionCards label={t("then open")} options={THEN.map((one) => ({ id: one.id, title: tw(one.title), body: tw(one.body) }))} value={then} onChange={setThen} />
      </Captioned>
      {note && <div class="handoff-note"><b>{t("note")}</b> {note}</div>}
      <DialogError error={sheet.problem} />
    </>
  );
}

// The foot's sentence: where the frames go, and that the renders stay; while the check runs, its progress.
function outcomeOf({ setName, frames, match }: Sheet): string {
  if (match.running) return checkingLine(match);
  if (setName.needsChoice) return takenLine(setName);
  const n = frames.length;
  const where = setName.sent === "add" ? tn(n, "{n} frame added to {name}", "{n} frames added to {name}", { name: setName.clean })
    : setName.sent === "replace" ? tn(n, "{n} frame in place of {name}", "{n} frames in place of {name}", { name: setName.clean })
      : tn(n, "{n} frame in a new set", "{n} frames in a new set");
  return where + " · " + t("the renders stay where they are");
}

type BuildSheetProps = {
  images: ReadonlyArray<HandoffImage>;
  onClose: () => void;
  onBuilt: (result: Answer<"buildFrameSet">, then: string) => void;
};

export function BuildSheet({ images, onClose, onBuilt }: BuildSheetProps): JSX.Element {
  const sheet = useBuildSheet(images, onBuilt);
  return (
    <Dialog size="tool" label={t("build sprites")} locked={sheet.busy} onClose={onClose}>
      <DialogHeader title={tn(sheet.frames.length, "build sprites from {n} image", "build sprites from {n} images")} onClose={onClose} />
      <TwoPane label={t("the frames")} main={<FramesPane sheet={sheet} />} side={<HandoffSide sheet={sheet} note={sizeNote(images)} />} />
      <DialogFoot outcome={outcomeOf(sheet)} onCancel={onClose} commit={t("build the set")} busy={sheet.busy} busyLabel={t("building…")}
        disabled={sheet.isBlocked} onCommit={sheet.submit} />
    </Dialog>
  );
}
