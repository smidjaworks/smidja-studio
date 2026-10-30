"use strict";

// The frame at the size it will be saved at, in place of the editing canvas:
// what the server's resize preview answered, drawn at the largest whole zoom
// that fits so every saved pixel is the same number of screen pixels. Nothing
// is edited here; the tools work on the source view. Props only.

import { useLayoutEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { html } from "../../../lib/html.js";

export function ResizedView({ preview, index, frameCount, children }) {
  const viewport = useRef(null);
  const [room, setRoom] = useState({ w: 0, h: 0 });

  useLayoutEffect(() => {
    const v = viewport.current;
    if (!v) return undefined;
    const measure = () => setRoom({ w: v.clientWidth, h: v.clientHeight });
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(v);
    return () => observer.disconnect();
  }, []);

  const [w, h] = preview ? preview.to : [0, 0];
  const zoom = w && h ? Math.max(1, Math.floor(Math.min((room.w - 40) / w, (room.h - 40) / h))) : 1;

  return html`<div class="edit-viewport resized-view" ref=${viewport}>
    ${preview &&
    html`<img class="resized-frame" src=${preview.image} alt=${`frame ${index + 1} at ${w}×${h}`}
              style=${`width:${w * zoom}px;height:${h * zoom}px`} />`}
    <div class="hud top-left">
      <span class="hud-chip">frame ${index + 1} / ${frameCount}</span>
      ${preview && html`<span class="hud-chip">${w}×${h} · ${zoom}×</span>`}
    </div>
    ${!preview && html`<div class="hud centre hud-hint">sizing the set…</div>`}
    <div class="hud bottom-left hud-hint">the saved size · switch to source to edit</div>
    ${children}
  </div>`;
}
