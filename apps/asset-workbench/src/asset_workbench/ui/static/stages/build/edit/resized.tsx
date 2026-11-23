// The frame at the size it will be saved at, in place of the editing canvas:
// what the server's resize preview answered, drawn at that size (100%), smaller
// only when it would not fit. Nothing is edited here; the tools work on the
// source view. Props only.

import type { ComponentChildren, JSX, RefObject } from "preact";
import { useLayoutEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { t } from "../../../lib/i18n.js";

type Room = { w: number; h: number };

type ResizedViewProps = {
  preview: Answer<"previewResize"> | null;
  index: number;
  frameCount: number;
  children?: ComponentChildren;
};

// The room the viewport has, followed as it changes size.
function useRoom(viewport: RefObject<HTMLDivElement | null>): Room {
  const [room, setRoom] = useState<Room>({ w: 0, h: 0 });
  useLayoutEffect(() => {
    const view = viewport.current;
    if (!view) return undefined;
    const measure = () => setRoom({ w: view.clientWidth, h: view.clientHeight });
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(view);
    return () => observer.disconnect();
  }, []);
  return room;
}

// The frame at its saved size: one saved pixel to one pixel of the page, as the source canvas's
// 100% is, so switching between them shows how much smaller (or larger) the save is. Only a frame
// saved larger than the room is drawn smaller, to fit it.
function savedZoom(w: number, h: number, room: Room): number {
  if (!w || !h || room.w <= 40 || room.h <= 40) return 1;
  return Math.min(1, (room.w - 40) / w, (room.h - 40) / h);
}

export function ResizedView({ preview, index, frameCount, children }: ResizedViewProps): JSX.Element {
  const viewport = useRef<HTMLDivElement | null>(null);
  const room = useRoom(viewport);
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
      {!preview && <div class="hud centre hud-hint">{t("sizing the set…")}</div>}
      <div class="hud bottom-left hud-hint">{t("the saved size · switch to source to edit")}</div>
      {children}
    </div>
  );
}
