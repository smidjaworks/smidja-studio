// "Import frames": a frame set made from files instead of renders, so the build
// half works on its own. A folder of images is copied in (natural order); a
// video is decoded into frames. Both land in the same frame-set folder the
// renders do, and the pick page opens on it. Given a rendered clip (`render`, from
// the gallery's build sprites), the sheet decodes that clip: there is nothing to
// browse, and the set is named after its prompt; "then on to a sheet" runs the clip lane
// (clip_lane.tsx) on what it extracted, and the sheet opens the build step it stopped at.
// A form of rows (approved 2026-12-19, "Dialogs, one set", L2, the decode frames board): a clip
// named over the rows, or *from* and the path (its list shut until asked) across its row; the
// name with free or taken as its hint, a video's range, at most so many frames, *then*; what a taken
// name does under *more*, held open while the name is taken.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { FormRow, FormRows } from "../../ui/form_rows.js";
import { useBanner } from "../../ui/banner.js";
import { clock, useJob, useProgress } from "../../state/progress.js";
import type { TrackedJob } from "../../state/progress_model.js";
import * as api from "../../lib/api.js";
import { usePref } from "../../lib/prefs.js";
import { ChipGroup } from "../../ui/chip.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import type { Folder } from "../../shared/folder_browser.js";
import { Thumb, renderRef } from "../../shared/thumb.js";
import { ProgressBar } from "../../shared/jobpanel.js";
import { useAction } from "../../ui/action.js";
import { folderName } from "../../lib/format.js";
import { NumberField } from "../../ui/fields.js";
import { Check } from "../../ui/toggles.js";
import { t, tc, tw, w } from "../../lib/i18n.js";
import { IfTaken, SetNameRow, takenLine, useSetName } from "../../shared/replace_set.js";
import type { SetNameState } from "../../shared/replace_set.js";
import { MoreFold } from "../../ui/fold_section.js";
import { ClipLane } from "./clip_lane.js";

type Source = "folder" | "video";

const SOURCES: { id: Source; label: string; pick: Source; hint: string }[] = [
  { id: "video", label: w("a video"), pick: "video", hint: w("decoded into frames; set a range or a cap to keep it small") },
  { id: "folder", label: w("a folder of images"), pick: "folder", hint: w("every image in it, in natural order (frame_2 before frame_10)") },
];

// A rendered clip to extract: its id, prompt and seed, and the range its player handed over.
export type ImportRender = {
  id: string; prompt?: string | null; seed?: number | null; range?: { start?: number; end?: number; label?: string } | null;
};
type FrameSet = Schema<"FrameSet">;

function leafName(path: string): string {
  const leaf = folderName(path);
  return leaf.replace(/\.[A-Za-z0-9]{2,4}$/, "").replace(/[^A-Za-z0-9 _.-]+/g, "-").replace(/^[^A-Za-z0-9]+/, "");
}

// "cheerful-idle-loop" from a clip's prompt, so its set has a name worth keeping.
export function clipName(render: ImportRender): string {
  const words = (render.prompt || "").toLowerCase().match(/[a-z0-9]+/g) || [];
  return words.slice(0, 3).join("-") || "clip";
}

function number(text: string | null | undefined): number | null {
  if (text === "" || text == null) return null;
  const value = Number(text);
  return Number.isFinite(value) ? value : null;
}

// A clip's player hands its range over (render.range, in seconds): the frames between its ends.
const seconds = (value: unknown): string => (typeof value === "number" ? String(Number(value.toFixed(3))) : "");
const rangeEnd = (render: ImportRender | null, end: "start" | "end"): string =>
  (render && render.range && render.range.label ? seconds(render.range[end]) : "");

// The folder browsed for a source: browsed again when the source changes, unless it was already
// open when the sheet opened, or a clip is extracted (nothing to browse).
function useSourceFolder(source: Source, render: ImportRender | null, setChosen: (path: string) => void): Folder {
  const kind = SOURCES.find((entry) => entry.id === source)!; // every Source is in SOURCES
  const folder = useFolder(kind.pick);
  const isOpening = useRef(true);
  useEffect(() => {
    setChosen("");
    const wasOpening = isOpening.current;
    isOpening.current = false;
    if ((wasOpening && folder.started()) || render) return;
    folder.browse();
  }, [source]);
  return folder;
}

