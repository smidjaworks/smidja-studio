// What the generate step asks the server for (generate.tsx): a render of every prompt, the
// failed or unmade images again, or a sweep of one or two settings. Each body is built from the
// knobs, the source pictures, the character and the palette as they are when it is pressed.

import { useState } from "../../vendor/hooks.module.js";
import { useProgress } from "../../state/progress.js";
import { useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { paletteBody } from "../generate_palette.js";
import type { SweepAxis } from "../generate_sweep.js";
import { overridesOf, perPromptOf, sourcesOf } from "./generate_model.js";
import { sizeBody } from "../../shared/render_params.js";
import type { Params } from "./use_settings.js";
import type { Settings } from "./use_settings.js";
import type { Run } from "./use_run.js";
import type { Sources } from "./use_sources.js";
import { t, tn } from "../../lib/i18n.js";

type QueueBody = Schema<"QueueBody">;
type RetryItem = { prompt_index: number; image_index: number; seed?: number | null };
type Cancelled = { cancelled?: boolean };

// `host` is the saved ComfyUI asked for beside the render button, null for the pipeline's own.
type BodyParts = { pipeline: string; settings: Settings; params: Params; sources: Sources; run: Run; host: string | null };

// The sources sent: every slot shown, but with a character's references standing in, only those chosen by hand.
function sourcesBody({ settings, sources, run }: BodyParts): Schema<"Sources"> {
  const refsOn = isRefsOn(settings, sources);
  const shown = sources.shownSources.filter((source) => !refsOn || sources.gaps(source) === 0);
  return sourcesOf(shown, sources.chosen, run.prompts);
}

// A character's references stand in for every source picture not chosen by hand.
export const isRefsOn = (settings: Settings, sources: Sources): boolean =>
  !!(settings.character && settings.character.references.length > 0 && sources.sources.length > 0);

const overridesBody = ({ settings, params }: BodyParts) => overridesOf(params.changed, params.values, settings.knobOverrides());

function queueBody(parts: BodyParts): QueueBody {
  const { pipeline, settings, sources } = parts;
  const { isAudio, character } = settings;
  const body: QueueBody = {
    workflow: pipeline, size: settings.isAspectSized || isAudio ? null : sizeBody(settings.size) || null, seed: Number(settings.seed),
    seed_strategy: settings.strategy, seed_scope: isAudio ? "image" : settings.scope, images_per_prompt: perPromptOf(settings.perPrompt),
    backdrop: settings.sentBackdrop,
  };
  const overrides = overridesBody(parts);
  if (Object.keys(overrides).length) body.overrides = overrides;
  if (sources.sources.length) body.sources = sourcesBody(parts);
  if (character) body.use_character = { id: character.id, describe: character.describe, references: sources.sources.length ? character.references : [] };
  const colours = isAudio ? null : paletteBody(settings.palette, sources.hasPaletteSlot);
  if (colours) body.use_palette = colours;
  return body;
}

function retryBody(parts: BodyParts, picked: ReadonlyArray<RetryItem>): Schema<"RetryBody"> {
  const { settings } = parts;
  const body: Schema<"RetryBody"> = {
    workflow: parts.pipeline, size: settings.isAspectSized || settings.isAudio ? null : sizeBody(settings.size) || null, backdrop: settings.sentBackdrop,
    items: picked.map((item) => ({ prompt_index: item.prompt_index, image_index: item.image_index, seed: item.seed as number })), // a failed or unmade image carries its seed
  };
  if (parts.sources.sources.length) body.sources = sourcesBody(parts);
  const overrides = overridesBody(parts);
  if (Object.keys(overrides).length) body.overrides = overrides;
  return body;
}

// What the line says a render ended with, from what its job reports.
type RenderEnd = { run_image_ids?: string[]; failed_count?: number } | null;
const renderOutcome = (answer: RenderEnd): string | null => {
  const made = ((answer && answer.run_image_ids) || []).length;
  return answer && answer.failed_count ? t("Rendered {n} of {count}: {failed} failed", { n: made, count: made + answer.failed_count, failed: answer.failed_count }) : null;
};

export function useRenderCalls(parts: Omit<BodyParts, "pipeline"> & { pipeline: string | null | undefined }, onChanged?: (() => void) | null) {
  const track = useProgress();
  const showBanner = useBanner();
  const [busy, setBusy] = useState(0); // renders asked for and not yet over, waiting ones too
  const [skipped, setSkipped] = useState<string[]>([]);
  const whole = { ...parts, pipeline: parts.pipeline as string }; // render is offered only once a pipeline is chosen
  const fail = (error: Error & Cancelled) => error.cancelled || showBanner.error(error);
  const done = () => setBusy((n) => n - 1);
  // Render the given failed images again, each with the seed it failed on. The server folds the
  // outcome into the last run: successes join it, a second failure keeps its tile with the new error.
  const retry = (picked: ReadonlyArray<RetryItem>) => {
    setBusy((n) => n + 1);
    track(t("rendering"), null, { stage: "generate", render: { kind: "retry", body: retryBody(whole, picked), host: parts.host } })
      .then(() => onChanged && onChanged()).catch(fail).finally(done);
  };
  // The body is fixed now; the page's view of "this run" is cleared only when the render starts,
  // so one waiting its turn leaves the last run on screen.
  const queue = () => {
    setBusy((n) => n + 1);
    const options = { stage: "generate", render: { kind: "queue", body: queueBody(whole), host: parts.host }, onStart: parts.run.clearRun, outcome: renderOutcome };
    track<Schema<"RenderRun">>(t("rendering"), null, options)
      .then((answer) => { setSkipped(answer.skipped || []); onChanged && onChanged(); }).catch(fail).finally(done);
  };
  // The same prompts and seeds over a few values of one or two settings: one render per combination.
  const sweep = (axes: SweepAxis[]) => {
    setBusy((n) => n + 1);
    api.renders.sweep(queueBody(whole), axes, parts.host).then((answer) => {
      showBanner(tn(answer.renders.length, "Sweeping {n} render; it waits its turn in the line.", "Sweeping {n} renders; they wait their turn in the line."));
      onChanged && onChanged();
    }).catch((error) => showBanner.error(error)).finally(done);
  };
  return { busy, skipped, retry, queue, sweep };
}
