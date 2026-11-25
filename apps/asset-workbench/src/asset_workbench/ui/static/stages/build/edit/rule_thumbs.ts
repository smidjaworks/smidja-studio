// The selection tab's rule tiles drawn from this frame (canvas Av9UErvhCUZhjEPSGzscG4, B): the
// frame small and dimmed, the pixels each rule would take lit over it, as background's method
// tiles show the frame keyed. Worked out here, by select.ts's own arithmetic (selectOn), never asked
// of the server.
//
// A take is thin (a band of 1 px on a 640 px frame), and taken on the frame and then shrunk it would
// vanish at tile size. So the frame is made small first, nearest-neighbour to the tile's side, and
// the rule runs on the small picture at its width scaled down, never under 1: at least one tile
// pixel of every take shows. It is a picture of what the rule takes, not a count of it.
//
// Drawn again a moment after the frame (its index or version) or the rule's knobs stop changing;
// nothing while the tiles show the rules' own pictures (rule_glyph.tsx). A frame with no see-through
// pixel has no edge for any rule to take: `bare`, and the tiles are greyed.

import { useEffect, useState } from "../../../vendor/hooks.module.js";
import { makeCanvas } from "./pixels.js";
import { MODES, selectOn, shown } from "./select.js";
import type { SelectRule } from "./select.js";
import type { Frame, Pixels } from "./model/types.js";

const SIDE = 32; // the tile picture's side (.seg-tile-thumb), one small pixel to a CSS pixel
const WAIT_MS = 250;
const MASK_ZOOM = 4;

// A rule's tile picture: the frame small, and its take as a mask the tile paints in the accent.
export type RulePicture = { frame: string; take: string };
export type RuleThumbs = { pictures: Record<string, RulePicture>; bare: boolean };

const NONE: RuleThumbs = { pictures: {}, bare: false };

type Small = { px: Pixels; width: number; height: number; scale: number };

// The frame's pixels made small, nearest-neighbour, its longer side SIDE (never made larger).
function smallOf(px: Pixels, width: number, height: number): Small {
  const scale = Math.min(1, SIDE / Math.max(width, height));
  const w = Math.max(1, Math.round(width * scale));
  const h = Math.max(1, Math.round(height * scale));
  const out = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) {
    const sy = Math.min(height - 1, Math.floor((y + 0.5) / scale));
    for (let x = 0; x < w; x++) {
      const sx = Math.min(width - 1, Math.floor((x + 0.5) / scale));
      out.set(px.subarray((sy * width + sx) * 4, (sy * width + sx) * 4 + 4), (y * w + x) * 4);
    }
  }
  return { px: out, width: w, height: h, scale };
}

// RGBA pixels as a picture's data URL, `zoom` times larger, nearest-neighbour: a mask is scaled
// smoothly by the browser (image-rendering does not reach it), so the take's is drawn large.
function urlOf(px: Pixels, width: number, height: number, zoom = 1): string {
  const small = makeCanvas(width, height);
  small.getContext("2d")!.putImageData(new ImageData(px, width, height), 0, 0); // a fresh canvas always has one
  if (zoom === 1) return small.toDataURL();
  const large = makeCanvas(width * zoom, height * zoom);
  const ctx = large.getContext("2d")!; // a fresh canvas always has one
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(small, 0, 0, large.width, large.height);
  return large.toDataURL();
}

// A 0/1 selection as a mask: taken pixels opaque, the rest clear.
function maskOf(selection: Uint8Array): Pixels {
  const out = new Uint8ClampedArray(selection.length * 4);
  for (let i = 0; i < selection.length; i++) if (selection[i]) out[i * 4 + 3] = 255;
  return out;
}

const hasSeeThrough = (px: Pixels): boolean => {
  for (let i = 3; i < px.length; i += 4) if (px[i] === 0) return true;
  return false;
};

// Every rule's picture on `frame`, with `rule`'s knobs; only whether it is bare without `wantPictures`.
export function ruleThumbsOf(frame: Frame, rule: SelectRule, wantPictures: boolean): RuleThumbs {
  const px = shown(frame);
  if (!hasSeeThrough(px)) return { pictures: {}, bare: true };
  if (!wantPictures) return NONE;
  const small = smallOf(px, frame.width, frame.height);
  const width = Math.max(1, Math.round(rule.width * small.scale));
  const picture = urlOf(small.px, small.width, small.height);
  const pictures = Object.fromEntries(MODES.map(({ value }) => {
    const { selection } = selectOn(small.px, small.width, small.height, { ...rule, mode: value, width, invert: false });
    return [value, { frame: picture, take: urlOf(maskOf(selection), small.width, small.height, MASK_ZOOM) }];
  }));
  return { pictures, bare: false };
}

type ThumbState = { key: string | null; thumbs: RuleThumbs };

// The tiles' pictures for `frame` (its `frameKey` says when it changed), drawn a moment after the
// frame and the knobs stand still; `wantPictures` false draws none and only says `bare`. The last
// pictures stay up meanwhile, so a dragged width or a stepped frame does not blank the tiles.
export function useRuleThumbs(frame: Frame | null, frameKey: string, rule: SelectRule, wantPictures: boolean): RuleThumbs {
  const key = `${frameKey}:${rule.width}:${rule.tolerance}:${rule.keepOutline}:${wantPictures}`;
  const [state, setState] = useState<ThumbState>({ key: null, thumbs: NONE });
  useEffect(() => {
    if (!frame) return undefined;
    const timer = setTimeout(() => setState({ key, thumbs: ruleThumbsOf(frame, rule, wantPictures) }), WAIT_MS);
    return () => clearTimeout(timer);
  }, [key, !!frame]);
  return frame && state.key ? state.thumbs : NONE;
}
