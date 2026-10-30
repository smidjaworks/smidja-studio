"use strict";

// Clip to sheet, one lane (canvas C7): once a clip's frames are extracted, the lane runs the
// build steps that each take a visit otherwise -- pick the frames that stand out, remove the
// background, pack the sheet -- with the knobs each step's page last remembered, and stops at
// the first one that needs a person, which it then opens. The steps are the routes the pages
// use; the knobs come from the build pages' own module (lane.js). Closed while
// it runs, it stops once the step under way is done.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import * as api from "../../lib/api.js";
import { errorText, t, tn } from "../../lib/i18n.js";
import { folderName } from "../../lib/format.js";
import { laneKnobs } from "./lane.js";

/** @typedef {"waiting" | "running" | "done" | "stopped"} Status */
/** @typedef {{ status: Status, text: string }} Step */

// Each step and the build step it opens when it stops there.
const STEPS = [
  { id: "extract", label: () => t("extract frames"), opens: "pick" },
  { id: "pick", label: () => t("pick the frames that stand out"), opens: "pick" },
  { id: "background", label: () => t("remove background"), opens: "edit" },
  { id: "sheet", label: () => t("pack the sheet"), opens: "pack" },
];

// The button that opens the build step the lane ended on.
const OPEN = {
  pick: () => t("open pick →"),
  edit: () => t("open edit →"),
  pack: () => t("open the sheet →"),
};

const STATUS = {
  waiting: () => t("waiting"),
  running: () => t("running"),
  done: () => t("done"),
  stopped: () => t("stopped"),
};

/**
 * How far the heights of a set's frames stray from their median, in percent.
 * @param {{ height: number }[]} frames
 */
export function heightSpread(frames) {
  const heights = frames.map((f) => f.height).filter((h) => h > 0).sort((a, b) => a - b);
  if (heights.length < 2) return 0;
  const median = heights[Math.floor(heights.length / 2)];
  return Math.round((Math.max(...heights.map((h) => Math.abs(h - median))) / median) * 100);
}

/**
 * The lane, run once on the set the extract made (`made`). `onOpen(result, stage)` opens the
 * build step it stopped at, or the sheet when every step went through.
 * @param {{ made: any, onOpen: (result: any, stage: string) => void, onClose: () => void }} props
 */
export function ClipLane({ made, onOpen, onClose }) {
  const [steps, setSteps] = useState(/** @type {Record<string, Step>} */ (() => Object.fromEntries(
    STEPS.map((s) => [s.id, { status: "waiting", text: "" }])
  )));
  const [end, setEnd] = useState(/** @type {{ result: any, stage: string, stopped: boolean } | null} */ (null));

  useEffect(() => {
    let live = true;
    /** @param {string} id @param {Status} status @param {string} [text] */
    const mark = (id, status, text = "") => { if (live) setSteps((now) => ({ ...now, [id]: { status, text } })); };
    let result = made;
    let at = "extract";
    /** @param {string} id @param {string} text */
    const stop = (id, text) => {
      mark(id, "stopped", text);
      if (live) setEnd({ result, stage: STEPS.find((s) => s.id === id)?.opens || "pick", stopped: true });
    };
    (async () => {
      try {
        mark("extract", "done", tn(made.frames.length, "{n} frame", "{n} frames"));
        const knobs = laneKnobs();

        if (!live) return; // closed: it stops between steps
        at = "pick";
        mark("pick", "running");
        const grouped = await api.postJson("/build/pick/group", knobs.pick);
        const picks = grouped.frames.filter((/** @type {any} */ f) => f.suggested).map((/** @type {any} */ f) => f.index);
        if (picks.length < 2) {
          stop("pick", tn(picks.length, "only {n} frame stands out: pick them by hand", "only {n} frames stand out: pick them by hand"));
          return;
        }
        await api.postJson("/build/pick/save", { indices: picks });
        mark("pick", "done", t("{picked} of {count}", { picked: picks.length, count: grouped.count }));

        if (!live) return;
        at = "background";
        mark("background", "running");
        result = await api.build.derive({ op: "remove-background", knobs: knobs.background });
        mark("background", "done", t("{method} · the method used last · {name}", { method: knobs.background.method, name: result.name }));

        if (!live) return;
        at = "sheet";
        mark("sheet", "running");
        const sizes = await api.getJson("/build/pick/sizes.json");
        const spread = heightSpread(sizes.frames);
        if (spread > sizes.flag) {
          stop("sheet", t("heights differ by {spread}%: look before packing", { spread }));
          return;
        }
        const saved = await api.postJson("/build/pack/save", knobs.pack);
        mark("sheet", "done", t("written to {sheet}", { sheet: folderName(saved.output) }));
        if (live) setEnd({ result, stage: "pack", stopped: false });
      } catch (error) {
        stop(at, errorText(error));
      }
    })();
    return () => { live = false; };
  }, []);

  return html`<div class="lane">
    <div class="lane-head">
      <span class="card-label">${t("clip to sheet")}</span>
      <span class="mono hint">${made.name}${end && end.result !== made ? ` → ${end.result.name}` : ""}</span>
    </div>
    <ol class="lane-steps" aria-label=${t("clip to sheet")}>
      ${STEPS.map((step, i) => {
        const now = steps[step.id];
        return html`<li key=${step.id} class=${"lane-step " + now.status}>
          <span class="lane-num" aria-hidden="true">${i + 1}</span>
          <span class="lane-text"><b>${step.label()}</b>${now.text && html`<span class="hint">${now.text}</span>`}</span>
          <span class="lane-status">${STATUS[now.status]()}</span>
        </li>`;
      })}
    </ol>
    <div class="dialog-footer">
      <span class="hint grow">${end ? (end.stopped ? t("it stopped where it needs you") : t("every step went through"))
        : t("it stops at the first step that needs you")}</span>
      <button class="btn text" onClick=${onClose}>${t("close")}</button>
      <button class="btn filled" disabled=${!end} onClick=${() => end && onOpen(end.result, end.stage)}>
        ${end ? OPEN[end.stage]() : t("running…")}</button>
    </div>
  </div>`;
}
