// Change view's first step (rotate_dialog.tsx): the compass of sides around the picture, what the
// side in focus asks for, a direction written by hand, the pipeline and its knobs, and the foot
// that counts the renders and starts them.

import type { JSX } from "preact";
import { EmptyState, GoTo } from "../ui/empty.js";
import { Check, Segmented } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { TextArea, TextField } from "../ui/fields.js";
import { Chip } from "../ui/chip.js";
import { SEED_LIMIT, SNAP_COLOURS, canEdit, pipelineLabel, startEdit } from "./edit_render.js";
import { Thumb } from "./thumb.js";
import { SIDES } from "./views.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { AT, SEEDS, askedSides, facing, instructionOf, sideText, toggledSide, viewBody } from "./rotate_model.js";
import type { Rotate } from "./rotate_dialog.js";

// Whether a Check was ticked by the change it hears.
const isChecked = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked;

// What the step asks as it stands: the sides, the renders that makes, the seed and the pipeline.
function askOf(rotate: Rotate) {
  const { session, source, camera, knobs } = rotate;
  const asked = askedSides(session, camera);
  const hasSeed = source.seed != null;
  const seedFits = hasSeed && source.seed! + knobs.seeds <= SEED_LIMIT;
  const edits = (knobs.workflows || []).filter(canEdit);
  const focus = session.focus && session.chosen.includes(session.focus) ? session.focus : null;
  return {
    asked, total: asked.length * knobs.seeds, hasSeed, seedFits, fromSeed: knobs.sameSeed && seedFits, edits, focus,
    isEnhanced: !!edits.find((one) => one.ref === knobs.workflow)?.enhancer,
    isReady: !!knobs.workflow && asked.length > 0 && asked.every((side) => side.instruction) && edits.some((one) => one.ref === knobs.workflow),
  };
}

type Ask = ReturnType<typeof askOf>;
type StepProps = { rotate: Rotate };
type AskPartProps = { rotate: Rotate; ask: Ask };

// The picture in the middle and a chip per side around it; the way it faces cannot be asked.
function Compass({ rotate, ask }: AskPartProps): JSX.Element {
  const { session, source, update } = rotate;
  return (
    <div class="rot-compass" role="group" aria-label={t("directions")}>
      <span class="rot-ring" aria-hidden="true"></span>
      <figure class="rot-source">
        <Thumb src={source.thumb} alt={t("the picture to see from another side")} lazy={false} />
        <figcaption>{t("this picture · {side}", { side: sideText(session.faces) })}</figcaption>
      </figure>
      {SIDES.map((side) => side.id === session.faces
        ? <Chip key={side.id} className={"rot-side rot-" + AT[side.id] + " here"} disabled={true}
          title={t("the picture already faces this way")}>{t("{side} (this)", { side: side.text })}</Chip>
        : <Chip key={side.id} className={"rot-side rot-" + AT[side.id] + (ask.focus === side.id ? " focus" : "")}
          on={session.chosen.includes(side.id)} onClick={() => update((now) => toggledSide(now, side.id))}>{side.text}</Chip>)}
    </div>
  );
}

// What the side in focus asks for, written over; or how to choose one.
function FocusField({ rotate, ask }: AskPartProps): JSX.Element {
  const { session, camera, update } = rotate;
  const { focus } = ask;
  if (!focus) return <p class="hint">{t("Choose the sides to render on the compass; the one chosen last shows what it asks for here.")}</p>;
  return (
    <label class="rot-field"><span class="rot-cap">{t("{side} · what to ask for", { side: sideText(focus) })}</span>
      <TextArea bare rows={4} label={t("{side} view", { side: sideText(focus) })} value={instructionOf(session, focus, camera)}
        onInput={(event) => { const text = event.currentTarget.value; update((now) => ({ instructions: { ...now.instructions, [focus]: text } })); }} /></label>
  );
}

// The edit pipeline, or what is needed when none takes a picture.
function PipelineKnob({ rotate, ask }: AskPartProps): JSX.Element {
  const { knobs } = rotate;
  if (knobs.workflows && !ask.edits.length) {
    return <EmptyState inline needs title={t("needs a pipeline that takes a picture")}
      action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import an edit workflow, one with a Load Image node, like Qwen-Image edit.")}</EmptyState>;
  }
  return (
    <div class="rot-field"><span class="rot-cap">{t("pipeline")}</span>
      <SelectBox label={t("pipeline")} value={knobs.workflow}
        options={ask.edits.map((one) => ({ value: one.ref, label: pipelineLabel(one) }))}
        onChange={(event) => knobs.setWorkflow(event.currentTarget.value)} /></div>
  );
}

