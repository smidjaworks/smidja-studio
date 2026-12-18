// "prompts…" (make.tsx, idea board canvas 2026-10-25, M): what the writer reads of a group or a
// selection (its pictures described first, its notes, its colours, its relations, the board's loose
// notes), how many prompts, for which pipeline and into which tab. The tab is opened (or made)
// first, the writer writes into it, and the prompts are kept there. A tab made for a writer that
// then failed or was stopped is closed again, as the recipe's step does: no empty tab is left.
// A reload in the middle cuts the writer off (the server stops it), so the tab made for it is
// noted while it works and closed by the page that loads next.
//
// A session dialog (state/dialog_sessions.ts), opened with `openBoardPrompts`: what the writer reads
// is taken from the board as it was when opened. The writing is a task (state/dialog_tasks.ts), so
// the dialog can be closed under it: the link lands on the board when it ends either way, and the
// dialog opened again from the jobs pill says what was written.

import type { JSX } from "preact";
import { useEffect, useRef } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { Check } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { Captioned, NumberField } from "../../ui/fields.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { useProgress } from "../../state/progress.js";
import { openDialog, useSessionState } from "../../state/dialog_sessions.js";
import { noteUndo, registerUndo, useTask } from "../../state/dialog_tasks.js";
import type { TaskReport } from "../../state/dialog_tasks.js";
import { kindOf } from "../../shared/pipeline_kind.js";
import { targetModelOf } from "../../lib/media.js";
import type { Workflow } from "../../shared/pipelines_model.js";
import type { MadeLink } from "./model.js";
import { describePictures, isCancelled } from "./make.js";
import type { GenerateTabs, Track } from "./make.js";
import { describedOf, ideaOf } from "./making.js";
import type { Parts } from "./making.js";
import { t, tn } from "../../lib/i18n.js";
import { ModelNotice } from "../../shared/model_status.js";

const MAX_COUNT = 50;

type ReadKey = "pictures" | "notes" | "colours" | "relations" | "loose";
type Reads = Record<ReadKey, boolean>;

const pipelinesOf = (workflows: ReadonlyArray<Workflow>): Workflow[] => workflows.filter((workflow) => workflow.type !== "text");
const titleOfPipeline = (workflow: { title?: string | null; name?: string; ref: string }): string =>
  (workflow.title || workflow.name || workflow.ref).replace(/\.json$/, "");

export const BOARD_PROMPTS = "board-prompts";
// A tab made for a writer a reload then cut off: closed by the page loaded next.
registerUndo(BOARD_PROMPTS, (tabId) => api.generate.closeTab(tabId));
// What the dialog is opened with: the scope's name, how many things it holds, what the writer may read.
export type PromptsOpen = { name: string; things: number; parts: Parts };
// The board's side, while it is shown: generate's tabs and pipelines, a link kept on what it was
// made from once written, and what follows when the dialog is done.
export type PromptsLive = {
  tabs: GenerateTabs | null;
  workflows: ReadonlyArray<Workflow>;
  onWritten: (link: MadeLink, answer: GenerateTabs) => void;
  onFinish: (link: MadeLink, thenOpen: boolean) => void;
};
// Where the dialog had got: the ticks, how many, into which tab, for which pipeline; the step the
// writer is on, and what it wrote.
type PromptsSession = {
  read: Reads; count: string | number; into: string; pipeline: string; step: string; thenOpen: boolean; made: MadeLink | null;
};

export function openBoardPrompts(key: string, open: PromptsOpen, live: PromptsLive): void {
  openDialog(BOARD_PROMPTS, key, open, live);
}

export type PromptsDialogProps = { sessionId: string; open: PromptsOpen; live: PromptsLive | null; onDone: () => void; onClose: () => void };

