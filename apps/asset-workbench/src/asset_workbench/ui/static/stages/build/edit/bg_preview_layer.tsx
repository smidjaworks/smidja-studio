// The background preview over the frame (canvas RpGRbqPZ, B1): left of the split the frame as it
// is (the canvas under it), right of it the frame as the knobs would cut it, on the see-through
// squares, with what the key takes tinted red (`.bg-preview-tint`, --accent-danger at 40%). The
// pictures are bg_preview.ts's; the split is the shared `SplitHandle`. Nothing here takes the
// pointer but the split's grip, so a stroke still lands on the frame.

import type { JSX } from "preact";
import { SplitHandle } from "../../../ui/split_handle.js";
import { t } from "../../../lib/i18n.js";
import type { BgPreview } from "./bg_preview.js";

type BgPreviewLayerProps = { preview: BgPreview; split: number; onSplit: (at: number) => void; what: string };

export function BgPreviewLayer({ preview, split, onSplit, what }: BgPreviewLayerProps): JSX.Element {
  const clip = `clip-path:inset(0 0 0 ${split * 100}%)`;
  return (
    <div class="bg-preview">
      <div class="bg-preview-after" style={clip}>
        {preview.removed && <span class="bg-preview-tint" style={`mask-image:url(${preview.removed});-webkit-mask-image:url(${preview.removed})`}></span>}
        {preview.keyed && <img class="bg-preview-keyed" src={preview.keyed} alt={t("the frame as these knobs would cut it")} draggable={false} />}
      </div>
      <span class="bg-preview-label before">{t("before")}</span>
      <span class={"bg-preview-label after" + (preview.refused ? " refused" : "")}>{preview.refused || what}</span>
      <SplitHandle at={split} onMove={onSplit} label={t("move the split between before and after")} />
    </div>
  );
}
