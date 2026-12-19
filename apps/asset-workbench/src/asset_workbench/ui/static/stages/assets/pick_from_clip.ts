// A clip's frames decoded for the pick (pick from a clip canvas 2026-11-22, P1): the clip, or the
// range its player handed over, is decoded into a new frame set under a free name (the clip's
// prompt, then -2, -3…), and the pick step opens on it. Build sprites on one clip does it at once;
// decode frames… asks first (stages/build/framesource.tsx) and holds the same note (`holdDecoded`).
// The note the pick step's band reads (shared/clip_pick.ts) says what was made, the sets made from
// the same clip before, and the ways back: to the assets as they were, or with the clip open to set
// its range again.

import { useRef } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { hashParams } from "../../lib/route.js";
import { t } from "../../lib/i18n.js";
import { useProgress } from "../../state/progress.js";
import type { Track } from "../../state/progress_context.js";
import { freeName } from "../../shared/replace_set.js";
import { holdClipPick } from "../../shared/clip_pick.js";
import type { ClipPick } from "../../shared/clip_pick.js";
import { clipName } from "../build/framesource.js";
import type { ImportRender } from "../build/framesource.js";
import type { Toaster } from "../../ui/banner.js";
import type { AssetsWays } from "./use_handoffs.js";

type FrameSet = Schema<"FrameSet">;
type FrameSetSummary = Schema<"FrameSetSummary">;
// The clip: the render decoded, and its entry here, which opens it in the viewer again.
export type ClipToPick = { render: ImportRender; entry: string };

// The names of the sets made from the same clip before the one just made (by the rendered clip
// their rows name, else by the clip file's name).
async function earlierOf(name: string): Promise<string[]> {
  const sets = (await api.build.sets()).sets;
  const made = sets.find((set) => set.name === name);
  const sameClip = (set: FrameSetSummary) => (made?.source_render_id ? set.source_render_id === made.source_render_id
    : !!made?.origin && set.origin === made.origin);
  return sets.filter((set) => set.name !== name && sameClip(set)).map((set) => set.name);
}

// The clip decoded into a new set, and the sets made from it before; null when the decode was stopped.
async function readClip(render: ImportRender, track: Track): Promise<{ made: FrameSet; earlier: string[] } | null> {
  const before = (await api.build.sets()).sets;
  const name = freeName(clipName(render), new Set(before.map((set) => set.name)));
  const range = render.range && render.range.label ? render.range : null;
  const body = { source: "video" as const, name, mode: "new" as const, render_id: render.id,
    start: range ? range.start ?? null : null, end: range ? range.end ?? null : null };
  const result = await track(t("decoding video"), (id: string) => api.build.importFrames(body, id), { stage: "import" });
  if ("cancelled" in result) return null;
  return { made: result, earlier: await earlierOf(result.name) };
}

// What the band is told: the set, its range, and where its ways back go (the address as it is now).
function noteOf(clip: ClipToPick, made: FrameSet, earlier: string[], params: Record<string, string>): ClipPick {
  const range = clip.render.range && clip.render.range.label ? clip.render.range.label : "";
  return {
    set: made.name, frames: made.frames.length, range, earlier,
    back: { place: "assets", params },
    again: { place: "assets", params: { ...params, state: params.state || "all", item: clip.entry } },
  };
}

// A set the decode frames dialog made of a clip (TODO canvas 2026-12-19, item 5): the band's note
// held before the pick step opens, which starts on every frame when the dialog said so.
export async function holdDecoded(clip: ClipToPick, made: FrameSet, isEvery: boolean): Promise<void> {
  const params = hashParams();
  const earlier = await earlierOf(made.name).catch(() => []);
  holdClipPick({ ...noteOf(clip, made, earlier, params), isEvery });
}

// Picks a clip's frames: one decode at a time; a stop says nothing was added.
export function usePickFromClip(onBuilt: AssetsWays["onBuilt"], showBanner: Toaster) {
  const track = useProgress();
  const isReading = useRef(false);
  const read = async (clip: ClipToPick, params: Record<string, string>) => {
    const answer = await readClip(clip.render, track);
    if (!answer) { showBanner(t("stopped: nothing was added")); return; }
    holdClipPick(noteOf(clip, answer.made, answer.earlier, params));
    if (onBuilt) onBuilt(answer.made, "pick");
  };
  return (clip: ClipToPick) => {
    if (isReading.current) return;
    isReading.current = true;
    // The address is taken before anything changes it (a viewer closing drops its item).
    const params = hashParams();
    read(clip, params).catch(showBanner.error).finally(() => { isReading.current = false; });
  };
}
