"use strict";

// The editor's actions on frames: remove the background (in place, or as a new set through the
// host's onDerive), resize the set as a new one, and the size report copied as markdown.

import * as api from "../api.js";
import { percent } from "../sizes.js";
import { imageDataOf } from "./pixels.js";
import { t } from "../../../lib/i18n.js";
import { applyKey, bgKnobs, ensureLoaded, exportStore, resizeKnobs } from "./store.js";

export function makeActions(env) {
  const { finishOps, folder, frame, frames, keepWork, live, onDerive, setBusy, showBanner, stage, store, survey, targetIndices } = env;

  // ``patch`` is a change to the panel's knobs that a caller has just set and
  // that React may not have applied yet: compare's "use this".
  // `only` keys those frames instead of this one and the checked (a filmstrip tile's menu).
  async function removeBackground(patch = {}, only = null) {
    const indices = only || targetIndices();
    const knobs = bgKnobs({ ...live.current.settings.bg, ...patch });
    if (onDerive) {
      await derive({ op: "remove-background", knobs, indices });
      return;
    }
    setBusy(true);
    try {
      const changed = [];
      for (const index of indices) {
        const f = await ensureLoaded(folder, index);
        // The key is made of the original; a turned frame is keyed as a new set (the host's derive).
        if (f.sourceOp && f.sourceOp.op === "transform") throw new Error(t("frame {n} is turned; remove the background before turning it", { n: index + 1 }));
        const keyed = await imageDataOf(await api.edit.keyed(index, knobs));
        applyKey(f, keyed, knobs);
        changed.push(f);
      }
      finishOps(changed);
    } catch (error) {
      showBanner.error(error);
    } finally {
      setBusy(false);
    }
  }

  // A new set made from this one by the host; this page is made again on it,
  // so nothing here changes. It stays busy until then: the new set's stage comes a
  // moment later, and a look sent before it carries this set's revision (a 409).
  async function derive(body) {
    setBusy(true);
    try {
      await keepWork();
      await onDerive({ ...body, frames: exportStore(store), revision: stage.revision });
    } catch (error) {
      showBanner.error(error);
      setBusy(false);
    }
  }

  const resizeSet = () => derive({ op: "resize", size: resizeKnobs(live.current.settings.resize) });

  // The sizes as a markdown table, for a note or an issue; the page keeps no file of it.
  async function report() {
    if (!survey) return;
    const rows = survey.frames.map(
      (f, i) =>
        `| ${String(i + 1).padStart(3, "0")} | ${f.height} px | ${f.off ? percent(f.drift) : "within " + survey.flag + "%"} |`
    );
    const text = [
      `character height, ${survey.frames.length} frames · median ${survey.median} px · ${survey.min}–${survey.max} px`,
      "",
      "| frame | height | against the median |",
      "| ----- | ------ | ------------------ |",
      ...rows,
    ].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      showBanner.done(`copied the size report (${rows.length} rows)`);
    } catch (error) {
      showBanner.error("could not copy the report: " + (error.message || error));
    }
  }

  return { removeBackground, derive, resizeSet, report };
}
