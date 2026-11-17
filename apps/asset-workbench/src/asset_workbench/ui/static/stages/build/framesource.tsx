// "Import frames": a frame set made from files instead of renders, so the build
// half works on its own. A folder of images is copied in (natural order); a
// video is decoded into frames. Both land in the same frame-set folder the
// renders do, and the pick page opens on it. Given a rendered clip (`render`, from
// the gallery's build sprites), the sheet decodes that clip: there is nothing to
// browse, and the set is named after its prompt; "then on to a sheet" runs the clip lane
// (clip_lane.tsx) on what it extracted, and the sheet opens the build step it stopped at.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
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
import { NumberField, TextField } from "../../ui/fields.js";
import { Check } from "../../ui/toggles.js";
import { t, tw, w } from "../../lib/i18n.js";
import { useReplaceAsk } from "../../shared/replace_set.js";
import { ClipLane } from "./clip_lane.js";

type Source = "folder" | "video";
type Mode = "new" | "add" | "replace";

const SOURCES: { id: Source; label: string; pick: Source; hint: string }[] = [
  { id: "folder", label: w("a folder of images"), pick: "folder", hint: w("every image in it, in natural order (frame_2 before frame_10)") },
  { id: "video", label: w("a video"), pick: "video", hint: w("decoded into frames; set a range or a cap to keep it small") },
];
const MODES: { id: Mode; label: string }[] = [
  { id: "new", label: w("new set") },
  { id: "add", label: w("add to it") },
  { id: "replace", label: w("replace it") },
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

// The sets whose names are taken: the build page knows them; the gallery does not, so it asks.
function useTakenSets(given: Set<string> | null | undefined): Set<string> {
  const [listed, setListed] = useState<Set<string> | null>(null);
  useEffect(() => {
    if (given) return;
    api.build.sets().then((answer) => setListed(new Set(answer.sets.map((set) => set.name)))).catch(() => setListed(new Set()));
  }, []);
  return given || listed || new Set();
}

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

// What is asked: the name (suggested until typed), the mode, the range and cap, the lane.
function useImportFields(render: ImportRender | null) {
  const [name, setName] = useState("");
  const [isNamed, setNamed] = useState(false);
  const [mode, setMode] = useState<Mode>("new");
  const [start, setStart] = useState(rangeEnd(render, "start"));
  const [end, setEnd] = useState(rangeEnd(render, "end"));
  // The frame cap is remembered; the range belongs to one video.
  const [cap, setCap] = usePref("import.max_frames", "", { valid: (value) => typeof value === "string" });
  // A clip may run on to a sheet once extracted (canvas C7); remembered.
  const [lane, setLane] = usePref("import.lane", false, { valid: (value) => typeof value === "boolean" });
  const typeName = (typed: string) => { setName(typed); setNamed(true); };
  return { name, isNamed, typeName, mode, setMode, start, setStart, end, setEnd, cap, setCap, lane, setLane };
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
  const sets = useTakenSets(given);
  const [chosen, setChosen] = useState("");
  const fields = useImportFields(render);
  const [made, setMade] = useState<FrameSet | null>(null);
  const { busy, run: act } = useAction();
  const folder = useSourceFolder(source, render, setChosen);
  // A folder is chosen by being open; a video by being clicked.
  const target = render ? render.id : source === "folder" ? folder.path : chosen;
  const clean = (fields.isNamed ? fields.name : render ? clipName(render) : leafName(target)).trim();
  const run = () => {
    const body = {
      source, name: clean, mode: fields.mode, start: number(fields.start), end: number(fields.end), max_frames: number(fields.cap),
      ...(render ? { render_id: render.id } : { path: target }),
    };
    act(() => (source === "video"
      ? track(t("decoding video"), (id: string) => api.build.importFrames(body, id), { stage: "import" })
      : api.build.importFrames(body)), {
      onDone: (result: Answer<"importFrameSet">) => ("cancelled" in result ? showBanner(t("stopped: nothing was added"))
        : render && fields.lane ? setMade(result) : onDone(result)),
    });
  };
  // Replacing a set drops its picks, cutouts and hand work: asked first (shared/replace_set.tsx).
  const replaceAsk = useReplaceAsk();
  const start = () => (fields.mode === "replace" && sets.has(clean) ? replaceAsk.ask(clean, run) : run());
  return { source, setSource, sets, chosen, setChosen, fields, made, busy, folder, target, clean, run: start, replaceAsk };
}

export function ImportSheet(props: ImportSheetProps): JSX.Element {
  const { render = null, onDone, onClose } = props;
  const state = useImport(props);
  const { made, busy, fields, clean, sets, target } = state;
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
  const isTaken = sets.has(clean);
  const isBlocked = busy || !target || !clean || (isTaken && fields.mode === "new");
  const isRunning = !!(job && job.running);
  return (
    <><Dialog size="medium" label={t("import frames")} locked={busy} onClose={onClose}>
      <DialogHeader title={render ? t("extract frames from the clip") : t("import frames")} disabled={busy} onClose={onClose} />
      <div class="dialog-body handoff">
        <div class="handoff-main">
          {render ? <ClipFrom render={render} /> : <SourceFrom state={state} />}
        </div>
        <ImportSide state={state} render={render} isTaken={isTaken} />
      </div>
      {isRunning && job && <ImportJob job={job} />}
      <div class="dialog-footer">
        <span class="hint grow">{isRunning
          ? t("nothing is added to the game until the decode finishes")
          : isTaken && fields.mode === "new" ? t("that name is taken: pick add or replace, or another name") : ""}</span>
        {isRunning
          ? <button class="btn tonal" disabled={job.cancelling} onClick={cancel}>{job.cancelling ? t("stopping…") : t("stop")}</button>
          : <button class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>}
        <button class="btn filled" disabled={isBlocked} onClick={state.run}>{busy ? t("importing…") : render && fields.lane ? t("extract and run on") : t("import")}</button>
      </div>
    </Dialog>{state.replaceAsk.dialog}</>
  );
}

type ImportState = ReturnType<typeof useImport>;

// Extracting a rendered clip: the clip, its prompt and seed.
function ClipFrom({ render }: { render: ImportRender }): JSX.Element {
  return (
    <div class="handoff-field">
      <span class="card-label">{t("from the clip")}</span>
      <div class="import-clip">
        <Thumb item={renderRef(render.id)} lazy={false} />
        <div class="handoff-frame-text">
          <span class="hint" title={render.prompt || undefined}>{render.prompt || t("no prompt recorded")}</span>
          {render.seed != null && <span class="mono hint">{t("seed {seed}", { seed: render.seed })}</span>}
        </div>
      </div>
      <span class="hint">{tw(SOURCES[1].hint)}</span>
    </div>
  );
}

// Importing files: a folder or a video, browsed.
function SourceFrom({ state }: { state: ImportState }): JSX.Element {
  const { source, setSource, folder, chosen, setChosen } = state;
  const kind = SOURCES.find((entry) => entry.id === source)!; // every Source is in SOURCES
  return (
    <>
      <div class="handoff-field">
        <span class="card-label">{t("from")}</span>
        <ChipGroup className="handoff-choices" label={t("from")} value={source} onChange={setSource}
          options={SOURCES.map((entry) => [entry.id, tw(entry.label)])} />
        <span class="hint">{tw(kind.hint)}</span>
      </div>
      <FolderField folder={folder} open className="import-list" chosen={chosen} onFile={setChosen}
        empty={source === "video" ? t("no videos or subfolders here") : t("no subfolders here")} />
    </>
  );
}

type ImportSideProps = { state: ImportState; render: ImportRender | null; isTaken: boolean };

// The side: the set's name, what a taken name does, the video's range, the lane, the path.
function ImportSide({ state, render, isTaken }: ImportSideProps): JSX.Element {
  const { fields, clean, source, target } = state;
  const shownName = fields.isNamed ? fields.name : render ? clipName(render) : leafName(target);
  return (
    <div class="handoff-side">
      <div class="handoff-field">
        <span class="card-label">{t("frame set name")}
          <span class={"handoff-free" + (isTaken ? " taken" : "")}>{clean ? (isTaken ? t("taken") : t("free")) : ""}</span></span>
        <TextField bare label={t("frame set name")} value={shownName}
          onInput={(e) => fields.typeName(e.currentTarget.value)} />
      </div>
      <div class="handoff-field">
        <span class="card-label">{t("if the name is taken")}</span>
        <ChipGroup className="handoff-choices" label={t("if the name is taken")} value={fields.mode} onChange={fields.setMode}
          options={MODES.map((entry) => [entry.id, tw(entry.label)])} />
      </div>
      {source === "video" && <RangeFields fields={fields} />}
      {render && <div class="handoff-field">
        <span class="card-label">{t("then")}</span>
        <Check label={t("on to a sheet: pick, remove background, pack")} checked={fields.lane}
          title={t("each step with the knobs it was last left on; it stops at the first one that needs you")}
          // Check's change event comes from its checkbox input
          onChange={(e) => fields.setLane((e.currentTarget as HTMLInputElement).checked)} />
      </div>}
      {!render && <div class="path" title={target}>{target || (source === "video" ? t("choose a video") : t("open the folder to use"))}</div>}
    </div>
  );
}

// A video's range, and the cap on its frames.
function RangeFields({ fields }: { fields: Fields }): JSX.Element {
  return (
    <div class="handoff-field">
      <span class="card-label">{t("range (optional)")}</span>
      <div class="handoff-choices handoff-range">
        <NumberField label={t("start")} unit="s" min={0} step={0.1} stepper={false} placeholder="0"
          value={fields.start} onInput={(e) => fields.setStart(e.currentTarget.value)} />
        <NumberField label={t("end")} unit="s" min={0} step={0.1} stepper={false} placeholder={t("the end")}
          value={fields.end} onInput={(e) => fields.setEnd(e.currentTarget.value)} />
        <NumberField label={t("max frames")} min={1} stepper={false} placeholder={t("all")}
          value={fields.cap} onInput={(e) => fields.setCap(e.currentTarget.value)} />
      </div>
    </div>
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
