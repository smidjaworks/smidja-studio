// Split a picture into layers: a picture (a render, the library's, or a file from disk) goes through
// a ComfyUI workflow that answers several pictures (Qwen-Image-Layered), and the server keeps each
// as a library picture (features/catalog/level_layers.py). Then each is placed, back to front, on a layer of
// the area: a background it has (whose picture it becomes; the old one stays in the library), a new
// parallax layer, or nowhere. Nothing is placed until *place* is pressed.
//
// A session dialog (state/dialog_sessions.ts): the editor opens it with `openSplit`, and while the
// split renders it can be closed. The jobs pill then holds it and opens it again on the layers
// that came back, from any place.

import type { JSX } from "preact";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { useAction } from "../../ui/action.js";
import { SelectBox } from "../../ui/select.js";
import { Captioned } from "../../ui/fields.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { useJobs, useProgress } from "../../state/progress.js";
import { stepText } from "../../state/progress_model.js";
import { PicturePicker, rememberPicture } from "../../shared/picturepicker.js";
import type { PictureChoice } from "../../shared/picturepicker.js";
import { ComfyNotice } from "../../shared/comfy_status.js";
import { useComfyDown } from "../../state/comfy.js";
import { Thumb } from "../../shared/thumb.js";
import { pictureSource } from "./picture.js";
import type { Layer } from "./model.js";
import { sizeText } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { openDialog, useSessionState } from "../../state/dialog_sessions.js";
import { useTask } from "../../state/dialog_tasks.js";

export const SPLIT = "level-split";
// A layer of the level a result can go to, as the dialog needs it.
export type DrawnLayer = Pick<Layer, "id" | "name" | "scroll" | "suggested">;
// What the dialog is opened with: the level, and its drawn layers back to front as they then were.
export type SplitOpen = { area: { id: string; name: string }; drawn: DrawnLayer[] };
// The editor's own: the level read again once the layers are placed.
export type SplitLive = { onPlaced: () => void };

export function openSplit(area: SplitOpen["area"], layers: Layer[], live: SplitLive): void {
  const drawn = layers.filter((layer) => layer.drawn).map(({ id, name, scroll, suggested }) => ({ id, name, scroll, suggested }));
  openDialog(SPLIT, area.id, { area: { id: area.id, name: area.name }, drawn }, live);
}

type SplitLayer = Schema<"LevelSplit">["layers"][number];
type Workflow = Schema<"LevelSplitState">["workflows"][number];

const NEW = "+new";
const SKIP = "out";
// A result with less than this share drawn is empty, and left out to start with.
const EMPTY = 0.01;

// Where each result goes to start with: the results back to front onto the drawn layers back to front,
// any left over onto new layers; an empty one nowhere.
export function placements(results: SplitLayer[], drawn: ReadonlyArray<{ id: string }>): string[] {
  let next = 0;
  return results.map((result) => (result.cover < EMPTY ? SKIP : next < drawn.length ? drawn[next++].id : NEW));
}

// Each result onto where it goes, in turn; answers how many were new layers.
async function placeAll(areaId: string, results: SplitLayer[], goes: string[]): Promise<number> {
  let made = 0;
  for (const [i, goal] of goes.entries()) {
    if (goal === SKIP) continue;
    const source = { kind: "library" as const, ref: results[i].entry_id };
    if (goal === NEW) {
      made += 1;
      await api.catalog.backgrounds.save({ area_id: areaId, name: t("split layer {n}", { n: i + 1 }), type: "parallax", source });
    } else {
      await api.catalog.backgrounds.save({ id: goal, source });
    }
  }
  return made;
}

// Where the dialog had got: the picture chosen, the workflow, the split's results and where each goes.
type SplitState = { picked: PictureChoice | null; isChoosing: boolean; workflow: string; results: SplitLayer[] | null; goes: string[] };

const FRESH = (): SplitState => ({ picked: null, isChoosing: true, workflow: "", results: null, goes: [] });