// The parts the writer reads, each a tick with what it holds.
function readsOf(parts: Parts): [ReadKey, string][] {
  const notes = parts.notes.length === 1
    ? t("the note: \"{text}…\"", { text: parts.notes[0].text.trim().slice(0, 40) }) : tn(parts.notes.length, "{n} note", "{n} notes");
  const rows: [ReadKey, string | false][] = [
    ["pictures", parts.pictures.length > 0 && tn(parts.pictures.length, "{n} picture, described first", "{n} pictures, described first")],
    ["notes", parts.notes.length > 0 && notes],
    ["colours", parts.colours.length > 0 && tn(parts.colours.length, "{n} colour, as the palette", "{n} colours, as the palette")],
    ["relations", parts.relations.length > 0 && tn(parts.relations.length, "{n} relation", "{n} relations")],
    ["loose", parts.loose.length > 0 && t("the board's loose notes ({n})", { n: parts.loose.length })],
  ];
  return rows.filter((row): row is [ReadKey, string] => !!row[1]);
}

type WriteOptions = { parts: Parts; read: Reads; name: string; into: string; pipeline: string; count: number; target: string };

// What the writer is handed besides its options: how its jobs are followed, how the request is
// given up, and where the dialog shows the step it is on.
type Writing = { track: Track; signal: AbortSignal; setStep: (step: string) => void };

// The prompts written: the pictures described, the tab opened (or made), the writer's prompts kept;
// the made link, the tabs as they now are, or null when the person took it off the line. A tab
// made for it is closed again when nothing was written into it.
async function writePrompts(writing: Writing, options: WriteOptions): Promise<[MadeLink, GenerateTabs] | null> {
  const { parts, read, into, pipeline } = options;
  const { track, signal, setStep } = writing;
  setStep(read.pictures && parts.pictures.length ? t("describing the pictures…") : t("writing…"));
  const said = read.pictures ? await describePictures(track, parts.pictures, signal) : {};
  signal.throwIfAborted();
  // The tab is opened (or made) first: the writer writes into the active one.
  const tabs = into === "new" ? await api.generate.newTab("blank", { pipeline }) : await api.generate.openTab(into);
  const closeNew = async (): Promise<void> => { if (into === "new") await api.generate.closeTab(tabs.active).catch(() => {}); }; // a tab left open is only an empty tab
  const written = into === "new" ? noteUndo(BOARD_PROMPTS, tabs.active) : () => {};
  const link = await writeInto(tabs.active, said, writing, options).catch(async (error) => { await closeNew(); throw error; }).finally(written);
  if (!link) await closeNew();
  return link && [link, tabs];
}

// The writer's prompts written into tab `tabId`, the open one, and kept; null when taken off the line.
async function writeInto(tabId: string, said: Record<string, string>, { track, signal, setStep }: Writing, options: WriteOptions): Promise<MadeLink | null> {
  const { parts, read, name, into, count, target } = options;
  setStep(t("writing…"));
  const existing = into === "new" ? null : (await api.prompts.read()).prompts;
  const idea = ideaOf({
    name,
    notes: [...(read.notes ? parts.notes : []), ...(read.loose ? parts.loose : [])],
    described: describedOf(parts.pictures, said),
    relations: read.relations ? parts.relations : [],
    colours: read.colours ? parts.colours : [],
    colourNames: parts.colourNames,
  });
  // The body leaves out axes and temperature; the server fills their defaults (hence the cast).
  const answer = await track(tn(count, "writing {n} prompt from the board", "writing {n} prompts from the board"),
    (id) => api.prompts.generate({ idea, count, target_model: target, existing } as BodyOf<"writePrompts">, id, signal), { stage: "prompts", tab: tabId });
  if (isCancelled(answer)) return null;
  await api.prompts.save();
  return { kind: "prompts", label: tn(answer.added, "{n} prompt · tab {tab}", "{n} prompts · tab {tab}", { tab: tabId }), tab: tabId };
}

// `track`, with each job it starts followed by the task: the task's strip counts with it.
const followedBy = (track: Track, report: TaskReport): Track =>
  ((label: string, call: (id: string) => unknown, options?: object) =>
    track(label, (id) => { report.follow(id); return call(id); }, options)) as Track;

