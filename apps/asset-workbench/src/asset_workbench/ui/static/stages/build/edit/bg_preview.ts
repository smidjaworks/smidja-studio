// The background tab's preview (canvas RpGRbqPZ, B1): the frame on the canvas as the method and
// knobs now set would cut it, asked of the same keyed-frame route the method tiles use
// (`edit/frame/{i}`), once the knobs have stood still a moment. What the key takes is worked out
// here from the original and the keyed frame's alpha, as a picture whose alpha is how much of each
// pixel goes: the viewport tints it (`bg_preview_layer.tsx`). The last preview stays shown while
// the next is asked, so a knob dragged changes the picture rather than blanking it.

import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { errorText } from "../../../lib/i18n.js";
import { routes } from "./routes.js";
import { bgKnobs } from "./settings.js";
import { imageDataOf, makeCanvas } from "./pixels.js";
import type { EditorState } from "./editor_state.js";
import type { Frame, Pixels } from "./model/types.js";

// `keyed` and `removed` are object URLs, or `refused` says why the key gave no picture.
export type BgPreview = { index: number; key: string; keyed: string | null; removed: string | null; refused: string | null };

const PREVIEW_WAIT_MS = 250;

// How much of each pixel the key takes, as the alpha of a black picture.
function removedOf(orig: Pixels, keyed: ImageData): Promise<Blob | null> {
  const out = new ImageData(keyed.width, keyed.height);
  for (let i = 3; i < out.data.length; i += 4) out.data[i] = Math.max(0, orig[i] - keyed.data[i]);
  const canvas = makeCanvas(keyed.width, keyed.height);
  canvas.getContext("2d")!.putImageData(out, 0, 0); // a fresh canvas always has one
  return new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
}

async function previewOf(f: Frame, knobs: ReturnType<typeof bgKnobs>, key: string, revision: string): Promise<BgPreview> {
  const blob = await routes.keyed(f.index, knobs, revision);
  const removed = await removedOf(f.orig, await imageDataOf(blob));
  return { index: f.index, key, keyed: URL.createObjectURL(blob), removed: removed && URL.createObjectURL(removed), refused: null };
}

function revoke(preview: BgPreview | null): void {
  if (preview?.keyed) URL.revokeObjectURL(preview.keyed);
  if (preview?.removed) URL.revokeObjectURL(preview.removed);
}

// A turned frame no longer stands where its original did, so the key of the original cannot be laid on it.
const asOriginal = (f: Frame): boolean => f.width === f.origSize.width && f.height === f.origSize.height;

// The preview of the frame shown, or null while preview is off, the first one is asked, or the
// frame is turned. One ask at a time: one the knobs have moved past is not shown.
export function useBgPreview(s: EditorState, frame: Frame | null): BgPreview | null {
  const knobs = bgKnobs(s.settings.bg);
  const key = `${s.active}:${JSON.stringify(knobs)}`;
  const isOn = s.bgPreview && !s.comparing && !!frame && asOriginal(frame);
  const [shown, setShown] = useState<BgPreview | null>(null);
  const show = (next: BgPreview | null) => setShown((was) => { if (was !== next) revoke(was); return next; });
  useEffect(() => (isOn ? undefined : show(null)), [isOn]);
  useEffect(() => {
    if (!isOn || !frame) return undefined;
    let cancelled = false;
    const timer = setTimeout(() => {
      previewOf(frame, knobs, key, s.stage.revision)
        .then((made) => (cancelled ? revoke(made) : show(made)))
        .catch((error: unknown) => !cancelled && show({ index: frame.index, key, keyed: null, removed: null, refused: errorText(error) }));
    }, PREVIEW_WAIT_MS);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [isOn, key]);
  const latest = useRef(shown);
  latest.current = shown;
  useEffect(() => () => revoke(latest.current), []);
  return isOn && shown && shown.index === s.active ? shown : null;
}
