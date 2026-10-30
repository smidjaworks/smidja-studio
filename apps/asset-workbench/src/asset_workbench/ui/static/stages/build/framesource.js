"use strict";

// "Import frames": a frame set made from files instead of renders, so the build
// half works on its own. A folder of images is copied in (natural order); a
// video is decoded into frames. Both land in the same frame-set folder the
// renders do, and the pick page opens on it. Given a rendered clip (`render`, from
// the gallery's build sprites), the sheet decodes that clip: there is nothing to
// browse, and the set is named after its prompt; "then on to a sheet" runs the clip lane
// (clip_lane.js) on what it extracted, and the sheet opens the build step it stopped at.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useBanner } from "../../ui/banner.js";
import { clock, useJob, useProgress } from "../../state/progress.js";
import * as api from "../../lib/api.js";
import { usePref } from "../../lib/prefs.js";
import { ChipGroup } from "../../ui/chip.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import { Thumb, renderRef } from "../../shared/thumb.js";
import { ProgressBar } from "../../shared/jobpanel.js";
import { useAction } from "../../ui/action.js";
import { folderName } from "../../lib/format.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { Check } from "../../ui/toggles.js";
import { t } from "../../lib/i18n.js";
import { ClipLane } from "./clip_lane.js";

const SOURCES = [
  { id: "folder", label: "a folder of images", pick: "folder", hint: "every image in it, in natural order (frame_2 before frame_10)" },
  { id: "video", label: "a video", pick: "video", hint: "decoded into frames; set a range or a cap to keep it small" },
];
const MODES = [
  { id: "new", label: "new set" },
  { id: "add", label: "add to it" },
  { id: "replace", label: "replace it" },
];

function leafName(path) {
  const leaf = folderName(path);
  return leaf.replace(/\.[A-Za-z0-9]{2,4}$/, "").replace(/[^A-Za-z0-9 _.-]+/g, "-").replace(/^[^A-Za-z0-9]+/, "");
}

// "cheerful-idle-loop" from a clip's prompt, so its set has a name worth keeping.
function clipName(render) {
  const words = (render.prompt || "").toLowerCase().match(/[a-z0-9]+/g) || [];
  return words.slice(0, 3).join("-") || "clip";
}

function number(text) {
  if (text === "" || text == null) return null;
  const value = Number(text);
  return Number.isFinite(value) ? value : null;
}

