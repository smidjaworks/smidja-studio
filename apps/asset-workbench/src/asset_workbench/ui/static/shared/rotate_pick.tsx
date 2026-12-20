// Change view's later steps (rotate_dialog.tsx). Picking (rotate pick canvas 2026-10-30, B + H): a
// column per side, this picture first, each with its renders under the one picked; the picks are
// kept in the library, or added to a character's references. Clips: one from each picked view (and
// this picture, when ticked), through an image-to-video pipeline, each its own render; the build
// steps make each its own frame set. Then where the clips land.

import type { JSX } from "preact";
import { useEffect } from "../vendor/hooks.module.js";
import { EmptyState } from "../ui/empty.js";
import { GoToPipelines } from "./pipeline_needs.js";
import { Check } from "../ui/toggles.js";
import { Select } from "../ui/select.js";
import { TextArea } from "../ui/fields.js";
import { pipelineLabel, startEdit } from "./edit_render.js";
import { useEditRun } from "./edit_render.js";
import { EditTiles, RunCompare } from "./edit_tiles.js";
import { Thumb } from "./thumb.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { PaneBar } from "../ui/two_pane.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { canClip, clipSides, sideLabel, sideText, stillOf, tagsOf } from "./rotate_model.js";
import type { AskedSide, ClipSide } from "./rotate_model.js";
import type { Rotate } from "./rotate_dialog.js";

type StepProps = { rotate: Rotate };

const clipKeyOf = (rotate: Rotate, id: string): string => `${rotate.runKey(id)}:clip`;
const pickedOf = (rotate: Rotate): AskedSide[] => rotate.session.asked.filter((side) => rotate.session.picks[side.id]);

type ViewPickProps = { side: AskedSide; runKey: string; chosen: string | null; onPick: (imageId: string) => void };

// One side's column: the view picked big, its renders under it to pick from, and what it asked.
function ViewPick({ side, runKey, chosen, onPick }: ViewPickProps): JSX.Element {
  const run = useEditRun(runKey);
  const label = sideText(side.id);
  // A side with one view has nothing to choose between: it is picked as it lands.
  const only = run && run.done && run.ids.length === 1 ? run.ids[0] : null;
  useEffect(() => { if (only && !chosen) onPick(only); }, [only]);
  const seed = run && chosen ? (run.items.find((item) => item.image_id === chosen) || { seed: undefined }).seed : null;
  const state = !run ? null : run.failed ? t("failed: {why}", { why: run.failed })
    : chosen ? t("picked") : run.done ? t("pick one") : t("{done} of {total}", { done: run.ids.length, total: run.total });
  return (
    <section class="rot-col" aria-label={t("{side} view", { side: label })}>
      <div class="rot-col-head"><h4>{label}</h4>{seed != null && <span class="mono hint">{seed}</span>}<span class="grow"></span>
        {state && <span class={"hint" + (chosen ? " rot-ok" : "")}>{state}</span>}
        {run && <RunCompare run={run} />}</div>
      <div class={"rot-big" + (chosen ? " on" : " empty")}>{chosen
        ? <Thumb src={api.generate.thumbUrl(chosen, 320)} lazy={false} />
        : <span class="hint">{t("not picked yet")}</span>}</div>
      {run ? <EditTiles run={run} chosen={chosen} onChoose={onPick} />
        : <p class="hint">{t("no longer on the render line; what it made is in assets")}</p>}
      <span class="hint rot-ask-line one-line" title={side.instruction}>{side.instruction}</span>
    </section>
  );
}

export function PickBody({ rotate }: StepProps): JSX.Element {
  const { session, source, update, runKey } = rotate;
  const pick = (id: string, image: string) => update((now) => ({ picks: { ...now.picks, [id]: image } }));
  return (
    <>
      <div class="rot-cols">
        <section class="rot-col here" aria-label={t("{side} view", { side: sideText(session.faces) })}>
          <div class="rot-col-head"><h4>{sideText(session.faces)}</h4><span class="rot-head">{t("this picture")}</span></div>
          <div class="rot-big"><Thumb src={source.thumb} lazy={false} /></div>
          <span class="hint">{t("what the others are rendered from")}</span>
        </section>
        {session.asked.map((side) => <ViewPick key={side.id} side={side} runKey={runKey(side.id)}
          chosen={session.picks[side.id] || null} onPick={(image) => pick(side.id, image)} />)}
      </div>
      <p class="hint">{t("A view's tick picks it, a click enlarges it. The views not picked stay in assets, labelled {name} · their side. The renders go on if you close this.", { name: source.name })}</p>
    </>
  );
}

