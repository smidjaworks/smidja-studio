// The editor's actions on frames: remove the background (keyed here and saved as the set's next
// version, or through the host's onDerive), resize the set (its next version, A1), either of them
// as a new set under a name asked for, and the size report copied as markdown.

import { routes } from "./routes.js";
import { percent } from "../sizes.js";
import { imageDataOf } from "./pixels.js";
import { pad } from "../../../lib/format.js";
import { t, tn } from "../../../lib/i18n.js";
import { applyKey, ensureLoaded, exportStore } from "./store.js";
import { bgKnobs, resizeKnobs } from "./settings.js";
import { strayKnobs } from "./strays.js";
import type { Strays } from "./strays.js";
import type { EditStore } from "./store.js";
import type { Made } from "./routes.js";
import type { BgSettings } from "./settings.js";
import type { Live, Survey } from "./live.js";
import type { Toaster } from "../../../ui/banner.js";
import type { Frame } from "./model/types.js";

// What a host's onDerive is handed: the op and its knobs, with the hand work and the revision.
export type DeriveAsk = { op: string; [knob: string]: unknown };
export type OnDerive = (body: DeriveAsk) => Promise<unknown> | void;

export type ActionsEnv = {
  finishOps: (frames: Frame[]) => void;
  folder: string;
  keepWork: () => Promise<void>;
  live: Live;
  onDerive?: OnDerive | null;
  setBusy: StateSetter<boolean>;
  showBanner: Toaster;
  stage: { revision: string };
  store: EditStore;
  survey: Survey | null;
  targetIndices: () => number[];
  // Edit's save, saying what the page laid on the frames for it (frame_menus.ts).
  saveMade: (made: Made) => Promise<boolean>;
};

export type Actions = {
  removeBackground: (patch?: Partial<BgSettings>, only?: number[] | null) => Promise<void>;
  derive: (body: DeriveAsk, throws?: boolean) => Promise<void>;
  resizeSet: () => Promise<void>;
  // The take a "save as a new set…" names: the removal on the frames it would key, or the resize.
  removalAsked: () => DeriveAsk;
  resizeAsked: () => DeriveAsk;
  // The strays taken out of the frames the work goes to, but the finds kept.
  cleanStrays: (keep: Strays["keep"]) => Promise<void>;
  cleanAsked: (keep: Strays["keep"]) => DeriveAsk;
  report: () => Promise<void>;
};

// Keys every frame of `indices` in place, under one op each.
async function keyInPlace(env: ActionsEnv, indices: number[], knobs: ReturnType<typeof bgKnobs>): Promise<void> {
  const changed: Frame[] = [];
  for (const index of indices) {
    const f = await ensureLoaded(env.folder, index);
    // The key is made of the original; a turned frame is keyed as a new set (the host's derive).
    if (f.sourceOp && f.sourceOp.op === "transform") throw new Error(t("frame {n} is turned; remove the background before turning it", { n: index + 1 }));
    const keyed = await imageDataOf(await routes.keyed(index, knobs, env.stage.revision));
    applyKey(f, keyed, knobs);
    changed.push(f);
  }
  env.finishOps(changed);
}

// ``patch`` is a change to the panel's knobs that a caller has just set and
// that React may not have applied yet: compare's "use this".
// `only` keys those frames instead of this one and the checked (a filmstrip tile's menu).
// In a host that keeps versions the frames are the set's next version: keyed here, undoably, then
// saved as edit's save does, the version saying what made it (canvas RpGRbqPZ, B2; A1). A host
// without them derives. Without a host the key stays on the frames, unsaved. A new set instead is
// "save as a new set…" (removalAsked, through the host's derive).
async function removeBackground(env: ActionsEnv, patch: Partial<BgSettings> = {}, only: number[] | null = null): Promise<void> {
  const indices = only || env.targetIndices();
  const knobs = bgKnobs({ ...env.live.current.settings.bg, ...patch });
  if (env.onDerive && !env.live.current.keysHere) {
    await derive(env, { op: "remove-background", knobs, indices });
    return;
  }
  if (await keyedHere(env, indices, knobs) && env.onDerive) await env.saveMade({ op: "remove-background", knobs });
}

// The frames keyed in place, busy meanwhile; false when a key was refused (it is shown).
async function keyedHere(env: ActionsEnv, indices: number[], knobs: ReturnType<typeof bgKnobs>): Promise<boolean> {
  env.setBusy(true);
  try {
    await keyInPlace(env, indices, knobs);
    return true;
  } catch (error) {
    env.showBanner.error(error as Error); // whatever a key throws is shown as it is
    return false;
  } finally {
    env.setBusy(false);
  }
}

// A new set made from this one by the host; this page is made again on it,
// so nothing here changes. It stays busy until then: the new set's stage comes a
// moment later, and a look sent before it carries this set's revision (a 409). What the host
// throws is shown as it is, or, `throws`, thrown on for the dialog that asked to say.
async function derive(env: ActionsEnv, body: DeriveAsk, throws = false): Promise<void> {
  env.setBusy(true);
  try {
    await env.keepWork();
    // A take that is the set's next version replaces the current when the "…" says so (3A).
    const replace = body.into !== "set" && env.live.current.replace;
    await env.onDerive!({ ...body, frames: exportStore(env.store), revision: env.stage.revision, ...(replace ? { replace } : {}) }); // derive runs only with a host's onDerive
  } catch (error) {
    env.setBusy(false);
    if (throws) throw error;
    env.showBanner.error(error as Error);
  }
}

// The sizes as a markdown table, for a note or an issue; the page keeps no file of it.
function reportText(survey: Survey): { text: string; rows: number } {
  const rows = survey.frames.map(
    (f, i) => `| ${pad(i + 1, 3)} | ${f.height} px | ${f.off ? percent(f.drift) : t("within {n}%", { n: survey.flag })} |`
  );
  const text = [
    t("character height, {n} frames · median {median} px · {min}–{max} px",
      { n: survey.frames.length, median: survey.median, min: survey.min, max: survey.max }),
    "",
    t("| frame | height | against the median |"),
    "| ----- | ------ | ------------------ |",
    ...rows,
  ].join("\n");
  return { text, rows: rows.length };
}

async function report(env: ActionsEnv): Promise<void> {
  if (!env.survey) return;
  const { text, rows } = reportText(env.survey);
  try {
    await navigator.clipboard.writeText(text);
    env.showBanner.done(tn(rows, "copied the size report ({n} row)", "copied the size report ({n} rows)"));
  } catch (error) {
    env.showBanner.error(t("could not copy the report: {why}", { why: (error as Error).message || String(error) })); // the clipboard refuses with a DOMException
  }
}

export function makeActions(env: ActionsEnv): Actions {
  const cleanAsked = (keep: Strays["keep"]): DeriveAsk =>
    ({ op: "clean", clean: { ...strayKnobs(env.live.current.settings.strays), keep }, indices: env.targetIndices() });
  return {
    cleanAsked,
    cleanStrays: (keep) => derive(env, cleanAsked(keep)),
    removeBackground: (patch, only) => removeBackground(env, patch, only),
    derive: (body, throws) => derive(env, body, throws),
    resizeSet: () => derive(env, { op: "resize", size: resizeKnobs(env.live.current.settings.resize) }),
    removalAsked: () => ({ op: "remove-background", knobs: bgKnobs(env.live.current.settings.bg), indices: env.targetIndices() }),
    resizeAsked: () => ({ op: "resize", size: resizeKnobs(env.live.current.settings.resize) }),
    report: () => report(env),
  };
}
