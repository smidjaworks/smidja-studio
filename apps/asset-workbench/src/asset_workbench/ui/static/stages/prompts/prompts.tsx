// Prompts stage: an anchor and a count -> a batch of variation prompts written
// by the LLM, which the user then edits and culls; the list is saved as it is edited.
// The list is the page (prompts canvas 2026-10-31, P1B2): the writer is one line over it, its
// rules and axes folded under it, and the batch a table with a select column, a bulk bar, rows
// edited in place and the keys of the `prompts` scope.
//
// The parts: use_stage.ts puts the state together (use_batch, use_writer, use_clips, use_saved,
// use_refine_rows, use_table); writer.tsx, table.tsx and dialogs.tsx draw it.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { PromptsJob, PromptsOutcome } from "../../shared/jobpanel.js";
import { IconBookmark, IconDownload } from "../../ui/icons.js";
import { CouldNotLoad } from "../../ui/empty.js";
import { PlaceHelp } from "../../ui/place_help.js";
import { KindChip } from "../clip_sources.js";
import type { Workflow } from "../generate_tabs.js";
import { PromptsDialogs } from "./dialogs.js";
import { ideaLabel, writeItems, writeLabel } from "./prompts_model.js";
import { Bulk, PromptsTable, TableHead } from "./table.js";
import { useTableKeys } from "./use_table.js";
import { usePromptsStage } from "./use_stage.js";
import type { PromptsStageState } from "./use_stage.js";
import { Clips, KindNote, MadeFrom, Writer } from "./writer.js";

type Tabs = Answer<"getGenerateTabs">;
type StageProps = { stage: PromptsStageState };

// The writer's button: its label, its menu of modes, and whether it can go.
function writeButton(stage: PromptsStageState) {
  const { batch: { rows }, run, clips, isWriting } = stage;
  const words = { isFromPictures: clips.isFromPictures, effective: run.effective, rows: rows.length, toWrite: run.toWrite };
  return {
    label: writeLabel({ ...words, isWriting, clips: clips.clipPics.length }),
    items: writeItems({ ...words, culled: run.culled, yours: rows.filter((row) => row.yours).length, isClips: stage.shape.kind === "video" }),
    isDanger: run.effective === "replace" && rows.length > 0, canWrite: run.canWrite, isMenuDisabled: rows.length === 0 || isWriting,
    onWrite: run.runWrite, onMode: stage.setMode,
  };
}

// The writer, over the batch: what it is written from, the line, and the run going or cut off.
function WriterBody({ stage }: StageProps): JSX.Element {
  const { shape, batch, clips, line, from, job, writing } = stage;
  const madeFrom = <MadeFrom fromPrompt={from.fromPrompt} reference={batch.reference} isReferenceGone={batch.isReferenceGone}
    describeUndo={from.describeUndo} onGone={() => batch.setReferenceGone(true)} onAskAgain={() => from.openDescribing("again")}
    onUndo={from.undoDescribe} />;
  return <div class="stage-body stack">
    {shape.unread && <CouldNotLoad inline title={t("what the pipeline takes could not be read")} error={shape.unread.error} onRetry={shape.unread.retry} />}
    <KindNote shape={shape} rows={batch.rows} clips={clips} isWriting={stage.isWriting} />
    {shape.fromPictures && <Clips clips={clips} isWriting={stage.isWriting} />}
    <Writer line={line} idea={ideaLabel(line.isMusic, line.song, shape.kind, !!shape.needsPicture)} anchorRef={stage.anchorRef}
      onDescribe={() => from.openDescribing("new")} isFromPictures={clips.isFromPictures} clips={clips} shape={shape}
      toWrite={stage.run.toWrite} isRefill={stage.run.effective === "refill"} button={writeButton(stage)} madeFrom={madeFrom}
      fold={stage.folds.fold("rules")} />
    {job && <PromptsJob job={job} count={Number(line.count)} onStop={stage.cancel} />}
    {!job && writing.incomplete && <PromptsOutcome incomplete={writing.incomplete} received={batch.rows.length}
      wanted={writing.incomplete.wanted} onKeep={() => writing.setIncomplete(null)} onRetry={stage.run.generate} />}
  </div>;
}