// The split (a task: the dialog may be closed under it) and the placing of what came back.
function useSplit(sessionId: string, { area, drawn }: SplitOpen, onPlaced: () => void) {
  const showBanner = useBanner();
  const track = useProgress();
  const { state: now, update } = useSessionState<SplitState>(sessionId, FRESH);
  const task = useTask(sessionId);
  const placing = useAction({ inline: true });
  const [state] = useAnswer(() => api.levels.splitState(), [], { onError: (e) => showBanner.error(e) });
  const workflows: Workflow[] = state ? state.workflows : [];
  const chosen = now.workflow || workflows[0]?.ref || "";
  const split = (choice: PictureChoice): void => task.start(t("splitting into layers"),
    (report) => track(t("splitting into layers"), (id: string) => {
      report.follow(id);
      return api.levels.split({ area_id: area.id, workflow: chosen, ...pictureSource(choice) }, id, report.signal);
    }, { stage: "levels" }) as Promise<Answer<"splitLevelPicture">>,
    (answer) => { rememberPicture(choice); update({ results: answer.layers, goes: placements(answer.layers, drawn) }); });
  const placed = now.goes.filter((goal) => goal !== SKIP).length;
  const place = (found: SplitLayer[]): void => {
    placing.run(() => placeAll(area.id, found, now.goes), {
      say: (made) => (made ? tn(placed, "placed {n} layer, {made} of them new", "placed {n} layers, {made} of them new", { made }) : tn(placed, "placed {n} layer", "placed {n} layers")),
      onDone: onPlaced,
    });
  };
  return {
    ...now, state, drawn, workflows, chosen, split, placed, place, problem: task.problem || placing.problem,
    setPicked: (picked: PictureChoice | null) => update({ picked }), setChoosing: (isChoosing: boolean) => update({ isChoosing }),
    setWorkflow: (workflow: string) => update({ workflow }),
    setGoal: (at: number, goal: string) => update((held) => ({ goes: held.goes.map((each, k) => (k === at ? goal : each)) })),
    isSplitting: task.busy, isPlacing: placing.busy, isRunning: task.busy || placing.busy, jobId: task.task?.jobId ?? null,
  };
}

type Split = ReturnType<typeof useSplit>;

// 2 of 2: the picture chosen and the workflow to split it with.
function SplitForm({ split, picked }: { split: Split; picked: PictureChoice }): JSX.Element {
  const { state, workflows, chosen } = split;
  return (
    <div class="dialog-body lv-split-form">
      <ComfyNotice what={t("splitting")} />
      <div class="dsc-picked">
        <Thumb src={picked.preview} lazy={false} />
        <span class="hint grow"><b>{picked.name}</b><br />{picked.detail}</span>
        <button type="button" class="btn tonal small" disabled={split.isRunning} onClick={() => split.setChoosing(true)}>{t("change picture")}</button>
      </div>
      <Captioned label={t("pipeline")}>
        <SelectBox label={t("pipeline")} value={chosen} placeholder={t("no pipeline takes a picture")}
          options={workflows.map((each) => ({ value: each.ref, label: each.name, detail: each.scope }))}
          onChange={(e) => split.setWorkflow(e.currentTarget.value)} /></Captioned>
      {state && workflows.length === 0
        ? <EmptyState inline needs title={t("needs Qwen-Image-Layered")} action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import its workflow; it has a Load Image node.")}</EmptyState>
        : <p class="hint">{t("Every picture the workflow saves comes back as a layer, back to front, kept in assets. Qwen-Image-Layered answers the picture's layers with see-through edges.")}</p>}
      <DialogError error={split.problem} />
    </div>
  );
}

