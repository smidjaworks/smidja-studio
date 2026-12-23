// The prompts step's pictures (prompts.tsx), for a video pipeline that starts from one: the
// renders to choose from, the ones chosen to write clip prompts from, the base prompts edited for
// them, what moves in every clip, and the pictures kept from disk or the library. And writing the
// clip prompts from them.

import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { useKeptSources } from "../../shared/kept_sources.js";
import { useRenders } from "../../shared/renders.js";
import type { HeldRender } from "../../shared/renders.js";
import { isKeptId } from "../../shared/sources.js";
import type { PipelineShape } from "../clip_sources.js";
import { marked, plain, writtenOf } from "./prompts_model.js";
import type { Undo } from "./prompts_model.js";
import { renumbered } from "./rows_model.js";
import type { BatchRows } from "./use_batch.js";
import type { Writing, WriterLine } from "./use_writer.js";
import { t, tn } from "../../lib/i18n.js";

// Which picker is open: "clips" picks the list, a number re-picks that row's picture.
export type Picking = "clips" | number | null;
const NO_RENDERS: HeldRender[] = [];

export function useClipPictures(shape: PipelineShape) {
  const showBanner = useBanner();
  const [isWordsOpen, setWordsOpen] = useState(false);
  const [clipPics, setClipPics] = useState<string[]>([]);
  const [motion, setMotion] = useState("");
  // Base prompts edited in the strip, by render id; the rest are written from the picture's own.
  const [bases, setBases] = useState<Record<string, string>>({});
  const [picking, setPicking] = useState<Picking>(null);
  const [isKindNoteShut, setKindNoteShut] = useState(false);
  // Source pictures from disk or the library, kept in the project and chosen by a `ref:` id.
  const keep = useKeptSources();
  const showError = (error: unknown) => { showBanner.error(error as Error); }; // a picker hands on whatever was thrown
  // The project's renders, for choosing pictures: read while the clips are made from pictures,
  // and again whenever a picture is to be chosen.
  const [isAsked, setAsked] = useState(false);
  const renders = useRenders(shape.fromPictures || isAsked, [shape.fromPictures]);
  const images = renders.answer || NO_RENDERS;
  const loadImages = () => { setAsked(true); renders.reload(); };
  // The names kept pictures are shown by, for the rows written from them.
  const labelsOf = (ids: ReadonlyArray<string>): Record<string, string> | null => {
    const named = ids.filter(isKeptId).map((id): [string, string | undefined] => [id, keep.kept[id]?.label])
      .filter((pair): pair is [string, string] => !!pair[1]);
    return named.length ? Object.fromEntries(named) : null;
  };
  const addClipFiles = (files: File[]) => keep.keepFiles(files)
    .then((pictures) => setClipPics((now) => [...now, ...pictures.map((picture) => picture.id).filter((id) => !now.includes(id))]))
    .catch(showError);
  const setBase = (id: string, text: string | null) => setBases((now) => {
    const next = { ...now };
    if (text == null) delete next[id]; else next[id] = text;
    return next;
  });
  return { isWordsOpen, setWordsOpen, clipPics, setClipPics, motion, setMotion, bases, setBases, setBase, images, picking, setPicking,
    isKindNoteShut, setKindNoteShut, keep, showError, loadImages, labelsOf, addClipFiles, isFromPictures: shape.fromPictures && !isWordsOpen };
}

export type ClipPictures = ReturnType<typeof useClipPictures>;

type UseWriteClipsOptions = {
  batch: BatchRows; clips: ClipPictures; writing: Writing; line: WriterLine; isReplacing: boolean; tab: string;
  setUndo: (undo: Undo) => void; onChanged?: (() => void) | null;
};

// Clip prompts from the chosen pictures, one each, added after the batch (or in place of it,
// with the same undo a replace has). The pictures stay chosen until the prompts arrive.
export function useWriteClips({ batch, clips, writing, line, isReplacing, tab, setUndo, onChanged }: UseWriteClipsOptions) {
  const showBanner = useBanner();
  const { rows, setRows } = batch;
  return (ids: string[]) => {
    const replacing = isReplacing && rows.length > 0;
    const previous = rows;
    writing.setBusy(true);
    writing.setIncomplete(null);
    const edited = Object.fromEntries(ids.filter((id) => clips.bases[id] != null).map((id) => [id, clips.bases[id]]));
    const body = {
      render_ids: ids, note: clips.motion.trim(), rules: line.rules.trim() || null, existing: replacing ? null : rows.map(plain),
      bases: Object.keys(edited).length ? edited : null, labels: clips.labelsOf(ids),
    };
    const options = { stage: "prompts", tab,
      outcome: (answer: Schema<"WrittenBatch"> | null) => (answer && answer.incomplete ? t("Wrote {n} of {count} clip prompts", { n: answer.added, count: ids.length }) : null) };
    writing.track(t("writing clip prompts"), (id) => api.prompts.fromSources(body, id), options)
      .then((answer) => {
        const written = writtenOf(answer);
        setRows((now) => renumbered(replacing ? marked(written) : [...now, ...marked(written)]));
        writing.setIncomplete(answer.incomplete ? { ...answer.incomplete, wanted: ids.length } : null);
        if (!answer.incomplete) { clips.setClipPics([]); clips.setBases({}); }
        if (replacing) setUndo({ rows: previous, sync: true, message: tn(previous.length, "Replaced {n} prompt with {count} clip prompts", "Replaced {n} prompts with {count} clip prompts", { count: answer.added }) });
        onChanged && onChanged();
      })
      .catch((error) => showBanner.error(error))
      .finally(() => writing.setBusy(false));
  };
}
