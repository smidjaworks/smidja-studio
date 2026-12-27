// The prompts step's writer (prompts.tsx): the line it is given (anchor, how many, target model,
// rules, axes, a song's mode) and its runs, which add to the batch, refill the culled, replace it
// (with an undo), or rewrite one row; and a row's removal, with an undo of its own.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { targetModelOf } from "../../lib/media.js";
import { useForges, writesSongs } from "../../lib/target_models.js";
import type { PipelineShape } from "../clip_sources.js";
import { axesOf, marked, plain, writtenOf } from "./prompts_model.js";
import type { BatchRow, Incomplete, SongMode, Undo, Written } from "./prompts_model.js";
import { markRewriting, orderWith, placeClipRewrite, placeRewrite, putBack, renumbered } from "./rows_model.js";
import type { BatchRows } from "./use_batch.js";
import { t } from "../../lib/i18n.js";

// How long an undo stays offered: of a *replace*, the only way of writing that throws work away,
// and of a prompt removed.
const UNDO_MS = 30000;
let rewriteSeq = 0;

// The writer's line, and the target model, which follows the pipeline's kind until the person
// picks one themselves, also when the saved default arrives after the kind is known. The targets
// are the server's forges (lib/target_models.ts); one of kind song writes a caption and lyrics.
export function useWriterLine(shape: PipelineShape) {
  const [anchor, setAnchor] = useState("");
  // How many to write is remembered; whether to add or replace is not, so a list is never
  // replaced because of a choice made last week.
  const [count, setCount] = usePref<number | string>("prompts.count", 8, { valid: (value: unknown) => Number(value) >= 1 });
  const [target, setTarget] = useState("qwen");
  const forges = useForges();
  // For the music target: what the anchor is (an idea, the person's lyrics, or nothing sung).
  const [song, setSong] = useState<SongMode>("idea");
  const [axes, setAxes] = useState("");
  const [rules, setRules] = useState("");
  const [isTargetPinned, setTargetPinned] = useState(false);
  // Counts the saved default arriving, so the kind is applied again after it (the kind wins).
  const [defaultsLoaded, setDefaultsLoaded] = useState(0);
  useEffect(() => {
    const wanted = targetModelOf(shape.kind);
    if (wanted && !isTargetPinned) setTarget(wanted);
  }, [shape.kind, isTargetPinned, defaultsLoaded]);
  const pickTarget = (model: string) => { setTarget(model); setTargetPinned(true); };
  // What the saved batch says the line was.
  const takeRequest = (state: Answer<"getPrompts">) => {
    if (state.defaults?.target_model) { setTarget(state.defaults.target_model); setDefaultsLoaded((n) => n + 1); }
    if (state.request?.anchor) setAnchor(state.request.anchor);
    if (state.request?.rules) setRules(state.request.rules);
    if (state.request?.song) setSong(state.request.song);
  };
  return { anchor, setAnchor, count, setCount, target, pickTarget, forges, song, setSong, isMusic: writesSongs(forges, target),
    axes, setAxes, rules, setRules, takeRequest };
}

export type WriterLine = ReturnType<typeof useWriterLine>;

// The undo a replace (or a style added to all) leaves: a toast with the button; it and the rows it
// keeps go after a while, the rows being only worth keeping briefly.
export function useUndo(setRows: BatchRows["setRows"]) {
  const showBanner = useBanner();
  const [undo, setUndo] = useState<Undo | null>(null);
  const undoReplace = () => {
    if (!undo) return;
    setUndo(null);
    setRows(undo.rows);
  };
  useEffect(() => {
    if (!undo) return undefined;
    const close = showBanner.done(undo.message, { ms: UNDO_MS, action: { label: t("undo"), onClick: undoReplace } });
    const timer = setTimeout(() => setUndo(null), UNDO_MS);
    return () => { clearTimeout(timer); close(); };
  }, [undo]);
  return setUndo;
}

// Removes one row, unasked: a toast offers it back for a while. Each removal has its own toast, and
// its undo puts back that row alone, at its place, with every change made since kept.
export function useRowRemoval({ rows, setRows }: BatchRows): (at: number) => void {
  const showBanner = useBanner();
  // The rows' order with the removed ones in it, so several come back in any order of undoing.
  const order = useRef<string[]>([]);
  const toasts = useRef<Array<() => void>>([]);
  // Left, the step's list is no longer here to put anything back into.
  useEffect(() => () => toasts.current.forEach((close) => close()), []);
  return (at) => {
    const row = rows[at];
    if (!row?.rid) return;
    order.current = orderWith(order.current, rows);
    setRows((now) => now.filter((one) => one.rid !== row.rid));
    const undo = () => setRows((now) => putBack(now, order.current, row));
    toasts.current.push(showBanner.done(t("removed {name}", { name: row.label || t("a prompt") }),
      { key: `prompt-removed-${row.rid}`, ms: UNDO_MS, action: { label: t("undo"), onClick: undo } }));
  };
}

