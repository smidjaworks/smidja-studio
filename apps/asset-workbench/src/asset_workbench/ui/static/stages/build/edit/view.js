"use strict";

// Zoom and pan of the canvas: fit the frame, zoom about a point (whole steps from 1x up, so every/n// pixel is the same size on screen) and the real size.

import { useEffect } from "../../../vendor/hooks.module.js";

const MIN_ZOOM = 0.25;
const MAX_ZOOM = 32;

export function makeView(env) {
  const { active, live, pan, setCorners, setLasso, setLoop, setPan, setRubber, setZoom, settings, viewport, zoom } = env;

  function fit(f) {
    const v = viewport.current;
    if (!v || !f) return;
    const vw = v.clientWidth;
    const vh = v.clientHeight;
    let z = Math.min(MAX_ZOOM, (vw - 40) / f.width, (vh - 40) / f.height);
    z = z >= 1 ? Math.floor(z) : Math.max(MIN_ZOOM, z);
    setZoom(z);
    setPan({ x: Math.round((vw - f.width * z) / 2), y: Math.round((vh - f.height * z) / 2) });
  }

  function zoomBy(factor, centre) {
    const { zoom: z0, pan: p0 } = live.current;
    const v = viewport.current;
    if (!v) return; // compare or the saved size is showing, with no canvas to zoom
    const c = centre || { x: v.clientWidth / 2, y: v.clientHeight / 2 };
    let z = z0 * factor;
    // From 1x up, whole zooms only, so every pixel is the same size on screen; always a step.
    if (z >= 1) z = factor > 1 ? Math.max(Math.round(z), Math.floor(z0) + 1) : Math.min(Math.round(z), Math.ceil(z0) - 1);
    z = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, z));
    setPan({ x: c.x - ((c.x - p0.x) * z) / z0, y: c.y - ((c.y - p0.y) * z) / z0 });
    setZoom(z);
  }

  // The frame at one screen pixel to a pixel, in the middle: its real size.
  function actualSize(f) {
    const v = viewport.current;
    if (!v || !f) return;
    setZoom(1);
    setPan({ x: Math.round((v.clientWidth - f.width) / 2), y: Math.round((v.clientHeight - f.height) / 2) });
  }

  useEffect(() => {
    setCorners(null);
    setRubber(null);
    setLasso(null);
    setLoop(null);
  }, [settings.tool, settings.anchors.place, settings.anchors.shape, active]);

  return { fit, zoomBy, actualSize };
}
