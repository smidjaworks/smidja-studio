// An `edit` render on the project's render line, followed by a key that outlives the dialog that
// asked for it: "edit with a pipeline"'s results (a frame set's, or renders'), and each step of
// making a character's missing directions (the views to pick from, then the clips). A dialog
// closed while its render runs finds it again by the key when it opens; a reload does not keep
// it (the results are in the gallery all the same). Also what every edit dialog shares: which
// pipelines can edit, how one is named, and the instructions to start from.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { useJobs } from "../state/progress.js";
import { ImageTile } from "./imagetile.js";
import type { CompactItem } from "./imagetile.js";
import * as api from "../lib/api.js";
import { errorText, w } from "../lib/i18n.js";

// A pipeline as these lines read it.
type EditPipeline = { type?: string | null; needs?: ReadonlyArray<unknown> | null; name: string; scope: string };

// An image pipeline that takes at least one picture can edit it.
export const canEdit = (pipeline: EditPipeline): boolean => pipeline.type === "image" && (pipeline.needs || []).length > 0;
export const pipelineLabel = (pipeline: EditPipeline): string => `${pipeline.name.replace(/\.json$/, "")} · ${pipeline.scope}`;
// How many colours "snap to its colours" moves every result to.
export const SNAP_COLOURS = 16;
// Every seed is below this (the server's SEED_LIMIT, the range ComfyUI's random seeds come from).
export const SEED_LIMIT = 2 ** 32;

// Instructions to start from (the model reads English), and the name each suggests for what it
// makes. `label` is a word of the page, marked for the catalogs and drawn with tw.
export const EDIT_PRESETS = [
  { label: w("seen from behind"), text: "the same character seen from behind, same pose, same outfit, colours and pixel size, plain white background", name: "back" },
  { label: w("seen from the front"), text: "the same character seen from the front, same pose, same outfit, colours and pixel size, plain white background", name: "front" },
  { label: w("3/4 view"), text: "the same character in a three-quarter view, same pose, same outfit, colours and pixel size, plain white background", name: "3q" },
  { label: w("change what it holds…"), text: "the same character holding a , same pose, same outfit and colours, plain white background", name: "holds" },
  { label: w("recolour…"), text: "recolour the ", name: "recolour" },
  { label: w("remove…"), text: "remove the ", name: "edit" },
  { label: w("fix hands"), text: "fix the hands so each has five fingers; change nothing else", name: "fixed" },
];

// One image of a run, as the render line says it.
export type EditItem = CompactItem & { index: number; status: string; image_id?: string; seed?: number | null; error?: string };

// What a run made, when it ends: the ids in order and the images the answer holds.
type EditResult = { run_image_ids?: string[]; images?: { id: string; seed?: number | null }[] };

export type EditRun = {
  id: string | null;
  body?: unknown;
  total: number;
  items: EditItem[];
  made: string[] | null;
  failed: string | null;
};

type TrackOptions = { render: { kind: "edit"; body: unknown }; stage: string; onId: (id: string) => void };
// useProgress()'s track, as an edit render calls it.
export type Track = (label: string, run: null, options: TrackOptions) => Promise<EditResult>;

// key -> its run. Module state on purpose: a run outlives the dialog that asked for it.
const runs = new Map<string, EditRun>();
const listeners = new Set<() => void>();
const changed = () => { for (const hear of listeners) hear(); };

// What a finished run made, as tiles: the line may have ended before its items were ever seen.
// The seed from the held image, else the live item's: the answer need not carry the new ones.
function finishedItems(run: EditRun, result: EditResult): EditItem[] {
  const ids = result.run_image_ids || [];
  const held = new Map((result.images || []).map((image) => [image.id, image]));
  return ids.map((imageId, index) => {
    const seen: Partial<EditItem> = run.items.find((item) => item.image_id === imageId) || {};
    return { ...seen, index, status: "done", image_id: imageId, seed: held.get(imageId)?.seed ?? seen.seed };
  });
}

// Put the edit `body` on the line under `key` (`track` is useProgress()'s); `total` is how many
// images it makes, so its tiles are laid out before any has started.
export function startEdit(track: Track, key: string, body: unknown, label: string, total: number): EditRun {
  const run: EditRun = { id: null, body, total, items: [], made: null, failed: null };
  runs.set(key, run);
  changed();
  track(label, null, { render: { kind: "edit", body }, stage: "frame-edit", onId: (id) => { run.id = id; changed(); } })
    .then((result) => {
      run.items = finishedItems(run, result);
      run.made = result.run_image_ids || [];
      changed();
    })
    .catch((error) => { run.failed = errorText(error); changed(); });
  return run;
}

export function forgetEdit(key: string): void {
  runs.delete(key);
  changed();
}

export type EditRunState = EditRun & { ids: string[]; done: boolean; lost: number };

// A render-line job, as far as a run follows it.
type LineJob = { id: string; items?: EditItem[] };

// The run under `key` (null when none was asked), with its live items while it renders.
export function useEditRun(key: string | null | undefined): EditRunState | null {
  const [, bump] = useState(0);
  useEffect(() => {
    const hear = () => bump((count) => count + 1);
    listeners.add(hear);
    return () => { listeners.delete(hear); };
  }, []);
  // The line's items are the wire's JobItem; an edit render's are images, as EditItem draws them.
  const jobs = useJobs().jobs as LineJob[];
  const run = key ? runs.get(key) : null;
  if (!run) return null;
  const job = run.id && jobs.find((one) => one.id === run.id);
  if (run.made === null && job && job.items && job.items.length) run.items = job.items;
  const ids = run.made || run.items.filter((item) => item.status === "done" && item.image_id).map((item) => item.image_id as string);
  return { ...run, ids, done: run.made !== null, lost: run.made !== null ? run.total - run.made.length : 0 };
}

type EditTilesProps = {
  run: Pick<EditRun, "items" | "total">;
  chosen?: string | null;
  onChoose?: ((imageId: string) => void) | null;
  className?: string;
};

// A run's images as tiles, queued ones too. With `onChoose`, a finished one is clicked to choose it.
export function EditTiles({ run, chosen, onChoose, className = "" }: EditTilesProps): JSX.Element {
  const shown: EditItem[] = run.items.length ? run.items : [...Array(run.total).keys()].map((index) => ({ index, status: "queued" }));
  return <div class={"fedit-results" + (className ? " " + className : "")}>
    {shown.map((item) => {
      const readyId = item.status === "done" && item.image_id ? item.image_id : null;
      return <div key={item.index} class={"fedit-result" + (onChoose && readyId && chosen === readyId ? " on" : "")}>
        <ImageTile compact status={item.status} item={item}
          src={readyId ? api.generate.thumbUrl(readyId, 260) : undefined} error={item.error}
          caption={item.seed != null ? `seed ${item.seed}` : `image ${item.index + 1}`}
          onOpen={onChoose && readyId ? () => onChoose(readyId) : undefined} /></div>;
    })}
  </div>;
}