// One call to the writer: how many, whether the batch goes along, the nudge, and what to do with what comes back.
type WriteCall = {
  asked: number;
  nudge?: string;
  keep?: boolean;
  label: string;
  place: (written: BatchRow[], rows: BatchRow[]) => BatchRow[];
  after?: (answer: Written) => void;
};

type UseWritingOptions = { batch: BatchRows; line: WriterLine; tab: string; parent: string | null; onChanged?: (() => void) | null };

// A run of the writer (the line's prompts, or one row rewritten) and what it left: busy while it
// runs, and what was cut off when it stopped part-way (the rows that arrived are kept).
export function useWriting({ batch, line, tab, parent, onChanged }: UseWritingOptions) {
  const track = useProgress();
  const showBanner = useBanner();
  const [isBusy, setBusy] = useState(false);
  const [incomplete, setIncomplete] = useState<Incomplete | null>(null);
  const { rows, setRows } = batch;
  // Every row goes along as "already written" (culled ones too, so a rejected idea is not written
  // again); `place` says what to do with the rows that come back.
  const write = ({ asked, nudge, keep, place, label, after }: WriteCall) => {
    setBusy(true);
    const body = {
      anchor: line.anchor, count: asked, target_model: line.target, axes: axesOf(line.axes), rules: line.rules.trim() || null,
      existing: keep ? rows.map(plain) : null, nudge: nudge || null, parent, song: line.isMusic ? line.song : null,
    } as BodyOf<"writePrompts">; // `temperature` has a server default the schema marks as required
    setIncomplete(null);
    const options = { stage: "prompts", tab,
      outcome: (answer: Written | null) => (answer && answer.incomplete ? t("Wrote {n} of {count} prompts", { n: answer.added, count: asked }) : null) };
    track(label, (id) => api.prompts.generate(body, id), options)
      .then((answer) => {
        // Rows are keyed by position, so renumber after merging.
        setRows((now) => renumbered(place(writtenOf(answer), now)));
        setIncomplete(answer.incomplete ? { ...answer.incomplete, wanted: asked } : null);
        after && after(answer);
        onChanged && onChanged();
      })
      .catch((error) => {
        showBanner.error(error);
        setRows((now) => now.map((row) => (row.rewriting ? { ...row, rewriting: false } : row)));
      })
      .finally(() => setBusy(false));
  };
  return { isBusy, setBusy, incomplete, setIncomplete, write, track };
}

export type Writing = ReturnType<typeof useWriting>;

type UseRewriteOptions = { batch: BatchRows; writing: Writing; line: WriterLine; motion: string; tab: string };

// Rewrite one row. The old text stays on the row until the new one arrives, so a stopped or
// failed rewrite loses nothing, and "keep old" puts it back. The row is found again by a tag, not
// by position: it may be removed or moved while the writer works.
export function useRewrite({ batch, writing, line, motion, tab }: UseRewriteOptions) {
  const showBanner = useBanner();
  const { rows, setRows } = batch;
  // A clip prompt is rewritten from its picture, with the note on what to change.
  const rewriteClip = (at: number, source: NonNullable<BatchRow["source"]>) => {
    const row = rows[at];
    const uid = `rw${++rewriteSeq}`;
    setRows((now) => markRewriting(now, at, uid));
    writing.setBusy(true);
    const body = {
      render_ids: [source.render_id], note: [motion.trim(), (row.nudge || "").trim()].filter(Boolean).join("\n"),
      rules: line.rules.trim() || null, existing: rows.map(plain),
      labels: source.label ? { [source.render_id]: source.label } : null,
    };
    writing.track(t("rewriting a clip prompt"), (id) => api.prompts.fromSources(body, id), { stage: "prompts", tab })
      .then((answer) => setRows((now) => placeClipRewrite(now, uid, writtenOf(answer))))
      .catch((error) => {
        showBanner.error(error);
        setRows((now) => now.map((r) => (r.uid === uid ? { ...r, rewriting: false } : r)));
      })
      .finally(() => writing.setBusy(false));
  };
  return (at: number) => {
    const row = rows[at];
    if (row.source) { rewriteClip(at, row.source); return; }
    const uid = `rw${++rewriteSeq}`;
    setRows((now) => markRewriting(now, at, uid));
    writing.write({ asked: 1, keep: true, nudge: row.nudge, label: t("rewriting a prompt"),
      place: (written, now) => placeRewrite(now, uid, written, row) });
  };
}

// The rows a run of the writer puts in place of, or after, the batch, for each mode.
export function placeFor(mode: "replace" | "refill" | "add"): (written: BatchRow[], rows: BatchRow[]) => BatchRow[] {
  if (mode === "replace") return marked;
  if (mode === "refill") return (written, rows) => [...rows.filter((row) => !row.culled), ...marked(written)];
  return (written, rows) => [...rows, ...marked(written)];
}
