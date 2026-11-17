// "Build sprites": the hand-off from the make half to the build half. The
// renders chosen in the gallery are copied into a frame set (the renders
// themselves are never touched), and the build page opens on it. This sheet
// names the set, orders its frames, says what will arrive, and chooses where
// to land. "Check they match" asks the describe pipeline whether the renders show
// the same character, and an odd one can be left out before it becomes a frame
// (handoff_match.tsx); the order and the notes are handoff_model.ts's.

import type { JSX } from "preact";
import { OptionCards } from "../ui/options.js";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { useBanner } from "../ui/banner.js";
import { DescribePipelineSelect } from "./describe_pick.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { ChipGroup } from "../ui/chip.js";
import { renderRef } from "./thumb.js";
import { Thumb } from "./thumb.js";
import { useAction } from "../ui/action.js";
import { pad } from "../lib/format.js";
import { TextField } from "../ui/fields.js";
import { IconCheck } from "../ui/icons.js";
import { StarButton } from "./star_button.js";
import { MatchSummary, useMatchCheck } from "./handoff_match.js";
import type { MatchCheck, OddRender } from "./handoff_match.js";
import { MODES, ORDERS, THEN, freeName, ordered, sizeNote } from "./handoff_model.js";
import type { HandoffImage } from "./handoff_model.js";
import { useReplaceAsk } from "./replace_set.js";
import { t, tn, tw, tx } from "../lib/i18n.js";

export { CHECK_MIN, MatchSummary, useMatchCheck } from "./handoff_match.js";
export { ordered, sizeNote } from "./handoff_model.js";

// The names of the frame sets there are (null until read), and the one typed, a free one to start.
function useSetName() {
  const showBanner = useBanner();
  const [sets, setSets] = useState<Set<string> | null>(null);
  const [name, setName] = useState("");
  useEffect(() => {
    api.build
      .sets()
      .then((answer) => {
        const names = new Set(answer.sets.map((set) => set.name));
        setSets(names);
        setName((current) => current || freeName(names));
      })
      .catch((error: Error) => { setSets(new Set()); setName("frames"); showBanner.error(error); });
  }, []);
  return { sets, name, setName };
}

// What the sheet holds: the name, the order, what is left out, where it lands, and the build.
function useBuildSheet(images: ReadonlyArray<HandoffImage>, onBuilt: BuildSheetProps["onBuilt"]) {
  const { sets, name, setName } = useSetName();
  const [order, setOrder] = usePref("handoff.order", "prompt", { valid: (id: unknown) => ORDERS.some((one) => one.id === id) });
  // Always a new set to begin with: adding to or replacing one is chosen each time.
  const [mode, setMode] = useState("new");
  const [then, setThen] = usePref("handoff.then", "pick", { valid: (id: unknown) => THEN.some((one) => one.id === id) });
  const { busy, problem, run } = useAction({ inline: true });
  // Renders the check found odd and the person chose to leave out of the set.
  const [leftOut, setLeftOut] = useState<Set<string>>(() => new Set());
  const staying = images.filter((image) => !leftOut.has(image.id));
  const match = useMatchCheck(staying.map((image) => image.id));
  const frames = ordered(staying, order);
  const cleanName = name.trim();
  const isTaken = sets !== null && sets.has(cleanName);
  const build = () =>
    run(() => api.build.make({ render_ids: frames.map((frame) => frame.id), name: cleanName, order: order as "prompt", mode: mode as "new" }),
      { onDone: (result) => onBuilt(result, then) });
  // Replacing a set drops its picks, cutouts and hand work: asked first (replace_set.tsx).
  const replaceAsk = useReplaceAsk();
  const submit = () => (mode === "replace" && isTaken ? replaceAsk.ask(cleanName, build) : build());
  return {
    sets, name, setName, order, setOrder, mode, setMode, then, setThen, busy, problem, leftOut, setLeftOut, match, frames,
    cleanName, isTaken, submit, replaceAsk, isBlocked: busy || !cleanName || (isTaken && mode === "new") || frames.length === 0,
  };
}

type Sheet = ReturnType<typeof useBuildSheet>;

type VerdictProps = { odd: OddRender | null; onLeaveOut: () => void };

// One frame's verdict: the same character as the rest, or what differs and a way to leave it out.
function Verdict({ odd, onLeaveOut }: VerdictProps): JSX.Element {
  if (!odd) return <span class="lk-same"><IconCheck size="xs" /> {t("same")}</span>;
  return (
    <span class="lk-differs-wrap">
      <span class="lk-differs" title={odd.reason}>{t("differs")}</span>
      <span class="lk-reason" title={odd.reason}>{odd.reason || t("the model did not say why")}</span>
      <button type="button" class="btn text small" onClick={onLeaveOut}>{t("leave out")}</button>
    </span>
  );
}

