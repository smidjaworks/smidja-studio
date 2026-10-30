"use strict";

// An `edit` render on the project's render line, followed by a key that outlives the dialog that
// asked for it: "edit with a pipeline"'s results (a frame set's, or renders'), and each step of
// making a character's missing directions (the views to pick from, then the clips). A dialog
// closed while its render runs finds it again by the key when it opens; a reload does not keep
// it (the results are in the gallery all the same). Also what every edit dialog shares: which
// pipelines can edit, how one is named, and the instructions to start from.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useJobs } from "../state/progress.js";
import { ImageTile } from "./imagetile.js";
import * as api from "../lib/api.js";
import { errorText, w } from "../lib/i18n.js";

// An image pipeline that takes at least one picture can edit it.
export const canEdit = (wf) => wf.type === "image" && (wf.needs || []).length > 0;
export const pipelineLabel = (wf) => `${wf.name.replace(/\.json$/, "")} · ${wf.scope}`;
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

// key -> {id, body, total, items, made (null until it ends), failed (its error, or null)}
const runs = new Map();
const listeners = new Set();
const changed = () => { for (const hear of listeners) hear(); };

// Put the edit `body` on the line under `key` (`track` is useProgress()'s); `total` is how many
// images it makes, so its tiles are laid out before any has started.
export function startEdit(track, key, body, label, total) {
  const run = { id: null, body, total, items: [], made: null, failed: null };
  runs.set(key, run);
  changed();
  track(label, null, { render: { kind: "edit", body }, stage: "frame-edit", onId: (id) => { run.id = id; changed(); } })
    .then((result) => {
      // What it made, as tiles: the line may have ended before its items were ever seen.
      const ids = result.run_image_ids || [];
      const held = new Map((result.images || []).map((image) => [image.id, image]));
      // The seed from the held image, else the live item's: the answer need not carry the new ones.
      run.items = ids.map((imageId, index) => {
        const seen = run.items.find((i) => i.image_id === imageId) || {};
        return { ...seen, index, status: "done", image_id: imageId, seed: (held.get(imageId) || {}).seed ?? seen.seed };
      });
      run.made = ids;
      changed();
    })
    .catch((e) => { run.failed = errorText(e); changed(); });
  return run;
}

export function forgetEdit(key) {
  runs.delete(key);
  changed();
}

// The run under `key` (null when none was asked), with its live items while it renders.
export function useEditRun(key) {
  const [, bump] = useState(0);
  useEffect(() => {
    const hear = () => bump((n) => n + 1);
    listeners.add(hear);
    return () => listeners.delete(hear);
  }, []);
  const { jobs } = useJobs();
  const run = key ? runs.get(key) : null;
  if (!run) return null;
  const job = run.id && jobs.find((j) => j.id === run.id);
  if (run.made === null && job && job.items && job.items.length) run.items = job.items;
  const ids = run.made || run.items.filter((i) => i.status === "done" && i.image_id).map((i) => i.image_id);
  return { ...run, ids, done: run.made !== null, lost: run.made !== null ? run.total - run.made.length : 0 };
}

// A run's images as tiles, queued ones too. With `onChoose`, a finished one is clicked to choose it.
export function EditTiles({ run, chosen, onChoose, className = "" }) {
  const shown = run.items.length ? run.items : [...Array(run.total).keys()].map((i) => ({ index: i, status: "queued" }));
  return html`<div class=${"fedit-results" + (className ? " " + className : "")}>
    ${shown.map((item) => {
      const ready = item.status === "done" && item.image_id;
      return html`<div key=${item.index} class=${"fedit-result" + (onChoose && ready && chosen === item.image_id ? " on" : "")}>
        <${ImageTile} compact status=${item.status} item=${item}
          src=${ready ? api.generate.thumbUrl(item.image_id, 260) : undefined} error=${item.error}
          caption=${item.seed != null ? `seed ${item.seed}` : `image ${item.index + 1}`}
          onOpen=${onChoose && ready ? () => onChoose(item.image_id) : undefined} /></div>`;
    })}
  </div>`;
}