// The results, each with where it goes.
function PlaceList({ split, results }: { split: Split; results: SplitLayer[] }): JSX.Element {
  const options = [...split.drawn.map((layer) => ({ value: layer.id, label: layer.name, detail: t("scroll {n}", { n: (layer.scroll ?? layer.suggested).toFixed(2) }) })),
    { value: NEW, label: t("a new layer") }, { value: SKIP, label: t("leave out") }];
  return (
    <div class="dialog-body">
      <p class="hint">{tn(results.length, "{n} picture came back, now in assets. Say where it goes; a layer it goes to takes it as its picture, and the old one stays in assets.",
        "{n} pictures came back, each now in assets. Say where each goes; a layer it goes to takes it as its picture, and the old one stays in assets.")}</p>
      <ul class="lv-split-list" aria-label={t("split layers")}>
        {results.map((result, i) => <li key={result.entry_id}>
          <span class="lv-split-thumb"><Thumb src={api.library.thumbUrl(result.entry_id, 160)} lazy={false} /></span>
          <span class="grow"><b>{t("layer {n}", { n: i + 1 })}</b><br /><span class="hint mono">{sizeText(result.w, result.h)} · {t("{n}% drawn", { n: Math.round(result.cover * 100) })}</span></span>
          <SelectBox label={t("layer {n} goes to", { n: i + 1 })} value={split.goes[i]} options={options}
            onChange={(e) => split.setGoal(i, e.currentTarget.value)} />
        </li>)}
      </ul>
      <DialogError error={split.problem} />
    </div>
  );
}

// While it splits: its place while it waits its turn on the render line, then that it splits.
function SplittingHint({ jobId }: { jobId: string | null }): JSX.Element {
  const { jobs } = useJobs();
  const job = jobs.find((one) => one.id === jobId) || null;
  return <span class="hint grow">{job && job.queued
    ? t("{step} close this and it goes on; the title bar says when it is ready", { step: stepText(job) + "…" })
    : t("splitting… close this and it goes on; the title bar says when the layers are ready")}</span>;
}

function SplitFooter({ split, onClose }: { split: Split; onClose: () => void }): JSX.Element {
  const { results, isChoosing, isRunning, isSplitting, picked } = split;
  const isComfyDown = useComfyDown(); // splitting runs a pipeline: off while ComfyUI is down, its notice says why
  return (
    <div class="dialog-footer">
      {isSplitting ? <SplittingHint jobId={split.jobId} /> : <span class="hint grow" />}
      <button type="button" class="btn text" disabled={split.isPlacing} onClick={onClose}>{results || isSplitting ? t("close") : t("cancel")}</button>
      {!results && isChoosing && <button type="button" class="btn filled" disabled={!picked} onClick={() => split.setChoosing(false)}>
        {t("use this picture")}</button>}
      {!results && !isChoosing && <button type="button" class="btn filled" disabled={isRunning || !split.chosen || !picked || isComfyDown} onClick={() => picked && split.split(picked)}>
        {isSplitting ? t("splitting…") : t("split")}</button>}
      {results && <button type="button" class="btn filled" disabled={isRunning || split.placed === 0} onClick={() => split.place(results)}>
        {tn(split.placed, "place {n} layer", "place {n} layers")}</button>}
    </div>
  );
}

type LevelSplitDialogProps = { sessionId: string; open: SplitOpen; onPlaced: () => void; onClose: () => void };

export function LevelSplitDialog({ sessionId, open, onPlaced, onClose }: LevelSplitDialogProps): JSX.Element {
  const split = useSplit(sessionId, open, onPlaced);
  const { results, isChoosing, picked } = split;
  return (
    <Dialog size="large" className="lv-split" label={t("split a picture into layers")} locked={split.isPlacing} onClose={onClose}>
      <DialogHeader title={results ? t("place the layers") : t("split a picture into layers")} onClose={onClose}
        step={!results && (isChoosing ? t("1 of 2 · choose a picture") : t("2 of 2 · split"))} />
      {!results && isChoosing && <div class="dialog-body">
        <PicturePicker picked={picked} onPick={split.setPicked} onUse={(choice) => { split.setPicked(choice); split.setChoosing(false); }} /></div>}
      {!results && !isChoosing && picked && <SplitForm split={split} picked={picked} />}
      {results && <PlaceList split={split} results={results} />}
      <SplitFooter split={split} onClose={onClose} />
    </Dialog>
  );
}