// What is asked beside the name: the range and cap, the lane.
function useImportFields(render: ImportRender | null) {
  const [start, setStart] = useState(rangeEnd(render, "start"));
  const [end, setEnd] = useState(rangeEnd(render, "end"));
  // The frame cap is remembered; the range belongs to one video.
  const [cap, setCap] = usePref("import.max_frames", "", { valid: (value) => typeof value === "string" });
  // A clip may run on to a sheet once extracted (canvas C7); remembered.
  const [lane, setLane] = usePref("import.lane", false, { valid: (value) => typeof value === "boolean" });
  return { start, setStart, end, setEnd, cap, setCap, lane, setLane };
}

type Fields = ReturnType<typeof useImportFields>;

type ImportSheetProps = {
  source?: Source; sets?: Set<string> | null; render?: ImportRender | null;
  onDone: (result: FrameSet, step?: string) => void; onClose: () => void;
};

// The import asked and run; a clip with the lane on is held to run the lane on.
function useImport({ source: first = "folder", sets: given, render = null, onDone }: ImportSheetProps) {
  const showBanner = useBanner();
  const track = useProgress();
  const [source, setSource] = useState<Source>(render ? "video" : first);
  const [chosen, setChosen] = useState("");
  const fields = useImportFields(render);
  const [made, setMade] = useState<FrameSet | null>(null);
  const { busy, problem, run: act } = useAction({ inline: true });
  const folder = useSourceFolder(source, render, setChosen);
  // A folder is chosen by being open; a video by being clicked.
  const target = render ? render.id : source === "folder" ? folder.path : chosen;
  // The name follows the source until typed (a clip's prompt, the folder's or the video's leaf);
  // the build page knows the sets there are, the gallery does not, so then they are read.
  const setName = useSetName({ given, suggest: render ? clipName(render) : leafName(target) });
  const clean = setName.clean;
  const run = () => {
    const body = {
      source, name: clean, mode: setName.sent, start: number(fields.start), end: number(fields.end), max_frames: number(fields.cap),
      ...(render ? { render_id: render.id } : { path: target }),
    };
    act(() => (source === "video"
      ? track(t("decoding video"), (id: string) => api.build.importFrames(body, id), { stage: "import" })
      : api.build.importFrames(body)), {
      onDone: (result: Answer<"importFrameSet">) => ("cancelled" in result ? showBanner(t("stopped: nothing was added"))
        : render && fields.lane ? setMade(result) : onDone(result)),
    });
  };
  // The chips are the answer to a taken name (shared/replace_set.tsx): nothing is asked again.
  return { source, setSource, setName, chosen, setChosen, fields, made, busy, problem, folder, target, clean, run };
}

export function ImportSheet(props: ImportSheetProps): JSX.Element {
  const { render = null, onDone, onClose } = props;
  const state = useImport(props);
  const { made, busy, fields, clean, setName, target } = state;
  const { job, cancel } = useJob("import"); // the decode's card shows here, so the global strip steps aside
  if (made) {
    const back = () => onDone(made, "pick");
    return (
      <Dialog size="medium" label={t("clip to sheet")} onClose={back}>
        <DialogHeader title={t("clip to sheet")} onClose={back} />
        {/* the lane hands back the extract's set or the one it derived, each a frame set */}
        <ClipLane made={made} onOpen={(result, step) => onDone(result as FrameSet, step)} onClose={back} />
      </Dialog>
    );
  }
  const isBlocked = !target || !clean || setName.needsChoice;
  const isRunning = !!(job && job.running);
  // While a video decodes, the foot's way out stops it (the dialog is held until it ends).
  const stopLabel = isRunning && job ? (job.cancelling ? t("stopping…") : t("stop")) : undefined;
  return (
    <Dialog size="rows" label={t("import frames")} locked={busy} onClose={onClose}>
      <DialogHeader title={render ? t("extract frames from the clip") : t("import frames")} onClose={onClose} />
      <FormRows>
        {render ? <ClipFrom render={render} /> : <SourceFrom state={state} />}
        <ImportFields state={state} render={render} />
        <DialogError error={state.problem} />
      </FormRows>
      {isRunning && job && <ImportJob job={job} />}
      <DialogFoot outcome={isRunning ? t("nothing is added to the game until the decode finishes") : takenLine(setName)}
        onCancel={isRunning ? cancel : onClose} cancelLabel={stopLabel} disabled={isBlocked || busy} busy={busy && !isRunning} onCommit={state.run}
        commit={busy ? t("importing…") : render && fields.lane ? t("extract and run on") : t("import")} />
    </Dialog>
  );
}

type ImportState = ReturnType<typeof useImport>;