export function ImportSheet({ source: first = "folder", sets: given, render = null, onDone, onClose }) {
  const showBanner = useBanner();
  const [source, setSource] = useState(render ? "video" : first);
  // The build page knows the sets; the gallery does not, so the sheet asks.
  const [listed, setListed] = useState(null);
  useEffect(() => {
    if (given) return;
    api.build.sets().then((d) => setListed(new Set(d.sets.map((s) => s.name)))).catch(() => setListed(new Set()));
  }, []);
  const sets = given || listed || new Set();
  const [chosen, setChosen] = useState("");
  const [name, setName] = useState("");
  const [named, setNamed] = useState(false);
  const [mode, setMode] = useState("new");
  // A clip's player hands its range over (render.range, in seconds): the frames between its ends.
  const seconds = (s) => (typeof s === "number" ? String(Number(s.toFixed(3))) : "");
  const [start, setStart] = useState(render && render.range && render.range.label ? seconds(render.range.start) : "");
  const [end, setEnd] = useState(render && render.range && render.range.label ? seconds(render.range.end) : "");
  // The frame cap is remembered; the range belongs to one video.
  const [cap, setCap] = usePref("import.max_frames", "", { valid: (c) => typeof c === "string" });
  // A clip may run on to a sheet once extracted (canvas C7); remembered.
  const [lane, setLane] = usePref("import.lane", false, { valid: (v) => typeof v === "boolean" });
  const [made, setMade] = useState(null);
  const { busy, run: act } = useAction();
  const kind = SOURCES.find((s) => s.id === source);
  const track = useProgress();
  // The decode's progress card shows here, so the global strip steps aside.
  const { job, cancel } = useJob("import");
  const folder = useFolder(kind.pick);
  const { path } = folder;

  const opened = useRef(true);
  useEffect(() => {
    setChosen("");
    const opening = opened.current;
    opened.current = false;
    if ((opening && folder.started()) || render) return;
    folder.browse();
  }, [source]);

  // A folder is chosen by being open; a video by being clicked.
  const target = render ? render.id : source === "folder" ? path : chosen;
  const suggested = render ? clipName(render) : leafName(target);
  const shownName = named ? name : suggested;
  const clean = shownName.trim();
  const taken = sets.has(clean);
  const blocked = busy || !target || !clean || (taken && mode === "new");

  const run = () => {
    const body = {
      source, name: clean, mode, start: number(start), end: number(end), max_frames: number(cap),
      ...(render ? { render_id: render.id } : { path: target }),
    };
    act(() => (source === "video"
      ? track("decoding video", (id) => api.build.importFrames(body, id), { stage: "import" })
      : api.build.importFrames(body)), {
      onDone: (result) => (result.cancelled ? showBanner("stopped: nothing was added")
        : render && lane ? setMade(result) : onDone(result)),
    });
  };

  if (made) {
    return html`<${Dialog} wide label=${t("clip to sheet")} onClose=${() => onDone(made, "pick")}>
      <${DialogHeader} title=${t("clip to sheet")} onClose=${() => onDone(made, "pick")} />
      <${ClipLane} made=${made} onOpen=${onDone} onClose=${() => onDone(made, "pick")} />
    </${Dialog}>`;
  }

  return html`<${Dialog} wide label="import frames" locked=${busy} onClose=${onClose}>
      <${DialogHeader} title=${render ? "extract frames from the clip" : "import frames"} disabled=${busy} onClose=${onClose} />
      <div class="dialog-body handoff">
        <div class="handoff-main">
          ${render ? html`<div class="handoff-field">
            <span class="card-label">from the clip</span>
            <div class="import-clip">
              <${Thumb} item=${renderRef(render.id)} lazy=${false} />
              <div class="handoff-frame-text">
                <span class="hint" title=${render.prompt}>${render.prompt || "no prompt recorded"}</span>
                ${render.seed != null && html`<span class="mono hint">seed ${render.seed}</span>`}
              </div>
            </div>
            <span class="hint">${kind.hint}</span>
          </div>` : html`
            <div class="handoff-field">
              <span class="card-label">from</span>
              <${ChipGroup} className="handoff-choices" label="from" value=${source} onChange=${setSource}
                options=${SOURCES.map((s) => [s.id, s.label])} />
              <span class="hint">${kind.hint}</span>
            </div>
            <${FolderField} folder=${folder} open className="import-list" chosen=${chosen} onFile=${setChosen}
              empty=${source === "video" ? "no videos or subfolders here" : "no subfolders here"} />
          `}
        </div>
        <div class="handoff-side">
          <div class="handoff-field">
            <span class="card-label">frame set name
              <span class=${"handoff-free" + (taken ? " taken" : "")}>${clean ? (taken ? "taken" : "free") : ""}</span></span>
            <${TextField} bare label="frame set name" value=${shownName}
              onInput=${(e) => { setName(e.currentTarget.value); setNamed(true); }} />
          </div>
          <div class="handoff-field">
            <span class="card-label">if the name is taken</span>
            <${ChipGroup} className="handoff-choices" label="if the name is taken" value=${mode} onChange=${setMode}
              options=${MODES.map((m) => [m.id, m.label])} />
          </div>
          ${source === "video" && html`<div class="handoff-field">
            <span class="card-label">range (optional)</span>
            <div class="handoff-choices handoff-range">
              <${NumberField} label="start" unit="s" min=${0} step=${0.1} stepper=${false} placeholder="0"
                value=${start} onInput=${(e) => setStart(e.currentTarget.value)} />
              <${NumberField} label="end" unit="s" min=${0} step=${0.1} stepper=${false} placeholder="the end"
                value=${end} onInput=${(e) => setEnd(e.currentTarget.value)} />
              <${NumberField} label="max frames" min=${1} stepper=${false} placeholder="all"
                value=${cap} onInput=${(e) => setCap(e.currentTarget.value)} />
            </div>
          </div>`}
          ${render && html`<div class="handoff-field">
            <span class="card-label">${t("then")}</span>
            <${Check} label=${t("on to a sheet: pick, remove background, pack")} checked=${lane}
              title=${t("each step with the knobs it was last left on; it stops at the first one that needs you")}
              onChange=${(e) => setLane(e.currentTarget.checked)} />
          </div>`}
          ${!render && html`<div class="path" title=${target}>${target || (source === "video" ? "choose a video" : "open the folder to use")}</div>`}
        </div>
      </div>
      ${job && job.running && html`<div class="import-job" role="status">
        <div class="import-job-row"><span class="jdot"></span><b>${job.label}</b><span class="grow"></span>
          <span class="mono">${clock(job.elapsed_ms)}</span></div>
        <${ProgressBar} job=${job} />
        <div class="import-job-row hint"><span>${job.done}${job.total ? ` of up to ${job.total}` : ""} frames kept</span></div>
      </div>`}
      <div class="dialog-footer">
        <span class="hint grow">${job && job.running
          ? "nothing is added to the project until the decode finishes"
          : taken && mode === "new" ? "that name is taken: pick add or replace, or another name" : ""}</span>
        ${job && job.running
          ? html`<button class="btn tonal" disabled=${job.cancelling} onClick=${cancel}>${job.cancelling ? "stopping…" : "stop"}</button>`
          : html`<button class="btn text" disabled=${busy} onClick=${onClose}>cancel</button>`}
        <button class="btn filled" disabled=${blocked} onClick=${run}>${busy ? "importing…" : render && lane ? t("extract and run on") : "import"}</button>
      </div>
  </${Dialog}>`;
}
