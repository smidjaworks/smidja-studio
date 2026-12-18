// What the picture picker narrows its renders by besides stars and tags: which pipeline made
// them, and which run. The pure functions (gallery_scope_model.ts) work on the image list the
// picker already holds; `ScopeBar` draws the controls.

import type { JSX } from "preact";
import { SelectBox } from "../ui/select.js";
import { PipelinePick } from "./pipeline_pick.js";
import { t, tn } from "../lib/i18n.js";
import { NO_SCOPE, isScoped, pipelinesOf, runLabels, runsOf } from "./gallery_scope_model.js";
import type { Run, Scope, ScopedImage } from "./gallery_scope_model.js";

export {
  NO_SCOPE, applyScope, groupByPrompt, groupByRun, isScoped, pipelineOf, pipelinesOf, runLabel, runOf, runsOf,
} from "./gallery_scope_model.js";

type ScopeChange = (scope: Scope) => void;
type PickProps = { images: ReadonlyArray<ScopedImage>; scope: Scope; onChange: ScopeChange };

// Any run, or one, each named by its time.
function RunPick({ images, scope, onChange, runs }: PickProps & { runs: Run[] }): JSX.Element {
  const labels = runLabels(runs);
  return <SelectBox variant="chip" searchable label={t("run")} placeholder={t("any run")} value={scope.run || ""}
    options={[
      { value: "", label: t("any run"), detail: tn(images.length, "{n} image", "{n} images") },
      ...runs.map((run, index) => ({
        value: run.id, label: labels[index], search: run.id,
        detail: `${[...run.pipelines].join(", ") || t("unknown pipeline")} · ${tn(run.count, "{n} image", "{n} images")} · ${t("{n} kept", { n: run.keptCount })}`,
      })),
    ]}
    onChange={(event) => onChange({ ...scope, run: event.currentTarget.value || null })} />;
}

type ScopeBarProps = { images: ReadonlyArray<ScopedImage>; kept: ReadonlySet<string>; scope: Scope; onChange: ScopeChange };

// The pipelines and the runs among `images`, each shown when there are two to tell apart.
export function ScopeBar({ images, kept, scope, onChange }: ScopeBarProps): JSX.Element {
  const pipelines = pipelinesOf(images);
  const runs = runsOf(images, kept);
  return <div class="fbar scope" role="group" aria-label={t("filter by pipeline and run")}>
    <div class="fbar-row">
      {pipelines.length > 1 && <PipelinePick pipelines={pipelines} total={images.length} value={scope.pipelines}
        onChange={(picked) => onChange({ ...scope, pipelines: picked })} />}
      {runs.length > 1 && <>{pipelines.length > 1 && <span class="fbar-sep"></span>}<span class="hint">{t("run")}</span>
        <RunPick images={images} scope={scope} onChange={onChange} runs={runs} /></>}
      <span class="grow"></span>
      {isScoped(scope) && <button type="button" class="btn text small" onClick={() => onChange(NO_SCOPE)}>{t("clear")}</button>}
    </div>
  </div>;
}
