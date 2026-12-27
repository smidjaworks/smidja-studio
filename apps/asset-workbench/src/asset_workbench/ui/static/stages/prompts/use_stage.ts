// The prompts step's state, put together (prompts.tsx): the batch and its sync, the writer's line
// and runs, the pictures for clip prompts, the saved prompts, rendering, the refine loops, the
// table, what the anchor was made from, and the dialogs open.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { useBanner } from "../../ui/banner.js";
import { useFolds } from "../../ui/fold_section.js";
import { useJob } from "../../state/progress.js";
import { useRenderHost } from "../../shared/render_host.js";
import { useRowRender } from "../../shared/row_render.js";
import { useCopy } from "../../shared/use_copy.js";
import { saveBlob } from "../../lib/download.js";
import * as api from "../../lib/api.js";
import { usePipelineShape } from "../clip_sources.js";
import { openDescribe } from "./describe_dialog.js";
import type { Described } from "./describe_dialog.js";
import type { RowActs } from "./batch_row.js";
import type { OwnRow } from "./own_prompts_model.js";
import { effectiveMode, folded, tagsOf } from "./prompts_model.js";
import type { BatchRow, DescribeUndo, WriteMode } from "./prompts_model.js";
import { leftEditing, startEditing, updateAt, withEdited, withOld, withOwn, withPicture } from "./rows_model.js";
import { useBatchRows, useBatchSync } from "./use_batch.js";
import { useOffered } from "./use_offer.js";
import type { Offered } from "./use_offer.js";
import type { BatchRows } from "./use_batch.js";
import { useClipPictures, useWriteClips } from "./use_clips.js";
import { useRefineRows } from "./use_refine_rows.js";
import { useSaved } from "./use_saved.js";
import { useTable } from "./use_table.js";
import { placeFor, useRewrite, useRowRemoval, useUndo, useWriterLine, useWriting } from "./use_writer.js";
import type { WriterLine } from "./use_writer.js";

type Tabs = Answer<"getGenerateTabs">;

// The prompts step on screen now, which a describe dialog inserts into: the dialog may outlive the
// step that opened it (left for the jobs page and come back to), so it asks for the step shown.
let shownStep: { current: (described: Described) => void } | null = null;

// What the anchor was made from: a prompt of the batch ("write variations of this one"; page-only)
// or a picture described, and the one-step undo either leaves. Lines the model read off a picture
// go in as the subject to the anchor and the way it is drawn to the rules, after what was written.
function useAnchorFrom(line: WriterLine, batch: BatchRows, openRules: () => void) {
  const showBanner = useBanner();
  const [fromPrompt, setFromPrompt] = useState<string | null>(null);
  // The library prompt the anchor came from, so the variations written from it are filed under it.
  const [fromLibrary, setFromLibrary] = useState<string | null>(null);
  const [describeUndo, setDescribeUndo] = useState<DescribeUndo | null>(null);
  // The describe dialog (the shell draws it: it may outlive this step): inserting is the step's
  // shown now, as it is now, and only while one is.
  const insert = useRef<(described: Described) => void>(() => {});
  useEffect(() => {
    shownStep = insert;
    return () => { if (shownStep === insert) shownStep = null; };
  }, []);
  // "new" opens on the picker, "again" on the stored picture.
  const openDescribing = (which: "new" | "again"): void => openDescribe(which === "again" ? batch.reference : null,
    { onInsert: (described) => shownStep?.current(described), isShown: () => shownStep !== null });
  const keepUndo = () => setDescribeUndo({ anchor: line.anchor, rules: line.rules, reference: batch.reference, fromPrompt });
  const takeRow = (row: BatchRow) => {
    keepUndo();
    line.setAnchor(row.prompt);
    setFromPrompt(t("your prompt “{name}”", { name: row.label }));
    setFromLibrary(row.from_library || null);
  };
  const insertDescribed = ({ anchor: forAnchor, rules: forRules, replaceAnchor, source }: Described) => {
    keepUndo();
    if (forAnchor.length) {
      const head = replaceAnchor ? "" : line.anchor.trim().replace(/[\s,]+$/, "");
      line.setAnchor([head, forAnchor.join(", ")].filter(Boolean).join(", "));
    }
    // The rules fold opens to show the lines that went into it.
    if (forRules.length) { line.setRules([line.rules.trim(), ...forRules].filter(Boolean).join("\n")); openRules(); }
    if (source.image) { batch.setReference(source.image); batch.setReferenceGone(false); }
    setFromPrompt(null);
    showBanner.done(tn(forAnchor.length + forRules.length, "inserted {n} line from {name}", "inserted {n} lines from {name}", { name: source.name }));
  };
  insert.current = insertDescribed;
  const undoDescribe = () => {
    if (!describeUndo) return;
    line.setAnchor(describeUndo.anchor);
    line.setRules(describeUndo.rules);
    batch.setReference(describeUndo.reference);
    setFromPrompt(describeUndo.fromPrompt);
    setDescribeUndo(null);
  };
  return { fromPrompt, parent: fromPrompt && fromLibrary ? fromLibrary : null, describeUndo, openDescribing,
    takeRow, insertDescribed, undoDescribe };
}

