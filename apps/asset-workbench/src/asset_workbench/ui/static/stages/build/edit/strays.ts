// The strays tab's look at the frames (canvas 4iZcsUGqedUDkCD4tNUeX3, A): what a background removal
// left behind, asked of the server (`edit/strays`) while the tab is on screen, for the frames the
// work goes to. The finds are marked on the canvas (stray_marks.tsx) and counted on the filmstrip;
// a find the person clicks is kept, by its id, so the clean leaves it alone. The clean itself is the
// host's derive (actions.ts `cleanAsked`), the set's next version.

import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { errorText } from "../../../lib/i18n.js";
import { routes } from "./routes.js";
import { exportStore } from "./store.js";
import type { EditorState } from "./editor_state.js";
import type { StraySettings } from "./settings.js";
import type { BgPreview } from "./bg_preview.js";

export type StrayFrame = Schema<"StrayFrame">;
export type StrayFind = Schema<"StrayFind">;
export type StrayKind = StrayFind["kind"];
export type StrayKnobs = Schema<"StrayKnobs">;
type Keep = Record<number, string[]>;

export type Strays = {
  isOn: boolean;
  // The frames looked at, by index, and the one on the canvas; empty until the first answer.
  frames: Map<number, StrayFrame>;
  here: StrayFrame | null;
  keep: Keep;
  refused: string | null;
  // The find "next find" stands on, and going to the next.
  at: string | null;
  goNext: () => void;
  toggle: (id: string) => void;
  keepNone: () => void;
  isPreviewing: boolean;
  setPreviewing: (on: boolean) => void;
  preview: BgPreview | null;
};

const LOOK_WAIT_MS = 300;
// "next find" comes at least this near, so one pixel can be seen.
const NEAR_ZOOM = 8;

// The settings as the server's look and the clean spell them.
export function strayKnobs(s: StraySettings): StrayKnobs {
  return {
    leftover: s.leftover, speck: s.speck, pinhole: s.pinhole, odd: s.odd,
    background: s.mode === "colour" ? s.colour : null, tolerance: s.tolerance,
    speck_size: s.speckSize, leftover_size: s.leftoverSize, enclosed: s.enclosed,
    // "size" is the page's word for a grid the user counted; the server takes the number.
    grid: s.grid === "size" ? s.cell : s.grid,
  };
}

// Every find of the frames, in the order "next find" goes through them.
export function findsInOrder(frames: Map<number, StrayFrame>): { frame: number; find: StrayFind }[] {
  return [...frames.values()].sort((a, b) => a.frame - b.frame)
    .flatMap((looked) => looked.finds.map((find) => ({ frame: looked.frame, find })));
}

export type StrayCounts = Record<StrayKind, number> & { all: number; pixels: number; kept: number; enclosed: number };

// How many finds of each kind the clean would take, over the frames.
export function strayCounts(frames: Map<number, StrayFrame>): StrayCounts {
  const counts = { leftover: 0, speck: 0, pinhole: 0, odd: 0, all: 0, pixels: 0, kept: 0, enclosed: 0 };
  for (const looked of frames.values()) {
    for (const find of looked.finds) {
      counts[find.kind] += 1;
      counts.all += 1;
      counts.pixels += find.pixels;
    }
    counts.kept += looked.kept.length;
    counts.enclosed += looked.enclosed;
  }
  return counts;
}

type Looked = { frames: Map<number, StrayFrame>; image: { index: number; url: string } | null; refused: string | null };
const NOTHING: Looked = { frames: new Map(), image: null, refused: null };

type LookAsk = { isOn: boolean; targets: number[]; keep: Keep; isPreviewing: boolean };