// The pipeline, the seeds, starting from the picture's own seed, the enhancer, and snap.
function AskKnobs({ rotate, ask }: AskPartProps): JSX.Element {
  const { knobs, source } = rotate;
  const { hasSeed, seedFits, fromSeed } = ask;
  return (
    <div class="rot-knobs">
      <PipelineKnob rotate={rotate} ask={ask} />
      <div class="rot-knob"><span class="rot-cap">{t("seeds each")}</span>
        <Segmented label={t("seeds each")} value={knobs.seeds} onChange={knobs.setSeeds}
          options={SEEDS.map((count) => [count, String(count)] as [number, string])} /></div>
      {hasSeed && <div class="rot-seed">
        <Check label={t("start from its seed ({seed})", { seed: source.seed })} checked={fromSeed}
          disabled={!seedFits} title={seedFits ? "" : t("too high to count on from")}
          onChange={(event) => knobs.setSameSeed(isChecked(event))} />
        {fromSeed && knobs.seeds > 1 && <span class="hint">{t("the other seeds follow it")}</span>}
        {!seedFits && <span class="hint">{t("too high to count on from")}</span>}</div>}
      {ask.isEnhanced && <div class="rot-seed">
        <Check label={t("skip the prompt enhancer (faster)")} checked={knobs.skipEnhancer}
          onChange={(event) => knobs.setSkipEnhancer(isChecked(event))} />
        {knobs.skipEnhancer && <span class="hint">{t("the instruction goes to the model as written")}</span>}</div>}
      <Check label={t("snap to this picture's colours ({n})", { n: SNAP_COLOURS })} checked={knobs.snap}
        onChange={(event) => knobs.setSnap(isChecked(event))} />
    </div>
  );
}

export function AskBody({ rotate }: StepProps): JSX.Element {
  const { session, update } = rotate;
  const ask = askOf(rotate);
  return (
    <div class="rot-ask">
      <Compass rotate={rotate} ask={ask} />
      <div class="rot-form">
        <div class="rot-field"><span class="rot-cap">{t("this picture faces")}</span>
          <SelectBox label={t("this picture faces")} value={session.faces}
            options={SIDES.map((side) => ({ value: side.id, label: side.text }))}
            onChange={(event) => { const faces = event.currentTarget.value; update((now) => facing(now, faces)); }} /></div>
        <FocusField rotate={rotate} ask={ask} />
        <div class="rot-field"><span class="rot-cap">{t("other direction")}</span>
          <TextField bare label={t("other direction")} value={session.other} maxLength={400}
            placeholder={t("e.g. seen from above, looking down")}
            onInput={(event) => update({ other: event.currentTarget.value })} /></div>
        <AskKnobs rotate={rotate} ask={ask} />
      </div>
    </div>
  );
}

// Every side asked onto the render line; a library picture is copied into the project first, so
// the render line can load it. The dialog then closes: the jobs pill follows the renders.
function begin(rotate: Rotate, ask: Ask) {
  const { source, character, knobs, track, runKey, update, action, launch } = rotate;
  return action.run(async () => {
    const image = source.render || (await api.generate.keepSource({ library_id: source.library })).id;
    const viewKnobs = { workflow: knobs.workflow, seeds: knobs.seeds, fromSeed: ask.fromSeed, isEnhanced: ask.isEnhanced, skipEnhancer: knobs.skipEnhancer, snap: knobs.snap };
    for (const side of ask.asked) {
      startEdit(track, runKey(side.id), viewBody(source, image, side, viewKnobs, character),
        t("{name} · {side} view", { name: source.name, side: sideText(side.id) }), knobs.seeds);
    }
    update({ phase: "pick", asked: ask.asked, picks: {}, seeds: knobs.seeds, fromSeed: ask.fromSeed, image });
    launch(tn(ask.total, "rendering {n} view of {name}. Carry on; it is followed in the title bar.",
      "rendering {n} views of {name}. Carry on; they are followed in the title bar.", { name: source.name }));
  });
}

export function AskFoot({ rotate }: StepProps): JSX.Element {
  const { knobs, action, onClose } = rotate;
  const ask = askOf(rotate);
  const { asked, total } = ask;
  return (
    <>
      <span class="hint grow">{asked.length
        ? `${tn(asked.length, "{n} direction", "{n} directions")} × ${tn(knobs.seeds, "{n} seed", "{n} seeds")} = ${tn(total, "{n} render", "{n} renders")}`
        : t("no direction chosen")}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={action.busy || !ask.isReady} onClick={() => begin(rotate, ask)}>{action.busy ? t("starting…")
        : tn(asked.length, "render {n} direction", "render {n} directions")}</button>
    </>
  );
}