// The picks kept in the library (`then` after), or added to the character's references.
function usePickActions(rotate: Rotate) {
  const { session, character, action, finish, showBanner, onAdded } = rotate;
  const picked = pickedOf(rotate);
  const pickedIds = picked.map((side) => session.picks[side.id]);
  const keep = (then: () => void) => action.run(() => api.library.keep(pickedIds), { onDone: then });
  const kept = () => {
    finish();
    showBanner.done(tn(picked.length, "kept {n} view in assets", "kept {n} views in assets"));
  };
  const addReferences = () => action.run(
    () => api.catalog.characters.addReferences({ id: character!.id, render_ids: pickedIds }), {
      onDone: (answer) => {
        finish();
        showBanner.done(tn(answer.added, "added {n} reference to {name}", "added {n} references to {name}", { name: character!.name }));
        if (onAdded) onAdded(answer);
      },
    });
  return { picked, keep, kept, addReferences };
}

export function PickFoot({ rotate }: StepProps): JSX.Element {
  const { session, character, action, update, onClose } = rotate;
  const { picked, keep, kept, addReferences } = usePickActions(rotate);
  const { busy } = action;
  // A character's picture may go to its references instead: a quiet way beside the commit.
  const commitSlot = character ? <>
    <button type="button" class="btn text" disabled={busy || !picked.length}
      onClick={addReferences}>{t("add {n} to {name}'s references", { n: picked.length, name: character.name })}</button>
    <button type="button" class="btn filled" disabled={busy || !picked.length} aria-busy={busy} title={picked.length ? "" : t("pick a view first")}
      onClick={() => keep(kept)}>{busy ? t("keeping…") : t("keep {n} in assets", { n: picked.length })}</button>
  </> : undefined;
  return (
    <DialogFoot outcome={t("{picked} / {asked} picked", { picked: picked.length, asked: session.asked.length })}
      onCancel={onClose} cancelLabel={t("close")} commitSlot={commitSlot}
      second={{ label: t("keep and make clips…"), title: t("keeps them, then a clip from each, each animated on its own"),
        disabled: !picked.length, onClick: () => keep(() => update({ phase: "clips" })) }}
      commit={t("keep {n} in assets", { n: picked.length })} onCommit={() => keep(kept)} disabled={!picked.length}
      title={picked.length ? "" : t("pick a view first")} busy={busy} busyLabel={t("keeping…")} />
  );
}

const motionOf = (rotate: Rotate, id: string): string => rotate.session.motions[id] ?? "";
// The sides a clip is wanted of: every picked view, and this picture when ticked.
const wantedOf = (rotate: Rotate): ClipSide[] => clipSides(rotate.session).filter((side) => !side.isOwn || rotate.session.clipSource);

// One side's clip: its picture, how it moves, and the writer to draft that.
function ClipColumn({ rotate, side }: { rotate: Rotate; side: ClipSide }): JSX.Element {
  const { session, source, camera, update, showBanner } = rotate;
  const [drafting, setDrafting] = rotate.drafting;
  const setMotion = (text: string) => update((now) => ({ motions: { ...now.motions, [side.id]: text } }));
  const draft = () => {
    setDrafting(side.id);
    api.prompts.motion({ still: stillOf(source, session, side.id, camera), note: motionOf(rotate, side.id).trim() })
      .then((made) => setMotion(made.prompt))
      .catch((error: Error) => showBanner.error(error))
      .finally(() => setDrafting(null));
  };
  return (
    <section class={"rot-col" + (side.isOwn ? " here" : "")} aria-label={t("{side} clip", { side: sideText(side.id) })}>
      <div class="rot-col-head"><h4>{sideText(side.id)}</h4>
        {side.isOwn ? <><span class="rot-head">{t("this picture")}</span><span class="grow"></span>
          <Check label={t("a clip too")} checked={session.clipSource}
            onChange={(event) => update({ clipSource: (event.currentTarget as HTMLInputElement).checked })} /></>
          : null}</div>
      <div class="rot-big"><Thumb src={side.isOwn ? source.thumb : api.generate.thumbUrl(side.image, 320)} lazy={false} /></div>
      {(!side.isOwn || session.clipSource) && <><TextArea rows={4} label={t("how it moves")} ariaLabel={t("{side} clip", { side: sideText(side.id) })}
          value={motionOf(rotate, side.id)} placeholder={t("what the character does in this clip")}
          onInput={(event) => setMotion(event.currentTarget.value)} />
        <button type="button" class="btn text small rot-draft" disabled={drafting !== null}
          title={t("ask the writer for the clip's prompt")} onClick={draft}>{drafting === side.id ? t("drafting…") : t("draft with the writer")}</button></>}
    </section>
  );
}

