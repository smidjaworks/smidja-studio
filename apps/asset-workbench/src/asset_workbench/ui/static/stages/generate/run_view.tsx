// What the generate step shows of its renders (generate.tsx): other tabs' renders in the line, one
// going elsewhere, the one going here and those waiting, then this run's images or how many the
// project has; and over it, the picker of a source picture and the run's lightbox.

import type { JSX } from "preact";
import { RenderJob, RenderResult, WaitingRenders } from "../../shared/jobpanel.js";
import type { Job, RunImage } from "../../shared/job_model.js";
import { Lightbox } from "../../shared/lightbox.js";
import { renderSubject } from "../../shared/make_list.js";
import { ImagePicker } from "../../shared/imagepicker.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import { tagsOf } from "../../shared/filter_bar.js";
import { IconImage } from "../../ui/icons.js";
import { EmptyState } from "../../ui/empty.js";
import * as api from "../../lib/api.js";
import { useWaiting } from "../../shared/run_review.js";
import { tabNames } from "../generate_tabs.js";
import type { Workflow } from "../generate_tabs.js";
import type { LineEntry, RenderLine, Run } from "./use_run.js";
import type { Sources } from "./use_sources.js";
import { t, tn, tx } from "../../lib/i18n.js";
import { entryTab } from "../../state/progress_model.js";

type Tabs = Answer<"getGenerateTabs">;

type AlsoInLineProps = { entries: LineEntry[]; tabs?: Tabs | null; workflows: Workflow[]; onTab?: ((id: string) => void) | null };

// The renders other tabs have in the project's line (canvas 2026-10-24, G): the one going with
// how far it is, and those waiting, each opening its tab.
function AlsoInLine({ entries, tabs, workflows, onTab }: AlsoInLineProps): JSX.Element {
  const names = tabNames(tabs ? [...tabs.tabs, ...tabs.closed] : [], workflows);
  return <div class="also-line" role="status">
    <span class="hint">{t("also in the line")}</span>
    {entries.map((entry) => {
      // A render asked again of an asset under no prompt is filed in no tab: its label says it.
      const id = entryTab(entry);
      const name = id === null ? entry.label : names[id] ? names[id].name : t("another tab");
      const items = entry.items || [];
      const done = items.filter((item) => item.status !== "queued" && item.status !== "running").length;
      return <button key={entry.id} type="button" class="also-entry" title={t("open {name}", { name })} onClick={() => { if (onTab && id !== null) onTab(id); }}>
        <b>{name}</b> · {entry.state === "running" ? `${done} / ${items.length || "?"}` : entry.state === "interrupted" ? t("cut off by a restart") : t("waiting")}
      </button>;
    })}
  </div>;
}

type LineViewProps = Omit<AlsoInLineProps, "entries"> & { line: RenderLine; run: Run };

// Other tabs' renders, one going for this project that this page did not start, this tab's own, and those waiting.
export function LineView({ line, run, tabs, workflows, onTab }: LineViewProps): JSX.Element {
  const { job, queued, others } = line;
  return <>
    {others.length > 0 && <div class="stage-body"><AlsoInLine entries={others} tabs={tabs} workflows={workflows} onTab={onTab} /></div>}
    {run.isRemote && !job && others.every((entry) => entry.state !== "running") && <div class="stage-body">
      <EmptyState inline icon={IconImage} className="run-empty"
        title={tx("{rendering} in progress for this game; the result will show here when it ends", { rendering: <b>{t("rendering")}</b> })} />
    </div>}
    {job && <div class="stage-body">
      {/* A render's items always carry their prompt and image index; the schema leaves them open. */}
      <RenderJob job={job as Job} prompts={run.prompts} onStop={() => line.cancel(job.id)} controls={line.renders} waiting={queued.length} />
    </div>}
    {queued.length > 0 && <div class="stage-body"><WaitingRenders queued={queued} onCancel={line.cancel} /></div>}
  </>;
}

type RunViewProps = {
  line: RenderLine; run: Run; onRetry: Parameters<typeof RenderResult>[0]["onRetry"]; onOpen: (at: number) => void;
  goGallery: () => void; goReview: (jobs: string[]) => void;
};

