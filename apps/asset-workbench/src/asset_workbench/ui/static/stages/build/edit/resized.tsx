// The frame at the size it will be saved at, in place of the editing canvas:
// what the server's resize preview answered, drawn at that size (100%), smaller
// only when it would not fit. Nothing is edited here; the tools work on the
// source view. Props only.

import type { ComponentChildren, JSX } from "preact";
import { useRef } from "../../../vendor/hooks.module.js";
import { t } from "../../../lib/i18n.js";
import { useElementSize, type ElementSize } from "../../../lib/hooks.js";
import { FIT_MARGIN } from "./view.js";

type ResizedViewProps = {
  preview: Answer<"previewResize"> | null;
  index: number;
  frameCount: number;
  children?: ComponentChildren;
};

// The frame at its saved size: one saved pixel to one pixel of the page, as the source canvas's
// 100% is, so switching between them shows how much smaller (or larger) the save is. Only a frame
// saved larger than the room is drawn smaller, to fit it.
function savedZoom(w: number, h: number, room: ElementSize): number {
  if (!w || !h || room.width <= FIT_MARGIN || room.height <= FIT_MARGIN) return 1;
  return Math.min(1, (room.width - FIT_MARGIN) / w, (room.height - FIT_MARGIN) / h);
}

export function ResizedView({ preview, index, frameCount, children }: ResizedViewProps): JSX.Element {
  const viewport = useRef<HTMLDivElement | null>(null);
  const room = useElementSize(viewport);
  const [w, h] = preview && preview.to ? preview.to : [0, 0];
  const zoom = savedZoom(w, h, room);

  return (
    <div class="edit-viewport resized-view" ref={viewport}>
      {preview &&
        <img class="resized-frame" src={preview.image} alt={t("frame {n} at {width}×{height}", { n: index + 1, width: w, height: h })}
          style={`width:${w * zoom}px;height:${h * zoom}px`} />}
      <div class="hud top-left">
        <span class="hud-chip">{t("frame {n} / {count}", { n: index + 1, count: frameCount })}</span>
        {preview && <span class="hud-chip resized-scale">{w}×{h} · {Math.round(zoom * 100)}%</span>}
      </div>
      {!preview && <div class="hud centre">{t("sizing the set…")}</div>}
      <div class="hud bottom-left">{t("the saved size · switch to source to edit")}</div>
      {children}
    </div>
  );
}
