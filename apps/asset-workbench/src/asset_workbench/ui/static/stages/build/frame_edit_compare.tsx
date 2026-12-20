// Edit with a pipeline's before / after (canvas Fn4GGNfo, S2): on the results step, the frame
// sent, large, against the result looked at: the first to land until a click on another result
// looks at that one (it is ringed in --accent-info; its enlarge button still enlarges it). Shown
// as before / after, side by side or a flicker (ui/before_after.tsx, pref `frame_edit.compare`);
// ← → step through the results, and with them through the frames when every frame was sent.
// With one frame, "use result N for frame M" picks the one looked at, as its tick does.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { BeforeAfter } from "../../ui/before_after.js";
import type { BeforeAfterView } from "../../ui/before_after.js";
import { Segmented } from "../../ui/toggles.js";
import { usePref } from "../../lib/prefs.js";
import { clamp } from "../../lib/format.js";
import { defineKeys, handle } from "../../lib/keymap.js";
import * as api from "../../lib/api.js";
import { t, w } from "../../lib/i18n.js";
import type { EditItem } from "../../shared/edit_render.js";

defineKeys("frame_edit", {
  step: { keys: ["arrowleft", "arrowright"], label: w("the result before, the next"), fixed: true, when: w("the results are in") },
});

// A result to look at: its render, its number in the run, the frame of the set it was made from.
export type Lookable = { id: string; n: number; frame: number };

const VIEWS: ReadonlyArray<BeforeAfterView> = ["split", "side", "flicker"];

// The finished results in the run's order, each with the frame it was made from: the one frame
// sent, or with every frame sent (one seed each) the frame in the result's place.
export function lookables(items: ReadonlyArray<EditItem>, frames: ReadonlyArray<number>, one: boolean): Lookable[] {
  return items.filter((item) => item.status === "done" && !!item.image_id)
    .sort((a, b) => a.index - b.index)
    .map((item) => ({ id: item.image_id as string, n: item.index + 1, frame: (one ? frames[0] : frames[item.index]) ?? frames[0] ?? 0 }));
}

// The result looked at, and the step to the one before or after it.
export function useResultLook(items: ReadonlyArray<EditItem>, frames: ReadonlyArray<number>, one: boolean) {
  const all = lookables(items, frames, one);
  const [lookedId, setLooked] = useState<string | null>(null);
  const at = Math.max(0, all.findIndex((each) => each.id === lookedId));
  const looked = all[at] ?? null;
  const step = (by: number): void => { if (all.length) setLooked(all[clamp(at + by, 0, all.length - 1)].id); };
  // The dialog's keys: ← → step, not while a field is typed in (the dialog keeps those for it).
  const keys = handle("frame_edit", { step: (_event, key) => (all.length ? step(key === "arrowleft" ? -1 : 1) : false) });
  return { looked, setLooked, keys };
}

export type ResultLook = ReturnType<typeof useResultLook>;

type ResultPaneProps = { set: string; look: ResultLook; chosen: string | null; onChoose?: ((imageId: string) => void) | null };

export function ResultPane({ set, look, chosen, onChoose = null }: ResultPaneProps): JSX.Element | null {
  const [view, setView] = usePref<BeforeAfterView>("frame_edit.compare", "split", { valid: (value) => VIEWS.some((each) => each === value) });
  const { looked } = look;
  if (!looked) return null;
  const said = { n: looked.frame + 1, r: looked.n };
  return <section class="fedit-compare" aria-label={t("the frame against a result")}>
    <span class="field-cap">{t("frame {n} · against result {r}", said)}</span>
    <BeforeAfter className="fedit-ba" before={api.framesets.thumbUrl(null, set, 640, looked.frame)}
      after={api.generate.imageUrl(looked.id)} view={view} />
    <div class="fedit-compare-row row gap-8">
      <Segmented label={t("show")} value={view} onChange={setView}
        options={[["split", t("before / after")], ["side", t("side by side")], ["flicker", t("flicker")]]} />
      <span class="grow"></span>
      {onChoose && <button type="button" class="btn filled small" disabled={chosen === looked.id}
        onClick={() => onChoose(looked.id)}>{t("use result {r} for frame {n}", said)}</button>}
    </div>
    <span class="hint">{t("a click on a result compares it with the frame; ← → step through them")}</span>
  </section>;
}