// `knownTab` is `tab` once the tabs are read, and undefined before: only then may a save name it.
type StageOptions = { pipeline: string | null | undefined; tab: string; knownTab: string | undefined; onChanged?: (() => void) | null };

// The batch, the writer and what it writes from, and how the batch reaches the server.
function useStageCore({ pipeline, tab, knownTab, onChanged }: StageOptions) {
  // A write belongs to the tab it was started in: another tab's prompts are neither hidden nor held by it.
  const { job, cancel } = useJob("prompts", { tab });
  const folds = useFolds("prompts.folds");
  // The chosen pipeline decides how prompts are started: words for pictures, pictures for clips.
  const shape = usePipelineShape(pipeline);
  const line = useWriterLine(shape);
  const batch = useBatchRows();
  const from = useAnchorFrom(line, batch, () => folds.openFold("rules"));
  const writing = useWriting({ batch, line, tab, parent: from.parent, onChanged });
  const isWriting = writing.isBusy || !!job;
  // What a row handed to the step says once it is one (use_offer.ts), set by usePromptsStage.
  const offered = useRef<Offered | null>(null);
  const sync = useBatchSync(batch, { tab: knownTab, isWriting, onChanged, offered, onRead: (state) => {
    line.takeRequest(state);
    if (state.request?.image) batch.setReference(state.request.image);
  } });
  const clips = useClipPictures(shape);
  const setUndo = useUndo(batch.setRows);
  const removeRow = useRowRemoval(batch);
  return { job, cancel, folds, shape, line, batch, from, writing, isWriting, sync, clips, setUndo, removeRow, offered };
}

type StageCore = ReturnType<typeof useStageCore>;

// What the writer's button does: the line's prompts in the mode chosen, or the clip prompts.
function useGenerate(core: StageCore, mode: WriteMode, tab: string, onChanged?: (() => void) | null) {
  const { batch, line, clips, writing, setUndo } = core;
  const { rows } = batch;
  const effective = effectiveMode(mode, rows, clips.isFromPictures);
  const culled = rows.filter((row) => row.culled).length;
  const toWrite = effective === "refill" ? culled : Number(line.count);
  const writeClips = useWriteClips({ batch, clips, writing, line, isReplacing: effective === "replace", tab, setUndo, onChanged });
  const generate = () => {
    const previous = rows;
    const label = effective === "replace" ? t("writing prompts") : effective === "refill" ? t("refilling culled prompts") : t("adding prompts");
    writing.write({ asked: toWrite, keep: effective !== "replace", label, place: placeFor(effective),
      after: effective !== "replace" ? undefined : () => {
        if (previous.length) setUndo({ rows: previous, sync: true, message: tn(previous.length, "Replaced {n} prompt with a new batch", "Replaced {n} prompts with a new batch") });
      } });
  };
  const runWrite = () => (clips.isFromPictures ? writeClips(clips.clipPics) : generate());
  const canWrite = !core.isWriting && (clips.isFromPictures ? clips.clipPics.length > 0 : !!line.anchor.trim() && toWrite > 0);
  return { effective, culled, toWrite, generate, runWrite, canWrite };
}

type RowActsInput = {
  core: StageCore;
  table: ReturnType<typeof useTable>;
  refine: ReturnType<typeof useRefineRows>;
  saved: ReturnType<typeof useSaved>;
  rewrite: (at: number) => void;
  variationsOf: (at: number) => void;
};

// What a row does, by name (batch_row.tsx). Culling and the open parts of a row are client-only;
// they ride on the row objects and are stripped before a batch is sent back to the server.
function rowActsOf({ core, table, refine, saved, rewrite, variationsOf }: RowActsInput, copyRow: (prompt: string) => void): RowActs {
  const { setRows } = core.batch;
  return {
    variationsOf, rewrite, copyRow, openRefine: refine.openRefine, applyLoopProposal: refine.applyLoopProposal,
    keepOld: (at) => setRows((now) => withOld(now, at)),
    toggle: (at, key) => setRows((now) => updateAt(now, at, (row) => ({ ...row, [key]: !row[key] }))),
    editRow: (at, prompt, extra) => setRows((now) => updateAt(now, at, (row) => ({ ...row, prompt, ...extra }))),
    tagRow: (at, change) => setRows((now) => updateAt(now, at, (row) => ({ ...row, tags: change(tagsOf(row)) }))),
    applyEdited: (at, text) => setRows((now) => withEdited(now, at, text)),
    saveToLibrary: saved.saveToLibrary,
    removeRow: core.removeRow,
    choosePicture: (at) => { core.clips.loadImages(); core.clips.setPicking(at); },
    select: table.select,
    startEdit: (at) => { table.point(at); setRows((now) => startEditing(now, at)); },
    leaveEdit: (at, keepIt) => setRows((now) => leftEditing(now, at, keepIt)),
    point: table.point,
  };
}