// The server's look at the frames, asked again a moment after the knobs, the hand work, the kept
// finds or the frames change; one the page has moved past is aborted. Not while busy, as the size
// survey (editor_effects.ts): the frames may be changing under it.
function useLook(s: EditorState, { isOn, targets, keep, isPreviewing }: LookAsk): Looked {
  const [looked, setLooked] = useState<Looked>(NOTHING);
  const knobs = strayKnobs(s.settings.strays);
  const preview = isPreviewing ? s.active : null;
  const asked = JSON.stringify([knobs, targets, keep, preview]);
  useEffect(() => {
    if (!isOn) setLooked(NOTHING);
    if (!isOn || s.busy || !s.frames.length) return undefined;
    const look = new AbortController();
    const timer = setTimeout(() => {
      routes.strays({ frames: exportStore(s.store), knobs, indices: targets, keep, preview, revision: s.stage.revision }, look.signal)
        .then((answer) => !look.signal.aborted && setLooked({
          frames: new Map(answer.frames.map((frame) => [frame.frame, frame])),
          image: answer.image && preview !== null ? { index: preview, url: answer.image } : null, refused: null,
        }))
        .catch((error: unknown) => !look.signal.aborted && setLooked({ ...NOTHING, refused: errorText(error) }));
    }, LOOK_WAIT_MS);
    return () => { look.abort(); clearTimeout(timer); };
  }, [isOn, asked, s.tick, s.busy, s.frames.length, s.stage.revision]);
  return looked;
}

// The canvas brought to a find of the frame on it: near enough to see, the find in the middle.
function showFind(s: EditorState, find: StrayFind): void {
  const view = s.viewport.current;
  if (!view) return;
  const zoom = Math.max(s.live.current.zoom, NEAR_ZOOM);
  const [x, y, w, h] = find.box;
  s.setZoom(zoom);
  s.setPan({ x: Math.round(view.clientWidth / 2 - (x + w / 2) * zoom), y: Math.round(view.clientHeight / 2 - (y + h / 2) * zoom) });
}

type Stood = { frame: number; find: StrayFind };

// The next find after the one stood on, over every frame looked at, round again after the last. A
// find of another frame opens that frame first; the canvas goes to it once the frame is there.
function useNextFind(s: EditorState, frames: Map<number, StrayFrame>): { at: string | null; goNext: () => void } {
  const [stood, setStood] = useState<Stood | null>(null);
  const isHere = !!stood && stood.frame === s.active;
  useEffect(() => { if (stood && isHere) showFind(s, stood.find); }, [stood, isHere]);
  const goNext = () => {
    const all = findsInOrder(frames);
    if (!all.length) return;
    const last = stood ? all.findIndex((one) => one.frame === stood.frame && one.find.id === stood.find.id) : -1;
    const from = last >= 0 ? last + 1 : Math.max(0, all.findIndex((one) => one.frame >= s.active));
    const next = all[from % all.length];
    setStood(next);
    if (next.frame !== s.active) s.setActive(next.frame);
  };
  return { at: stood && isHere ? stood.find.id : null, goNext };
}

type KeepState = { keep: Keep; toggle: (id: string) => void; keepNone: () => void };

// The finds kept, by frame. Another version is other frames: what was kept on the ones before says
// nothing of them.
function useKeep(s: EditorState): KeepState {
  const [keep, setKeep] = useState<Keep>({});
  const revision = useRef(s.stage.revision);
  useEffect(() => {
    if (revision.current !== s.stage.revision) setKeep({});
    revision.current = s.stage.revision;
  }, [s.stage.revision]);
  const toggle = (id: string) => setKeep((was) => {
    const held = was[s.active] ?? [];
    return { ...was, [s.active]: held.includes(id) ? held.filter((one) => one !== id) : [...held, id] };
  });
  return { keep, toggle, keepNone: () => setKeep({}) };
}

export function useStrays(s: EditorState, targets: number[]): Strays {
  const isOn = !!s.onDerive && !s.isAi && !s.comparing && s.shown.includes("strays");
  const { keep, toggle, keepNone } = useKeep(s);
  const [isPreviewing, setPreviewing] = useState(false);
  const { frames, image, refused } = useLook(s, { isOn, targets, keep, isPreviewing });
  const { at, goNext } = useNextFind(s, frames);
  const url = isOn && isPreviewing && image && image.index === s.active ? image.url : null;
  return {
    isOn, frames, here: frames.get(s.active) ?? null, keep, refused, at, goNext, toggle, keepNone, isPreviewing, setPreviewing,
    preview: url ? { index: s.active, key: "strays", keyed: url, removed: null, refused: null } : null,
  };
}