type BatchProps = StageProps & { tabs?: Tabs | null; workflows: Workflow[]; onTabsChanged: (tabs: Tabs, step?: string) => void; onGallery: () => void };

// The batch: its head, the table and the bar over the rows selected.
function Batch({ stage, tabs, workflows, onTabsChanged, onGallery }: BatchProps): JSX.Element {
  const { batch: { rows }, rr, table, saved, dialogs, line } = stage;
  const kept = rows.filter((row) => !row.culled);
  const moreItems = [
    { id: "save-all", label: kept.length < rows.length ? t("add kept to saved prompts") : t("add all to saved prompts"),
      disabled: kept.length === 0, icon: <IconBookmark size="sm" /> },
    { id: "download", label: t("download prompts.json"), desc: t("for forge-prompts and comfy-batch"), disabled: rows.length === 0,
      icon: <IconDownload size="sm" /> },
  ];
  const context = { rows, loops: stage.refine.loops, rr, isMusic: line.isMusic, shape: stage.shape, isWriting: stage.isWriting,
    knownTags: stage.knownTags, target: line.target, rules: line.rules, onGallery, acts: stage.acts };
  return <>
    <TableHead rows={rows} rendered={rows.filter((row, i) => !row.culled && rr.states[i]?.state === "current").length}
      kept={rows.filter(stage.isKept).length} table={table} savedCount={saved.saved.total + saved.styles.length}
      isLibraryOpen={dialogs.isLibraryOpen} moreItems={moreItems} onOwn={() => dialogs.setOwnOpen(true)}
      onLibrary={() => dialogs.setLibraryOpen(!dialogs.isLibraryOpen)}
      onMore={(id) => (id === "save-all" ? saved.saveToLibrary(kept) : stage.exportFile())} />
    <PromptsTable rows={rows} table={table} rr={rr} context={context} refining={stage.refine.refining} isKept={stage.isKept}
      onOwn={() => dialogs.setOwnOpen(true)}
      bulk={table.selected.size === 0 ? null : <Bulk table={table} rr={rr} tabs={tabs} workflows={workflows} onTabsChanged={onTabsChanged} onSave={saved.saveToLibrary} />} />
  </>;
}

type PromptsStageProps = {
  pipeline: string | null | undefined;
  tabs?: Tabs | null;
  workflows?: Workflow[];
  onTabsChanged: (tabs: Tabs, step?: string) => void;
  onChanged?: (() => void) | null;
  onContinue?: () => void;
  onGallery: () => void;
};

export function PromptsStage({ pipeline, tabs, workflows = [], onTabsChanged, onChanged, onGallery }: PromptsStageProps): JSX.Element {
  const stage = usePromptsStage({ pipeline, tabs, onChanged });
  const { dialogs, table, refine, clips } = stage;
  useTableKeys({ rows: stage.batch.rows, table, rr: stage.rr, onEdit: stage.acts.startEdit, onRemove: stage.acts.removeRow,
    isActive: !dialogs.isOwnOpen && !table.removing && !dialogs.isLibraryOpen && refine.refineAt < 0
      && clips.picking === null });
  return <div class="stage prompts-stage">
    <div class="stage-head">
      <span class="stage-title">{t("write variation prompts")}</span><PlaceHelp />
      <KindChip preset={stage.shape.preset} />
    </div>
    <WriterBody stage={stage} />
    <Batch stage={stage} tabs={tabs} workflows={workflows} onTabsChanged={onTabsChanged} onGallery={onGallery} />
    <PromptsDialogs stage={stage} />
  </div>;
}