// Extracting a rendered clip: the clip over the rows, its prompt and seed.
function ClipFrom({ render }: { render: ImportRender }): JSX.Element {
  return (
    <div class="import-clip" aria-label={t("from the clip")} role="group">
      <Thumb item={renderRef(render.id)} lazy={false} />
      <div class="handoff-frame-text">
        <b title={render.prompt || undefined}>{render.prompt || t("no prompt recorded")}</b>
        {render.seed != null && <span class="mono hint">{t("seed {seed}", { seed: render.seed })}</span>}
      </div>
    </div>
  );
}

// Importing files: a folder or a video, browsed; the list opens on *choose…*, and a video is
// clicked in it, so the one chosen is said as the path's hint.
function SourceFrom({ state }: { state: ImportState }): JSX.Element {
  const { source, setSource, folder, chosen, setChosen } = state;
  const kind = SOURCES.find((entry) => entry.id === source)!; // every Source is in SOURCES
  const isVideo = source === "video";
  return (
    <>
      <FormRow label={t("from")} hint={tw(kind.hint)}>
        <ChipGroup className="handoff-choices" label={t("from")} value={source} onChange={setSource}
          options={SOURCES.map((entry) => [entry.id, tw(entry.label)])} />
      </FormRow>
      <FormRow label={t("path")} wide hint={isVideo ? <span title={chosen}>{chosen ? folderName(chosen) : t("choose a video")}</span> : null}>
        <FolderField folder={folder} name={t("path")} className="import-list" chosen={chosen} onFile={setChosen}
          empty={isVideo ? t("no videos or subfolders here") : t("no subfolders here")} />
      </FormRow>
    </>
  );
}

type ImportFieldsProps = { state: ImportState; render: ImportRender | null };

// Under the source: the set's name, the video's range and cap, the lane, and what a taken name does.
function ImportFields({ state, render }: ImportFieldsProps): JSX.Element {
  const { fields, setName, source } = state;
  return (
    <>
      <SetNameRow set={setName} label={t("frame set name")} />
      {source === "video" && <RangeRows fields={fields} isClip={!!render} />}
      {render && <FormRow label={t("then")}>
        <Check label={t("on to a sheet: pick, remove background, pack")} checked={fields.lane}
          title={t("each step with the knobs it was last left on; it stops at the first one that needs you")}
          // Check's change event comes from its checkbox input
          onChange={(e) => fields.setLane((e.currentTarget as HTMLInputElement).checked)} />
      </FormRow>}
      <TakenFold setName={setName} />
    </>
  );
}

// What a taken name does, under *more*: held open while the name is taken, so it is answered.
function TakenFold({ setName }: { setName: SetNameState }): JSX.Element {
  const words: Record<string, string> = { add: t("add to it"), replace: t("replace it"), new: t("new name") };
  return (
    <MoreFold summary={t("if the name is taken: {what}", { what: words[setName.mode] ?? setName.mode })} open={setName.isTaken}>
      <IfTaken name={setName.clean} isTaken={setName.isTaken} mode={setName.mode} onMode={setName.setMode} />
    </MoreFold>
  );
}

// A video's range, from and to, and the cap on its frames, a row each.
function RangeRows({ fields, isClip }: { fields: Fields; isClip: boolean }): JSX.Element {
  return (
    <>
      <FormRow label={t("range")} hint={isClip ? t("seconds of the clip to decode") : t("seconds of the video to decode")}>
        <span class="set-knob"><NumberField label={t("start")} unit="s" min={0} step={0.1} stepper={false} placeholder="0"
          value={fields.start} onInput={(e) => fields.setStart(e.currentTarget.value)} /></span>
        <span class="hint">{tc("range", "to")}</span>
        <span class="set-knob"><NumberField label={t("end")} unit="s" min={0} step={0.1} stepper={false} placeholder={t("the end")}
          value={fields.end} onInput={(e) => fields.setEnd(e.currentTarget.value)} /></span>
      </FormRow>
      <FormRow label={t("at most")} hint={t("frames kept; empty keeps all")}>
        <span class="set-knob"><NumberField label={t("max frames")} min={1} stepper={false} placeholder={t("all")}
          value={fields.cap} onInput={(e) => fields.setCap(e.currentTarget.value)} /></span>
      </FormRow>
    </>
  );
}

// The decode under way: its label, time and frames kept.
function ImportJob({ job }: { job: TrackedJob }): JSX.Element {
  return (
    <div class="import-job" role="status">
      <div class="import-job-row"><span class="jdot"></span><b>{job.label}</b><span class="grow"></span>
        <span class="mono">{clock(job.elapsed_ms)}</span></div>
      <ProgressBar job={job} />
      <div class="import-job-row hint"><span>{job.total ? t("{done} of up to {total} frames kept", { done: job.done, total: job.total }) : t("{done} frames kept", { done: job.done })}</span></div>
    </div>
  );
}