// Why it cannot write yet.
function whyNot(hasAnything: boolean, into: string, pipeline: string, tab: { pipeline?: string | null } | undefined): string {
  return !hasAnything ? t("there is nothing here to write from")
    : into === "new" && !pipeline ? t("choose a pipeline: there is none yet")
    : tab && !tab.pipeline ? t("that tab has no pipeline yet") : "";
}

// What the dialog holds (in its session): the ticks, how many, into which tab, for which pipeline;
// why it cannot write yet, and the write, a task that outlives the dialog.
function usePromptsDialog({ sessionId, open: opened, live }: PromptsDialogProps) {
  const track = useProgress();
  const task = useTask(sessionId);
  const { parts, name } = opened;
  const pipelines = pipelinesOf(live?.workflows || []);
  const open = live?.tabs?.tabs || [];
  const active = open.find((tab) => tab.id === live?.tabs?.active);
  const { state, update } = useSessionState<PromptsSession>(sessionId, () => ({
    read: { pictures: parts.pictures.length > 0, notes: true, colours: true, relations: true, loose: false },
    count: 6, into: "new", pipeline: active?.pipeline || pipelines[0]?.ref || "", step: "", thenOpen: false, made: null,
  }));
  const { read, count, into, pipeline } = state;
  const tab = open.find((each) => each.id === into);
  const chosen = pipelines.find((workflow) => workflow.ref === (tab ? tab.pipeline : pipeline));
  const target = targetModelOf(kindOf(chosen?.type)) || "qwen";
  const hasAnything = !!((read.pictures && parts.pictures.length) || (read.notes && parts.notes.length) ||
    (read.colours && parts.colours.length) || (read.relations && parts.relations.length) || (read.loose && parts.loose.length) || name);
  const howMany = Math.max(1, Math.min(MAX_COUNT, Number(count) || 1));
  const write = (thenOpen: boolean) => {
    update({ thenOpen, made: null });
    const writing = (report: TaskReport): Writing => ({ track: followedBy(track, report), signal: report.signal, setStep: (step) => update({ step }) });
    task.start(t("the writer"), (report) => writePrompts(writing(report), { parts, read, name, into, pipeline, count: howMany, target }), (made) => {
      if (!made) return;
      live?.onWritten(made[0], made[1]);
      update({ made: made[0] });
    });
  };
  return {
    parts, name, pipelines, open, state, update, target, howMany, write,
    busy: task.busy, problem: task.problem, why: whyNot(hasAnything, into, pipeline, tab),
  };
}

type PromptsState = ReturnType<typeof usePromptsDialog>;

// How many, into which tab, and (a new one) for which pipeline.
function PromptsWhere({ dialog }: { dialog: PromptsState }): JSX.Element {
  const { open, pipelines, busy, update } = dialog;
  const { count, into, pipeline } = dialog.state;
  const tabOptions: Choice[] = [["new", t("a new tab")], ...open.map((one): Choice => [one.id, t("tab {id}", { id: one.id }),
    one.pipeline ? titleOfPipeline(pipelines.find((workflow) => workflow.ref === one.pipeline) || { ref: one.pipeline }) : t("no pipeline")])];
  return (
    <div class="bd-make-row">
      <NumberField label={t("how many")} value={count} min={1} max={MAX_COUNT} disabled={busy} onInput={(e) => update({ count: e.currentTarget.value })} />
      <Captioned label={t("into")}>
        <SelectBox label={t("into tab")} value={into} disabled={busy} options={tabOptions}
          onChange={(e) => update({ into: e.currentTarget.value })} /></Captioned>
      {into === "new" && <Captioned label={t("for")} className="grow">
        <SelectBox label={t("pipeline")} value={pipeline} disabled={busy || !pipelines.length} placeholder={t("no pipelines yet")}
          options={pipelines.map((workflow): Choice => [workflow.ref, titleOfPipeline(workflow)])} onChange={(e) => update({ pipeline: e.currentTarget.value })} /></Captioned>}
    </div>
  );
}