// This run's images, failures and unmade ones; with no image or failure of its own, how many images the project has.
export function RunView(props: RunViewProps): JSX.Element | null {
  const { runImages, failed, images } = props.run;
  if (props.line.job) return null;
  return <>
    <ThisRun {...props} />
    {runImages.length === 0 && failed.length === 0 && images.length > 0 && <div class="stage-body">
      <EmptyState inline icon={IconImage} className="run-empty"
        title={tx("{images} in this game", { images: <b>{tn(images.length, "{n} image", "{n} images")}</b> })}
        action={<button type="button" class="btn tonal small" onClick={props.goGallery}>{t("review in assets →")}</button>} />
    </div>}
  </>;
}

// The review of just this run's renders (TODO canvas 2026-11-16, R) while any of them waits; else
// the assets on this tab's.
function ReviewRun({ run, goGallery, goReview }: Pick<RunViewProps, "run" | "goGallery" | "goReview">): JSX.Element {
  const waiting = useWaiting([run.runJobs], run.images)(run.runJobs);
  if (!waiting) return <button type="button" class="btn tonal" onClick={goGallery}>{t("review in assets →")}</button>;
  return <button type="button" class="btn tonal" title={t("review what this run made")} onClick={() => goReview(run.runJobs)}>
    {tn(waiting, "review {n} →", "review {n} →")}</button>;
}

function ThisRun({ run, onRetry, onOpen, goGallery, goReview }: RunViewProps): JSX.Element | null {
  const { runImages, failed, unfinished } = run;
  if (runImages.length > 0 || failed.length > 0 || unfinished.length > 0) {
    return <>
      <div class="stage-head section">
        <span class="stage-title">{t("this run")}</span>
        <span class="grow"></span>
        <ReviewRun run={run} goGallery={goGallery} goReview={goReview} />
      </div>
      <div class="stage-body">
        {/* a run's images all carry the prompt they were rendered from */}
        <RenderResult images={runImages as RunImage[]} prompts={run.prompts} failed={failed as Parameters<typeof RenderResult>[0]["failed"]}
          stopped={run.isStopped} unfinished={unfinished} onRetry={onRetry}
          onStar={(image) => run.marked.apply([image.id], { starred: !image.starred })}
          onOpen={(id) => onOpen(runImages.findIndex((image) => image.id === id))} />
      </div>
    </>;
  }
  return null;
}

// The picker of one slot's picture, or of one prompt's.
export function SourcePickerDialog({ sources, images }: { sources: Sources; images: Run["images"] }): JSX.Element | null {
  const { picking, keep, showError, chooseId } = sources;
  if (picking == null) return null;
  const slot = sources.slot(picking.node);
  const label = sources.sources.find((source) => source.node === picking.node)?.label || t("a source image");
  return <ImagePicker images={images.filter(isPicture)}
    title={picking.index == null ? t("choose {what}", { what: label }) : t("choose {what} for prompt {n}", { what: label, n: picking.index + 1 })}
    current={picking.index == null ? slot.one : slot.many[picking.index]}
    onPick={chooseId}
    onLibrary={(item) => keep.keepLibrary(item).then((picture) => chooseId(picture.id)).catch(showError)}
    onTake={(file) => file && keep.keepFile(file).then((picture) => chooseId(picture.id)).catch(showError)}
    onClose={() => sources.setPicking(null)} />;
}

type RunLightboxProps = { run: Run; openAt: number | null; onOpenAt: (at: number | null) => void };

export function RunLightbox({ run, openAt, onOpenAt }: RunLightboxProps): JSX.Element | null {
  if (openAt == null) return null;
  return <Lightbox items={run.runImages.map((image) => ({ ...image, src: api.generate.imageUrl(image.id) }))}
    index={openAt} onIndex={onOpenAt} onClose={() => onOpenAt(null)}
    onMark={(item, change) => run.marked.apply([item.id], change)}
    suggestOf={(item) => ({ render_id: item.id })}
    makeOf={(item) => ({ subjects: [renderSubject(item)] })}
    knownTags={[...new Set(run.images.flatMap(tagsOf))]} />;
}