// The video pipeline every clip is made with, over the columns.
function ClipPipeline({ rotate }: StepProps): JSX.Element {
  const { knobs } = rotate;
  const clipWorkflows = (knobs.workflows || []).filter(canClip);
  return (
    <PaneBar>{clipWorkflows.length
      ? <Select label={t("clip pipeline")} value={knobs.clipWorkflow}
        options={clipWorkflows.map((one) => ({ value: one.ref, label: pipelineLabel(one) }))}
        onChange={(event) => knobs.setClipWorkflow(event.currentTarget.value)} />
      : <EmptyState inline needs title={t("needs a video pipeline that starts from a picture")}
        action={<GoToPipelines />}>{t("Import an image-to-video workflow.")}</EmptyState>}</PaneBar>
  );
}

export function ClipsBody({ rotate }: StepProps): JSX.Element {
  return (
    <>
      <ClipPipeline rotate={rotate} />
      <div class="rot-cols">{clipSides(rotate.session).map((side) => <ClipColumn key={side.id} rotate={rotate} side={side} />)}</div>
    </>
  );
}

// Each wanted side's clip onto the render line; the dialog closes, as it does for the views.
function startClips(rotate: Rotate, wanted: ClipSide[]) {
  const { source, character, knobs, track, update, launch } = rotate;
  for (const side of wanted) {
    startEdit(track, clipKeyOf(rotate, side.id), {
      maker: "view", workflow: knobs.clipWorkflow, images: [side.image], instruction: motionOf(rotate, side.id).trim(), seeds: 1,
      label: `${source.name} · ${sideLabel(side.id)} · clip`, tags: tagsOf(side.id, character),
    }, t("{name} · {side} clip", { name: source.name, side: sideText(side.id) }), 1);
  }
  update({ phase: "clipping", clipped: wanted.map((side) => side.id) });
  launch(tn(wanted.length, "rendering {n} clip of {name}. Carry on; it is followed in the title bar.",
    "rendering {n} clips of {name}. Carry on; they are followed in the title bar.", { name: source.name }));
}

export function ClipsFoot({ rotate }: StepProps): JSX.Element {
  const { knobs, update } = rotate;
  const clipWorkflows = (knobs.workflows || []).filter(canClip);
  const wanted = wantedOf(rotate);
  const isReady = !!knobs.clipWorkflow && clipWorkflows.some((one) => one.ref === knobs.clipWorkflow) && wanted.length > 0
    && wanted.every((side) => motionOf(rotate, side.id).trim());
  return (
    <DialogFoot outcome={t("kept in assets; each clip is built into its own frame set")}
      onCancel={() => update({ phase: "pick" })} cancelLabel={t("← pick")}
      commit={tn(wanted.length, "make {n} clip", "make {n} clips")} disabled={!isReady} onCommit={() => startClips(rotate, wanted)} />
  );
}

// Where one clip has got: its tiles, then in assets.
function ClipLanding({ label, runKey }: { label: string; runKey: string }): JSX.Element {
  const run = useEditRun(runKey);
  return (
    <section class="rot-col" aria-label={t("{side} clip", { side: label })}>
      <div class="rot-col-head"><h4>{label}</h4></div>
      {run && <><EditTiles run={run} />
        <span class="hint">{run.failed ? t("failed: {why}", { why: run.failed }) : run.done ? t("in assets") : t("rendering…")}</span></>}
    </section>
  );
}

export function LandingBody({ rotate }: StepProps): JSX.Element {
  return (
    <>
      <div class="rot-cols">
        {rotate.session.clipped.map((id) => <ClipLanding key={id} label={sideText(id)} runKey={clipKeyOf(rotate, id)} />)}
      </div>
      <p class="hint">{t("From here it is the usual build steps: open each clip in assets and build sprites from it, one frame set per side. The clips go on if you close this.")}</p>
    </>
  );
}

export function LandingFoot({ rotate }: StepProps): JSX.Element {
  return <DialogFoot onCancel={rotate.finish} cancelLabel={t("close")} />;
}