// What was written while the dialog was open ends it as it always did (the tab opened, or a
// toast); written while it was closed, it waits here to be seen.
function useFinish(dialog: PromptsState, live: PromptsLive | null, onDone: () => void): (thenOpen: boolean) => void {
  const { made, thenOpen } = dialog.state;
  const sawBusy = useRef(false);
  if (dialog.busy) sawBusy.current = true;
  const finish = (open: boolean): void => {
    if (!made) return;
    onDone();
    live?.onFinish(made, open);
  };
  useEffect(() => { if (made && sawBusy.current) finish(thenOpen); }, [made]);
  return finish;
}

function PromptsFooter({ dialog, finish, onClose }: { dialog: PromptsState; finish: (thenOpen: boolean) => void; onClose: () => void }): JSX.Element {
  const { busy, why, write } = dialog;
  const { step, made } = dialog.state;
  if (made) {
    return (
      <div class="dialog-footer">
        <span class="hint grow">{t("wrote {what}; they wait in generate", { what: made.label })}</span>
        <button type="button" class="btn text" onClick={() => finish(false)}>{t("close")}</button>
        <button type="button" class="btn filled" onClick={() => finish(true)}>{t("open in generate →")}</button>
      </div>
    );
  }
  return (
    <div class="dialog-footer">
      <span class="hint grow">{busy ? t("{step} close this and it goes on; the title bar says when it is ready", { step }) : why}</span>
      <button type="button" class="btn text" onClick={onClose}>{busy ? t("close") : t("cancel")}</button>
      <button type="button" class="btn tonal" disabled={busy || !!why} onClick={() => write(false)}>{t("write, stay here")}</button>
      <button type="button" class="btn filled" disabled={busy || !!why} aria-busy={busy} onClick={() => write(true)}>{t("write, open in generate →")}</button>
    </div>
  );
}

export function PromptsDialog(props: PromptsDialogProps): JSX.Element {
  const { open } = props;
  const dialog = usePromptsDialog(props);
  const finish = useFinish(dialog, props.live, props.onDone);
  // Closed under the writer it goes on; with prompts written it is done; else it is forgotten.
  const onClose = dialog.busy ? props.onClose : dialog.state.made ? () => finish(false) : props.onDone;
  const { parts, name, state, update, busy, problem, target, howMany } = dialog;
  const { read } = state;
  const isHeld = busy || !!state.made;
  const reads = readsOf(parts);
  const prompts = tn(howMany, "{n} prompt", "{n} prompts");
  return (
    <Dialog label={t("prompts from the board")} size="form" className="bd-make-dialog" onClose={onClose}>
      <DialogHeader title={t("prompts from {what}", { what: name || tn(open.things, "{n} thing", "{n} things") })} onClose={onClose} />
      <div class="dialog-body bd-make">
        <ModelNotice what={t("writing prompts")} />
        <div class="handoff-field"><span class="field-cap">{t("the writer reads")}</span>
          {reads.length ? reads.map(([key, label]) => <Check key={key} label={label} checked={read[key]} disabled={isHeld}
            onChange={() => update((was) => ({ read: { ...was.read, [key]: !was.read[key] } }))} />)
            : <span class="hint">{t("only the name: put notes or pictures in it first")}</span>}
        </div>
        <PromptsWhere dialog={{ ...dialog, busy: isHeld }} />
        <span class="hint">{read.pictures && parts.pictures.length ? t("Each picture is described by the describe pipeline, then the writer writes {prompts} for {target}; they wait in the tab's prompts step.", { prompts, target })
          : t("The writer writes {prompts} for {target}; they wait in the tab's prompts step.", { prompts, target })}</span>
        <DialogError error={problem} />
      </div>
      <PromptsFooter dialog={dialog} finish={finish} onClose={onClose} />
    </Dialog>
  );
}
