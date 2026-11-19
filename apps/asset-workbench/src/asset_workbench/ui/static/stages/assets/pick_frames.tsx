// Pick frames… on a clip (build places rethink canvas 2026-11-17, P). As the dialog opens, the
// clip's frames (its range, when the player handed one over) are read into a new frame set: every
// frame, its version 1. The pick page chooses among them inside the dialog, and *make* saves the
// picks as the set's next version, names it, and opens edit on it. *cancel* removes the set the
// dialog made. When a set was made from this clip before, the foot offers picking into that one
// instead: a new version of it, picked from its own frames. A name already taken is answered by
// the chips every set-making dialog has (`IfTaken`): the picks are added to that set or replace
// it (a copy of the picks, `current`), and the set read from the clip goes.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import * as buildApi from "../build/api.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useBanner } from "../../ui/banner.js";
import { useJob, useJobs, useProgress } from "../../state/progress.js";
import type { Track } from "../../state/progress_context.js";
import { TextField } from "../../ui/fields.js";
import { Loading } from "../../ui/empty.js";
import { IfTaken, modeFor } from "../../shared/replace_set.js";
import type { SetMode } from "../../shared/replace_set.js";
import { loadPage } from "../build/build_host.js";
import type { Page } from "../build/build_host.js";
import { clipName } from "../build/framesource.js";
import type { ImportRender } from "../build/framesource.js";
import { t, tn } from "../../lib/i18n.js";

type PickStageFolder = { input: string; revision: string; count: number };
// The set the picks go into: the one the dialog made (`made`), or one made from the clip before.
type Target = { name: string; made: boolean };
type FrameSets = Answer<"listFrameSets">["sets"];

// A name not taken yet: the clip's, then -2, -3…
function freeName(base: string, taken: Set<string>): string {
  let name = base;
  for (let n = 2; taken.has(name); n++) name = `${base}-${n}`;
  return name;
}

// The open set's pick folder, as the build page hands it to the pick page.
async function pickFolder(): Promise<PickStageFolder | null> {
  const state = await api.build.state();
  return state.stages ? (state.stages.pick as unknown as PickStageFolder) : null;
}

type Reading = { track: Track; isGone: () => boolean; onJob: (id: string | null) => void };

// The clip decoded into a new set under a free name, and the sets after it; null when the decode
// was stopped, or the dialog closed before it began. `onJob` hears the decode's job id while it
// runs, and null once it is over.
async function readClip(render: ImportRender, { track, isGone, onJob }: Reading): Promise<{ name: string; sets: FrameSets } | null> {
  const before = (await api.build.sets()).sets;
  if (isGone()) return null;
  const name = freeName(clipName(render), new Set(before.map((set) => set.name)));
  const range = render.range && render.range.label ? render.range : null;
  const body = { source: "video" as const, name, mode: "new" as const, render_id: render.id, start: range ? range.start ?? null : null, end: range ? range.end ?? null : null };
  try {
    const result = await track(t("decoding video"), (id: string) => { onJob(id); return api.build.importFrames(body, id); }, { stage: "import" });
    if ("cancelled" in result) return null;
    return { name: result.name, sets: (await api.build.sets()).sets };
  } finally { onJob(null); }
}

// The clip read into a set as the dialog opens; the sets made from the same clip before. Closed
// while it reads, the decode is stopped, and a set it made all the same is removed.
function useClipSet(render: ImportRender, onClose: () => void) {
  const showBanner = useBanner();
  const track = useProgress();
  const cancelJob = useRef(useJobs().cancel);
  const gone = useRef(false);
  const decoding = useRef<string | null>(null);
  const [target, setTarget] = useState<Target | null>(null);
  const [stage, setStage] = useState<PickStageFolder | null>(null);
  const [earlier, setEarlier] = useState<string[]>([]);
  const [taken, setTaken] = useState<Set<string>>(new Set());
  const read = async () => {
    const made = await readClip(render, { track, isGone: () => gone.current, onJob: (id) => { decoding.current = id; } });
    if (gone.current) { if (made) await api.build.remove(made.name); return; }
    if (!made) { onClose(); return; }
    const origin = made.sets.find((set) => set.name === made.name)?.origin;
    setTaken(new Set(made.sets.map((set) => set.name).filter((each) => each !== made.name)));
    setEarlier(origin ? made.sets.filter((set) => set.origin === origin && set.name !== made.name).map((set) => set.name) : []);
    setTarget({ name: made.name, made: true });
    const folder = await pickFolder();
    if (!gone.current) setStage(folder);
  };
  useEffect(() => {
    read().catch((error: Error) => { showBanner.error(error); if (!gone.current) onClose(); });
    return () => { gone.current = true; if (decoding.current) cancelJob.current(decoding.current); };
  }, []);
  // Picking into a set made from this clip before: the one just made goes, that one opens.
  const into = async (name: string) => {
    if (target && target.made) await api.build.remove(target.name);
    await api.build.open(name);
    setTarget({ name, made: false });
    setStage(await pickFolder());
  };
  return { target, stage, earlier, taken, into: (name: string) => { into(name).catch(showBanner.error); } };
}

// The picks saved into the set read from the clip, then that set named: renamed to a free name,
// or, on a taken one, copied into it (added or replacing) and itself removed.
async function makeSet(target: Target, name: string, mode: SetMode, picks: number[]): Promise<void> {
  await buildApi.pick.save(picks);
  if (!target.made) return;
  if (mode !== "new") {
    await api.build.duplicate({ name, source: target.name, mode, current: true });
    await api.build.remove(target.name);
  } else if (name !== target.name) await api.build.rename(target.name, name);
}