// "Do they match": the check's button, its pipeline, its progress, and what it found.
function MatchField({ match }: { match: MatchCheck }): JSX.Element {
  return (
    <div class="handoff-field lk-check" role="region" aria-label={t("do they match")}>
      <span class="field-cap">{t("do they match")}</span>
      <div class="handoff-choices">
        <button type="button" class="btn tonal small" disabled={match.running || !!match.why} title={match.why}
          onClick={match.run}>{match.result ? t("check again") : t("check they match")}</button>
        <DescribePipelineSelect pick={match.pick} disabled={match.running} />
        {match.running && <><span class="hint">{match.progress || t("describing the images…")}</span>
          <button type="button" class="btn text small" onClick={match.stop}>{t("stop")}</button></>}
        {!match.running && !match.result && <span class="hint">{match.why ||
          t("the describe pipeline reads each image and says whether they show the same character")}</span>}
      </div>
      {match.result && !match.running && <MatchSummary result={match.result} />}
    </div>
  );
}

// The frames as they will arrive, each with its verdict once checked; the ones left out can come back.
function FramesField({ sheet }: { sheet: Sheet }): JSX.Element {
  const { frames, match, leftOut, setLeftOut } = sheet;
  return (
    <div class="handoff-field"><span class="field-cap">{t("arrives as frames")}</span>
      <ol class="handoff-frames">
        {frames.map((image, index) => <li key={image.id}>
          <Thumb item={renderRef(image.id)} w={96} />
          <div class="handoff-frame-text">
            <span class="mono">frame_{pad(index, 3)}</span>
            <span class="hint" title={image.prompt}>{image.prompt}</span>
          </div>
          <span class="mono hint">{t("seed {seed}", { seed: image.seed ?? "" })}</span>
          <StarButton readOnly size="sm" on={!!image.starred} onClick={undefined} />
          {match.checked(image.id) && <Verdict odd={match.oddOf(image.id)}
            onLeaveOut={() => setLeftOut((now) => new Set([...now, image.id]))} />}
        </li>)}
      </ol>
      {leftOut.size > 0 && <span class="hint lk-out">{t("{n} left out", { n: leftOut.size })} ·
        {" "}<button type="button" class="btn text small" onClick={() => setLeftOut(new Set())}>{t("put back")}</button></span>}
    </div>
  );
}

// Where the build lands, and what happens when the name is already a set's.
function HandoffSide({ sheet }: { sheet: Sheet }): JSX.Element {
  const { then, setThen, mode, setMode, cleanName, isTaken } = sheet;
  return (
    <div class="handoff-side">
      <span class="field-cap">{t("then open")}</span>
      <OptionCards label={t("then open")} options={THEN.map((one) => ({ id: one.id, title: tw(one.title), body: tw(one.body) }))} value={then} onChange={setThen} />
      <span class="field-cap">{t("if the name is used")}</span>
      <ChipGroup className="handoff-choices" label={t("if the name is used")} value={mode} onChange={setMode} options={MODES.map(([id, label]): Segment => [id, tw(label)])} />
      <span class="hint">{tx("Copies go to {folder} in this game. The renders stay where they are.",
        { folder: <span class="mono">frames/{cleanName || "…"}/</span> })}{
        mode === "replace" && isTaken ? " " + t("The old set is kept until the new one is complete.") : ""}</span>
    </div>
  );
}

type BuildSheetProps = {
  images: ReadonlyArray<HandoffImage>;
  onClose: () => void;
  onBuilt: (result: Answer<"buildFrameSet">, then: string) => void;
};

export function BuildSheet({ images, onClose, onBuilt }: BuildSheetProps): JSX.Element {
  const sheet = useBuildSheet(images, onBuilt);
  const { sets, name, setName, order, setOrder, busy, problem, frames, isTaken, mode, then } = sheet;
  const note = sizeNote(images);
  return (
    <><Dialog size="medium" label={t("build sprites")} locked={busy} onClose={onClose}>
      <DialogHeader title={tn(frames.length, "build sprites from {n} image", "build sprites from {n} images")} disabled={busy} onClose={onClose} />
      <div class="dialog-body handoff">
        <div class="handoff-main">
          <label class="handoff-field"><span class="field-cap">{t("frame set name")}</span>
            <TextField bare label={t("frame set name")} value={name} maxLength={64} onInput={(event) => setName(event.currentTarget.value)} />
            <span class={"handoff-free" + (isTaken ? " taken" : "")}>{sets === null ? "" : isTaken ? t("taken") : t("free")}</span>
          </label>
          <div class="handoff-field"><span class="field-cap">{t("order")}</span>
            <ChipGroup className="handoff-choices" label={t("order")} value={order} onChange={setOrder}
              options={ORDERS.map((one) => ({ value: one.id, label: tw(one.label), title: tw(one.hint) }))} />
          </div>
          <MatchField match={sheet.match} />
          <FramesField sheet={sheet} />
          {note && <div class="handoff-note"><b>{t("note")}</b> {note}</div>}
          <DialogError error={problem} />
        </div>
        <HandoffSide sheet={sheet} />
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{isTaken && mode === "new" ? t("that name is taken: pick add or replace, or another name") : ""}</span>
        <button class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button class="btn filled" disabled={sheet.isBlocked} onClick={sheet.submit}>
          {busy ? t("building…") : t("build and open {step}", { step: tw(THEN.find((one) => one.id === then)?.step || then) })}</button>
      </div>
    </Dialog>{sheet.replaceAsk.dialog}</>
  );
}
