// What the review stage narrows its renders by besides stars and tags: whether
// they are kept, which pipeline made them, and which run. The pure functions
// (gallery_scope_model.ts) work on the image list the stage already holds; `ScopeBar`
// draws the controls.

import type { JSX } from "preact";
import { Segmented } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { Chip } from "../ui/chip.js";
import { t, tn } from "../lib/i18n.js";
import { KEPT, NO_SCOPE, isScoped, pipelinesOf, runLabels, runsOf, tabOf } from "./gallery_scope_model.js";
import type { Run, Scope, ScopedImage } from "./gallery_scope_model.js";

export {
  KEPT, NO_SCOPE, SORTS, applyScope, groupByPrompt, groupByRun, isScoped, pipelineOf, pipelinesOf, runLabel, runOf, runsOf, sortImages, tabOf,
} from "./gallery_scope_model.js";

const NO_BUSY: ReadonlySet<string> = new Set();

type ScopeChange = (scope: Scope) => void;
type PickProps = { images: ReadonlyArray<ScopedImage>; scope: Scope; onChange: ScopeChange };

// All, kept or not kept, each with its count.
function KeptPick({ images, scope, onChange, kept }: PickProps & { kept: ReadonlySet<string> }): JSX.Element {
  const keptCount = (id: string) =>
    id === "all" ? images.length : images.filter((image) => kept.has(image.id) === (id === "kept")).length;
  return <Segmented label={t("kept")} value={scope.kept} onChange={(id: string) => onChange({ ...scope, kept: id })}
    options={KEPT.map(([id, text]) => ({ value: id, label: <>{text} <span class="mono">{keptCount(id)}</span></> }))} />;
}

type Tab = { id: string; name: string };

// Every tab, or the renders of one generate tab.
function TabPick({ images, scope, onChange, tabs }: PickProps & { tabs: ReadonlyArray<Tab> }): JSX.Element {
  return <Segmented label={t("generate tab")} value={scope.tab || "every"}
    onChange={(id: string) => onChange({ ...scope, tab: id === "every" ? null : id })}
    options={[{ value: "every", label: <>{t("every tab")} <span class="mono">{images.length}</span></> },
      ...tabs.map((tab) => ({ value: tab.id, label: <>{tab.name} <span class="mono">{images.filter((image) => tabOf(image) === tab.id).length}</span></> }))]} />;
}

// Any pipeline, or the ones picked.
function PipelinePick({ images, scope, onChange, pipelines }: PickProps & { pipelines: Array<[string, number]> }): JSX.Element {
  return <SelectBox variant="chip" multiple searchable label={t("pipeline")} placeholder={t("any pipeline")} value={scope.pipelines}
    options={[
      { value: "", label: t("any pipeline"), detail: tn(images.length, "{n} image", "{n} images") },
      ...pipelines.map(([name, count]) => ({ value: name, label: name, detail: tn(count, "{n} image", "{n} images") })),
    ]}
    // A multiple box answers an array of values, which InputHandler's event does not say.
    onChange={(event) => onChange({ ...scope, pipelines: event.currentTarget.value as unknown as string[] })} />;
}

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

type ScopeBarProps = {
  images: ReadonlyArray<ScopedImage>; kept: ReadonlySet<string>; scope: Scope; onChange: ScopeChange;
  showKept?: boolean; busy?: ReadonlySet<string>; tabs?: ReadonlyArray<Tab>;
};

// `showKept` is off where the keep marks are not known (the picture picker).
// `busy` is the ids of renders with a busy background; with any, a chip narrows to them.
// `tabs` ([{id, name}], the generate tabs that made any of them) narrows to one tab's renders
// (canvas 2026-10-24, F); with one tab there is nothing to tell apart.
export function ScopeBar({ images, kept, scope, onChange, showKept = true, busy = NO_BUSY, tabs = [] }: ScopeBarProps): JSX.Element {
  const pipelines = pipelinesOf(images);
  const runs = runsOf(images, kept);
  const pick = { images, scope, onChange };
  return <div class="fbar scope" role="group" aria-label={t("filter by kept, pipeline and run")}>
    <div class="fbar-row">
      {showKept && <KeptPick {...pick} kept={kept} />}
      {tabs.length > 1 && <><span class="fbar-sep"></span><TabPick {...pick} tabs={tabs} /></>}
      {pipelines.length > 1 && <>{showKept && <span class="fbar-sep"></span>}<span class="hint">{t("pipeline")}</span>
        <PipelinePick {...pick} pipelines={pipelines} /></>}
      {runs.length > 1 && <><span class="fbar-sep"></span><span class="hint">{t("run")}</span><RunPick {...pick} runs={runs} /></>}
      {busy.size > 0 && <><span class="fbar-sep"></span>
        <Chip className="busy-chip" on={!!scope.busy} count={images.filter((image) => busy.has(image.id)).length}
          title={t("renders whose border is not one flat colour; edit's sampled key will leave some of it")}
          onClick={() => onChange({ ...scope, busy: !scope.busy })}>{t("busy background")}</Chip></>}
      <span class="grow"></span>
      {isScoped(scope) && <button type="button" class="btn text small" onClick={() => onChange(NO_SCOPE)}>{t("clear")}</button>}
    </div>
  </div>;
}
