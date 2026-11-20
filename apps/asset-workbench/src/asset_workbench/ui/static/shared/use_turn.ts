// The quick turn's state (turn_strip.tsx): the steps taken on the picture shown, the picture with
// them laid on (drawn here, so the change previews in place), a crop being drawn, and keeping
// them as a new asset or in the picture's place. Nothing is sent until a keep.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { t } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { useLoadedImage } from "../lib/load_image.js";
import { comesToNothing, cropStep, turnedCanvas } from "./turn_model.js";
import type { CropBox, Size, TurnOp, TurnStep } from "./turn_model.js";

export type KeptPicture = Answer<"turnPicture">;

// What a viewer says of the picture the strip turns: its library id and name, why it cannot be
// replaced (null when it can), what follows a keep, and the way on to its edit page.
export type TurnTarget = {
  id: string;
  label: string;
  replaceWhy: string | null;
  onKept: (kept: KeptPicture) => void;
  onEditor?: (() => void) | null;
};

export type Preview = { url: string; size: Size };

// The picture's pixels, read once the first step or crop asks for them; one that cannot be read
// is said, and the strip shows the picture unturned.
function usePicture(src: string, wanted: boolean): HTMLImageElement | null {
  const showBanner = useBanner();
  return useLoadedImage(wanted ? src : null, (error) => showBanner.error(error));
}

function usePreview(image: HTMLImageElement | null, steps: TurnStep[]): Preview | null {
  const [preview, setPreview] = useState<Preview | null>(null);
  useEffect(() => {
    if (!image) { setPreview(null); return; }
    const canvas = turnedCanvas(image, steps);
    setPreview({ url: canvas.toDataURL("image/png"), size: { width: canvas.width, height: canvas.height } });
  }, [image, steps]);
  return preview;
}

export function useTurn(src: string, target: TurnTarget) {
  const [steps, setSteps] = useState<TurnStep[]>([]);
  const [cropping, setCropping] = useState(false);
  const image = usePicture(src, steps.length > 0 || cropping);
  const preview = usePreview(image, steps);
  const keeping = useAction();
  const turn = (op: TurnOp) => { setCropping(false); setSteps((now) => [...now, { op }]); };
  const crop = (box: CropBox) => {
    const step = preview ? cropStep(box, preview.size) : null;
    setCropping(false);
    if (step) setSteps((now) => [...now, step]);
  };
  const sent = () => steps.map(({ op, x = 0, y = 0, w = 0, h = 0 }) => ({ op, x, y, w, h }));
  const keep = (how: "new" | "replace") => keeping.run(() => api.assets.turn({ library_id: target.id, steps: sent(), keep: how }), {
    say: how === "new" ? t("kept as a new asset") : t("replaced; the picture it showed waits in dropped"),
    onDone: (kept) => { setSteps([]); target.onKept(kept); },
  });
  return {
    steps, cropping, preview, busy: keeping.busy, changed: steps.length > 0 && !comesToNothing(steps),
    turn, crop, keep, setCropping,
    undo: () => setSteps((now) => now.slice(0, -1)),
    clear: () => { setSteps([]); setCropping(false); },
  };
}

export type Turn = ReturnType<typeof useTurn>;
