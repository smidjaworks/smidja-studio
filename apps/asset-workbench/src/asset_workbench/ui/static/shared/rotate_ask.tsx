// Change view's first step (rotate_dialog.tsx, change view canvas C2a): on the left what goes in,
// the picture large and the way it faces; on the right, in a variant's order (edit_pictures.tsx),
// the pipeline, the direction pad with a row of words per chosen side (rotate_sides.tsx), then the
// render options with a variant's knobs (edit_knobs.tsx); and the foot that counts the renders
// and starts them.

import type { JSX } from "preact";
import { EmptyState, GoTo } from "../ui/empty.js";
import { Select } from "../ui/select.js";
import { SEED_LIMIT, canEdit, editPipelineChoices, startEdit } from "./edit_render.js";
import { knobsBody, knobsOption } from "./edit_knobs.js";
import { SentChip } from "./send_side.js";
import { Thumb } from "./thumb.js";
import { SIDES } from "./views.js";
import * as api from "../lib/api.js";
import { RenderOptions } from "./render_options.js";
import { t, tn } from "../lib/i18n.js";
import { useComfyDown } from "../state/comfy.js";
import { askedSides, facing, sideText, viewBody } from "./rotate_model.js";
import type { RotateSource } from "./rotate_model.js";
import { RotateSides } from "./rotate_sides.js";
import type { Rotate } from "./rotate_dialog.js";


// What the step asks as it stands: the sides, the renders that makes, the seed and the pipeline.
function askOf(rotate: Rotate) {
  const { session, source, camera, knobs } = rotate;
  const asked = askedSides(session, camera);
  const hasSeed = source.seed != null;
  const seedFits = hasSeed && source.seed! + knobs.seeds <= SEED_LIMIT;
  const edits = (knobs.workflows || []).filter(canEdit);
  return {
    asked, total: asked.length * knobs.seeds, hasSeed, seedFits, fromSeed: knobs.sameSeed && seedFits, edits,
    isEnhanced: !!edits.find((one) => one.ref === knobs.workflow)?.enhancer,
    isReady: !!knobs.workflow && asked.length > 0 && asked.every((side) => side.instruction) && edits.some((one) => one.ref === knobs.workflow),
  };
}

type Ask = ReturnType<typeof askOf>;
type StepProps = { rotate: Rotate };
type AskPartProps = { rotate: Rotate; ask: Ask };

// The picture at full size where there is one (a render's, a library entry's), else its thumbnail.
const pictureOf = (source: RotateSource): string =>
  source.render ? api.generate.imageUrl(source.render) : source.library ? api.library.imageUrl(source.library) : source.thumb;

// What goes in: the picture, large (with what it is sent at, when smaller), and the way it faces,
// which is then not a side to ask for.
function SourceColumn({ rotate }: StepProps): JSX.Element {
  const { session, source, update, knobs } = rotate;
  return (
    <div class="rot-in">
      <div class="field">
        <span>{t("what goes in")}</span>
        <figure class="rot-picture"><Thumb src={pictureOf(source)} alt={t("the picture to see from another side")} lazy={false} />
          <SentChip send={knobs.editKnobs.send} /></figure>
      </div>
      <Select label={t("this picture faces")} value={session.faces}
        options={SIDES.map((side) => ({ value: side.id, label: side.text }))}
        onChange={(event) => { const faces = event.currentTarget.value; update((now) => facing(now, faces)); }} />
    </div>
  );
}

// The edit pipeline, its options saying how many pictures each takes (as a variant's do), or
// what is needed when none takes a picture.
function PipelineKnob({ rotate, ask }: AskPartProps): JSX.Element {
  const { knobs } = rotate;
  if (knobs.workflows && !ask.edits.length) {
    return <EmptyState inline needs title={t("needs a pipeline that takes a picture")}
      action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import an edit workflow, one with a Load Image node, like Qwen-Image edit.")}</EmptyState>;
  }
  return <Select label={t("pipeline")} value={knobs.workflow} options={editPipelineChoices(ask.edits)}
    onChange={(event) => knobs.setWorkflow(event.currentTarget.value)} />;
}

// The render options, as a variant's: the seeds, the picture's own seed, generate's knobs (size,
// seed strategy, the pipeline's parameters), snap and the enhancer.
function AskKnobs({ rotate, ask }: AskPartProps): JSX.Element {
  const { knobs, source } = rotate;
  const { hasSeed, seedFits, fromSeed } = ask;
  return (
    <RenderOptions seeds={knobs.seeds} onSeeds={knobs.setSeeds} each
      fromSeed={hasSeed ? { seed: source.seed, checked: fromSeed, fits: seedFits, onChange: knobs.setSameSeed } : null}
      snap={{ checked: knobs.snap, onChange: knobs.setSnap }}
      enhancer={ask.isEnhanced ? { checked: knobs.skipEnhancer, onChange: knobs.setSkipEnhancer } : null}
      knobs={knobsOption(knobs.editKnobs)} />
  );
}

// What goes in on the left; on the right, in a variant's order: the pipeline, the sides and their
// words, then the render options.
export function AskBody({ rotate }: StepProps): JSX.Element {
  const ask = askOf(rotate);
  return (
    <div class="rot-ask">
      <SourceColumn rotate={rotate} />
      <div class="rot-form">
        <PipelineKnob rotate={rotate} ask={ask} />
        <RotateSides rotate={rotate} />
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
    const viewKnobs = {
      workflow: knobs.workflow, seeds: knobs.seeds, fromSeed: ask.fromSeed, isEnhanced: ask.isEnhanced, skipEnhancer: knobs.skipEnhancer, snap: knobs.snap,
      edit: knobsBody(knobs.editKnobs),
    };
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
  const isComfyDown = useComfyDown(); // the views render: off while ComfyUI is down, the notice says why
  return (
    <>
      <span class="hint grow">{asked.length
        ? `${tn(asked.length, "{n} direction", "{n} directions")} × ${tn(knobs.seeds, "{n} seed", "{n} seeds")} = ${tn(total, "{n} render", "{n} renders")}`
        : t("no direction chosen")}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={action.busy || !ask.isReady || isComfyDown} onClick={() => begin(rotate, ask)}>{action.busy ? t("starting…")
        : tn(asked.length, "render {n} direction", "render {n} directions")}</button>
    </>
  );
}
