// Decode frames (TODO canvas 2026-12-19, item 5, and the approved decode frames board): the parts
// framesource.tsx's dialog has only for a rendered clip. The clip over the rows with its facts
// (length, frame rate, frames: GET /generate/clip/{id}, the probe the player reads too), which
// frames the pick starts with, and the foot's outcome: how many frames the decode keeps, where.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { t, tn } from "../../lib/i18n.js";
import { usePref } from "../../lib/prefs.js";
import { Thumb, renderRef } from "../../shared/thumb.js";
import { FormRow } from "../../ui/form_rows.js";
import { Segmented } from "../../ui/toggles.js";

// What the pick step opens with: the frames it suggests, or every frame decoded.
export type PickStart = "suggested" | "every";
export type ClipFacts = Answer<"getRenderClip">;
type Clip = { id: string; prompt?: string | null; seed?: number | null };

// The clip's frames, frame rate and length; null while asked, or when it cannot be read.
export function useClipFacts(id: string): ClipFacts | null {
  const [answer] = useAnswer(() => (id ? api.generate.clip(id) : null), [id], { empty: null });
  return (answer as ClipFacts | null) ?? null;
}

// How many frames a decode keeps: those whose time is within the range (frame-extractor keeps a
// frame at the end's time too), at most `cap`. Null while the facts are not known.
export function framesOut(facts: ClipFacts | null, start: number | null, end: number | null, cap: number | null): number | null {
  if (!facts || !facts.fps || !facts.frames) return null;
  const first = start == null ? 0 : Math.max(0, Math.ceil(start * facts.fps - 1e-6));
  const last = end == null ? facts.frames - 1 : Math.min(facts.frames - 1, Math.floor(end * facts.fps + 1e-6));
  const count = Math.max(0, last - first + 1);
  return cap != null && cap > 0 ? Math.min(count, cap) : count;
}

// "seed 0 · 2.0 s · 24 fps · 48 frames": what the clip is, before anything is decoded.
function factsLine(clip: Clip, facts: ClipFacts | null): string {
  const parts = clip.seed != null ? [t("seed {seed}", { seed: clip.seed })] : [];
  if (facts && facts.frames > 0) {
    parts.push(t("{seconds} s", { seconds: facts.seconds.toFixed(1) }), t("{fps} fps", { fps: Math.round(facts.fps * 100) / 100 }),
      tn(facts.frames, "{n} frame", "{n} frames"));
  }
  return parts.join(" · ");
}

// The clip over the rows: its first frame, its prompt and its facts.
export function ClipFrom({ clip, facts }: { clip: Clip; facts: ClipFacts | null }): JSX.Element {
  const line = factsLine(clip, facts);
  return (
    <div class="import-clip" aria-label={t("from the clip")} role="group">
      <Thumb item={renderRef(clip.id)} lazy={false} />
      <div class="handoff-frame-text">
        <b title={clip.prompt || undefined}>{clip.prompt || t("no prompt recorded")}</b>
        {line && <span class="mono hint">{line}</span>}
      </div>
    </div>
  );
}

// Which frames the pick starts with; remembered.
export function usePickStart(): [PickStart, (start: PickStart) => void] {
  const [start, setStart] = usePref<PickStart>("import.pick_start", "suggested", { valid: (value) => value === "suggested" || value === "every" });
  return [start, setStart];
}

export function PickStartRow({ start, onStart }: { start: PickStart; onStart: (start: PickStart) => void }): JSX.Element {
  return (
    <FormRow label={t("start the pick with")} hint={t("suggested leaves out near-duplicates and blurred frames")}>
      <Segmented<PickStart> label={t("start the pick with")} value={start} onChange={onStart}
        options={[["suggested", t("suggested frames")], ["every", t("every frame")]]} />
    </FormRow>
  );
}

type OutcomeProps = { frames: number | null; name: string; start: PickStart; isLane: boolean };

// The foot's words: "48 frames → deer-walk · pick opens on the suggested ones".
export function DecodeOutcome({ frames, name, start, isLane }: OutcomeProps): JSX.Element {
  const then = isLane ? t("then on to a sheet") : start === "every" ? t("pick opens on every frame") : t("pick opens on the suggested ones");
  return <>{frames != null && <><b>{tn(frames, "{n} frame", "{n} frames")}</b>{" "}</>}{t("→ {name} · {then}", { name, then })}</>;
}
