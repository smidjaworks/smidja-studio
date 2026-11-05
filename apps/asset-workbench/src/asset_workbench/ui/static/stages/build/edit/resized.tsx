// The frame at the size it will be saved at, in place of the editing canvas:
// what the server's resize preview answered, drawn at the largest whole zoom
// that fits so every saved pixel is the same number of screen pixels. Nothing
// is edited here; the tools work on the source view. Props only.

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

export function ResizedView({ preview, index, frameCount, children }: ResizedViewProps): JSX.Element {
  const viewport = useRef<HTMLDivElement | null>(null);
  const room = useRoom(viewport);
  const [w, h] = preview && preview.to ? preview.to : [0, 0];
  const zoom = w && h ? Math.max(1, Math.floor(Math.min((room.w - 40) / w, (room.h - 40) / h))) : 1;

  return (
    <div class="edit-viewport resized-view" ref={viewport}>
      {preview &&
        <img class="resized-frame" src={preview.image} alt={t("frame {n} at {width}×{height}", { n: index + 1, width: w, height: h })}
          style={`width:${w * zoom}px;height:${h * zoom}px`} />}
      <div class="hud top-left">
        <span class="hud-chip">{t("frame {n} / {count}", { n: index + 1, count: frameCount })}</span>
        {preview && <span class="hud-chip">{w}×{h} · {zoom}×</span>}
      </div>
      {!preview && <div class="hud centre hud-hint">{t("sizing the set…")}</div>}
      <div class="hud bottom-left hud-hint">{t("the saved size · switch to source to edit")}</div>
      {children}
    </div>
  );
}
