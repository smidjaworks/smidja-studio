"use strict";

// "Do these frames show the same character?" on the pick page. The describe pipeline
// describes each frame, the writer's model reads the descriptions side by side, and the
// frames that do not look like the rest are tagged "odd" with what differs. A filter beside
// pick's own knobs shows just those, each with "it is fine" and "unpick it".
//
// The pick page is sprite-workbench's; it takes the tags and the filter as props and draws
// this bar at the end of its knob row (see its README). The check's state lives with the build page,
// so the page being made again (a frame added to the set) does not lose it.

import { createContext } from "../../vendor/preact.module.js";
import { useContext, useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useBanner } from "../../ui/banner.js";
import { clock, useJob, useProgress } from "../../state/progress.js";
import { Select } from "../../ui/components.js";
import { describeOption } from "../../shared/pipeline_kind.js";
import * as api from "../../lib/api.js";

const MIN = 3;
const MAX = 32;

const LikenessContext = createContext(null);
export const LikenessProvider = LikenessContext.Provider;

// The check for the open set: run it, and what it found. `set` is the open set's name;
// another set starts with no result.
export function useLikeness(set) {
  const track = useProgress();
  const showBanner = useBanner();
  const [result, setResult] = useState(null); // { checked, odd: [{index, name, reason}], agree }
  const [filter, setFilter] = useState("all");
  const [fine, setFine] = useState([]); // odd frames said to be fine
  const [running, setRunning] = useState(false);
  useEffect(() => { setResult(null); setFilter("all"); setFine([]); }, [set]);

  const run = (indices, workflow) => {
    setRunning(true);
    return track("checking likeness", (id) => api.build.likeness({ indices, workflow: workflow || null }, id), { stage: "likeness" })
      .then((data) => {
        if (data.cancelled) return;
        setResult(data);
        setFine([]);
        setFilter(data.odd.length ? "odd" : "all");
      })
      .catch((e) => { if (!e.cancelled) showBanner(e, true); })
      .finally(() => setRunning(false));
  };

  const odd = result ? result.odd.filter((o) => !fine.includes(o.index)) : [];
  const marks = odd.length
    ? Object.fromEntries(odd.map((o) => [o.index, { text: "odd", title: o.reason }]))
    : null;
  const only = filter === "odd" && odd.length ? odd.map((o) => o.index) : null;
  return {
    result, odd, filter, setFilter, running, run, marks, only,
    markFine: (index) => setFine((now) => [...now, index]),
  };
}

// The bar the pick page draws in its knob row; it is handed the frames and the selection.
// Why the check cannot run yet is the button's title, so the row stays one line.
export function LikenessBar({ frames, selected, setSelected }) {
  const like = useContext(LikenessContext);
  const { job, cancel } = useJob("likeness");
  const [pipelines, setPipelines] = useState(null);
  const [workflow, setWorkflow] = useState("");
  useEffect(() => {
    api.describe.state().then((d) => { setPipelines(d.workflows); setWorkflow(d.workflow || ""); }).catch(() => setPipelines([]));
  }, []);
  if (!like) return null;
  const { result, odd, filter, setFilter, running } = like;

  // The picked frames when there are enough of them to compare, else every frame.
  const usePicked = selected.size >= MIN;
  const indices = usePicked ? [...selected].sort((a, b) => a - b) : frames.map((_, i) => i);
  const tooMany = indices.length > MAX;
  const tooFew = indices.length < MIN;
  const noPipeline = pipelines !== null && pipelines.length === 0;
  const why = noPipeline ? "no describe pipeline is set up; import one on the pipeline step"
    : tooMany ? `pick at most ${MAX} frames to check`
    : tooFew ? `there must be at least ${MIN} frames to compare` : "";
  const progress = job && job.running
    ? [job.phase, job.elapsed_ms ? clock(job.elapsed_ms) : ""].filter(Boolean).join(" · ")
    : "";

  return html`<div class="likeness" role="region" aria-label="likeness">
    <div class="likeness-row">
      <button type="button" class="btn tonal small" disabled=${running || !!why} title=${why}
        onClick=${() => like.run(indices, workflow)}>
        ${result ? "check again" : "check likeness"}${why ? "" : `${result ? " ·" : " of"} ${indices.length} ${usePicked ? "picked" : "frames"}`}</button>
      ${pipelines && pipelines.length > 1 && html`<${Select} label="describe pipeline" value=${workflow} disabled=${running}
        options=${pipelines.map(describeOption)} onChange=${(e) => setWorkflow(e.currentTarget.value)} />`}
      ${running && html`<span class="hint">${progress || "describing the frames…"}</span>
        <button type="button" class="btn text small" onClick=${() => cancel()}>stop</button>`}
      ${!running && result && html`
        <div class="fseg likeness-filter" role="group" aria-label="show">
          <button type="button" class=${filter === "all" ? "on" : ""} aria-pressed=${filter === "all"}
            onClick=${() => setFilter("all")}>all ${frames.length}</button>
          <button type="button" class=${filter === "odd" ? "on" : ""} aria-pressed=${filter === "odd"} disabled=${!odd.length}
            onClick=${() => setFilter("odd")}>odd ones out ${odd.length}</button>
        </div>
        <span class="hint">${odd.length
          ? `${odd.length} of ${result.checked.length} checked look${odd.length === 1 ? "s" : ""} different from the rest`
          : `the ${result.checked.length} checked look like the same character`}${result.agree ? ` · they agree on ${result.agree}` : ""}</span>`}
    </div>
    ${!running && filter === "odd" && odd.length > 0 && html`<div class="likeness-cards">
      ${odd.map((o) => html`<div class="likeness-card" key=${o.index} role="group" aria-label=${`frame ${o.index + 1}`}>
        <img src=${`/build/pick/thumb/${o.index}?w=96`} alt=${o.name} />
        <div class="likeness-text">
          <b>#${o.index + 1} looks different from the rest</b>
          <span>${o.reason || "the model did not say why"}</span>
        </div>
        <button type="button" class="btn text small" onClick=${() => like.markFine(o.index)}>it is fine</button>
        <button type="button" class="btn filled small" disabled=${!selected.has(o.index)}
          title=${selected.has(o.index) ? "" : "it is not picked"}
          onClick=${() => setSelected((now) => { const next = new Set(now); next.delete(o.index); return next; })}>
          ${selected.has(o.index) ? "unpick it" : "not picked"}</button>
      </div>`)}
    </div>`}
  </div>`;
}