type PickFramesProps = {
  render: ImportRender & { prompt?: string | null };
  // As a set built elsewhere is handed on (the shell's built): its name, its frames, any notes.
  onDone: (result: { name: string; frames: unknown[]; notes: string[] }, then: string) => void;
  onClose: () => void;
};

export function PickFramesDialog({ render, onDone, onClose }: PickFramesProps): JSX.Element {
  const showBanner = useBanner();
  const { job, cancel } = useJob("import");
  const [Pick, setPick] = useState<Page | null>(null);
  const [picks, setPicks] = useState<number[]>([]);
  const [typed, setTyped] = useState<string | null>(null);
  const [mode, setMode] = useState<SetMode>("new");
  const [busy, setBusy] = useState(false);
  const leave = (made: Target | null) => { if (made && made.made) api.build.remove(made.name).catch(showBanner.error); onClose(); };
  const clip = useClipSet(render, () => onClose());
  useEffect(() => { loadPage("pick").then((page) => setPick(() => page)).catch(showBanner.error); }, []);
  const { target, stage } = clip;
  const isReading = !stage && !!(job && job.running);
  // Escape (or the header's ×) while the clip is read stops it, as the foot's stop does.
  const close = () => { if (isReading) cancel(); if (target) leave(target); else onClose(); };
  const name = target && target.made ? (typed ?? target.name).trim() : target ? target.name : "";
  const isTaken = !!target && target.made && clip.taken.has(name);
  const make = async () => {
    if (!target) return;
    setBusy(true);
    try {
      await makeSet(target, name, modeFor(isTaken, mode), picks);
      onDone({ name, frames: picks, notes: [] }, "edit");
    } catch (error) { showBanner.error(error as Error); setBusy(false); }
  };
  const title = t("pick frames from {what}", { what: render.range && render.range.label ? render.range.label : t("the clip") });
  return (
    <Dialog size="large" wide className="pick-frames" label={title} locked={busy} onClose={close}>
      <DialogHeader title={title} onClose={close}>
        {stage && <span class="hint mono">{tn(stage.count, "{n} frame", "{n} frames")}</span>}
      </DialogHeader>
      <div class="dialog-body pick-frames-body">
        <PickFramesInto target={target} name={name} isTaken={isTaken} mode={mode} earlier={clip.earlier} busy={busy}
          onName={setTyped} onMode={setMode} onInto={clip.into} />
        <div class="pick-frames-page">{!stage || !Pick
          ? <Loading>{job && job.running ? t("reading the clip's frames…") : t("opening the frames…")}</Loading>
          : <div class="build-scope"><Pick key={`${stage.input}@${stage.revision}`} stage={stage} setName={target?.name} onPicks={setPicks} /></div>}</div>
      </div>
      <PickFramesFoot target={target} name={name} isBlocked={isTaken && mode === "new"} count={picks.length} busy={busy}
        isReading={isReading} onMake={make} onCancel={() => (isReading ? cancel() : leave(target))} />
    </Dialog>
  );
}

type IntoProps = {
  target: Target | null; name: string; isTaken: boolean; mode: SetMode; earlier: string[]; busy: boolean;
  onName: (name: string) => void; onMode: (mode: SetMode) => void; onInto: (name: string) => void;
};

// Over the frames: the set the picks go into (named here when it is new, with what a taken name
// means), or a set made from this clip before to pick into instead.
function PickFramesInto({ target, name, isTaken, mode, earlier, busy, onName, onMode, onInto }: IntoProps): JSX.Element | null {
  if (!target) return null;
  if (!target.made) return <div class="pick-frames-into"><span class="hint">{t("into {name}, as its next version", { name: target.name })}</span></div>;
  return (
    <div class="pick-frames-into">
      <TextField label={t("into")} value={name} maxLength={64} ariaLabel={t("frame set name")} disabled={busy}
        onInput={(event) => onName(event.currentTarget.value)} />
      <span class="hint">{isTaken ? t("that name is taken") : t("a new frame set")}</span>
      <IfTaken name={name} isTaken={isTaken} mode={mode} onMode={onMode} />
      {earlier.map((each) => <button key={each} type="button" class="btn text small" disabled={busy}
        onClick={() => onInto(each)}>{t("or a new version of {name}", { name: each })}</button>)}
    </div>
  );
}

type FootProps = {
  target: Target | null; name: string; isBlocked: boolean; count: number; busy: boolean; isReading: boolean;
  onMake: () => void; onCancel: () => void;
};

// The foot: cancel (stop, while the clip is read), and make (waiting while a taken name is on
// *new name*).
function PickFramesFoot({ target, name, isBlocked, count, busy, isReading, onMake, onCancel }: FootProps): JSX.Element {
  return (
    <div class="dialog-footer">
      <span class="hint grow">{target && target.made ? t("cancel removes the set read from the clip") : ""}</span>
      <button type="button" class="btn text" disabled={busy} onClick={onCancel}>{isReading ? t("stop") : t("cancel")}</button>
      <button type="button" class="btn filled" disabled={busy || !target || !count || !name || isBlocked} onClick={onMake}>
        {target ? tn(count, "make {name} · {n} frame", "make {name} · {n} frames", { name }) : t("make the set")}</button>
    </div>
  );
}