// The dialogs and drawers over the step: my own, saved prompts.
function useStageDialogs(core: StageCore, saved: ReturnType<typeof useSaved>) {
  const showBanner = useBanner();
  const [isOwnOpen, setOwnOpen] = useState(false);
  const [isLibraryOpen, setLibraryOpen] = useState(false);
  const addFromDialog = (items: OwnRow[], { tags, save }: { tags: string[]; save: boolean }) => {
    core.batch.setRows((now) => withOwn(now, items, tags));
    setOwnOpen(false);
    showBanner.done(tn(items.length, "added {n} prompt of your own", "added {n} prompts of your own"));
    if (save) saved.saveToLibrary(items.map((item) => ({ ...item, tags })));
  };
  // Another picture for one clip prompt; its words stay, and say what the old picture was until rewritten.
  const changePicture = (at: number, id: string) => {
    const image = core.clips.images.find((render) => render.id === id);
    core.batch.setRows((now) => withPicture(now, at, id, image ? image.prompt : "", core.clips.keep.kept[id]?.label));
  };
  return { isOwnOpen, setOwnOpen, isLibraryOpen, setLibraryOpen, addFromDialog, changePicture };
}

type UsePromptsStageOptions = { pipeline: string | null | undefined; tabs?: Tabs | null; onChanged?: (() => void) | null };

export function usePromptsStage({ pipeline, tabs, onChanged }: UsePromptsStageOptions) {
  const showBanner = useBanner();
  const tab = tabs?.active ?? "1";
  const core = useStageCore({ pipeline, tab, knownTab: tabs?.active, onChanged });
  const { batch, line, sync } = core;
  const [mode, setMode] = useState<WriteMode>("add");
  const run = useGenerate(core, mode, tab, onChanged);
  const saved = useSaved({ batch, rules: line.rules, setRules: line.setRules, setUndo: core.setUndo });
  // Render from the list: one row, or all that are behind their renders.
  const { asked: host } = useRenderHost(tab, pipeline);
  const rr = useRowRender({ rows: batch.rows, target: { pipeline, host }, apply: sync.apply, onChanged: () => { saved.loadKept(); onChanged && onChanged(); } });
  core.offered.current = useOffered(rr);
  const refine = useRefineRows({ batch, rr, apply: sync.apply, saveNow: sync.saveNow });
  const table = useTable(batch.rows);
  const dialogs = useStageDialogs(core, saved);
  const rewrite = useRewrite({ batch, writing: core.writing, line, motion: core.clips.motion, tab });
  const anchorRef = useRef<HTMLTextAreaElement | null>(null);
  // Your own prompt becomes the anchor, so the writer can make variations of it.
  const variationsOf = (at: number) => {
    core.from.takeRow(batch.rows[at]);
    setMode("add");
    showBanner(t("your prompt is now the anchor; say how many and press add"));
    if (anchorRef.current) { anchorRef.current.scrollIntoView({ block: "center" }); anchorRef.current.focus(); }
  };
  const copy = useCopy();
  const copyRow = (prompt: string) => { copy(prompt, t("prompt copied")); };
  const acts = rowActsOf({ core, table, refine, saved, rewrite, variationsOf }, copyRow);
  // Edits are sent first so the file is what the page shows.
  const exportFile = () => sync.apply()
    .then(() => api.prompts.exportFile())
    .then((blob) => { saveBlob(blob, "prompts.json"); showBanner.done(t("exported {file}", { file: "prompts.json" })); })
    .catch((error) => showBanner.error(error));
  const isKept = (row: BatchRow) => !row.culled && saved.keptTexts.has(folded(row.prompt));
  // Tags offered when typing one: those in the library and those on this batch.
  const knownTags = [...new Set([...saved.saved.tags, ...batch.rows.flatMap(tagsOf)])];
  return { ...core, tab, mode, setMode, run, saved, rr, refine, table, dialogs, anchorRef, acts, exportFile, isKept, knownTags };
}

export type PromptsStageState = ReturnType<typeof usePromptsStage>;
