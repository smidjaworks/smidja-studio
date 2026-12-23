// The page's tool settings, kept across remounts like the frames are (store.ts), and remembered
// between visits: what each knob is, its default, and the knobs as the server's routes spell them.

import { layOver, remember, remembered } from "../stage_hooks.js";
import type { How } from "./model/mask.js";
import type { Edges } from "./model/transform.js";
import type { MarkKind } from "./anchors.js";
import type { SelectRule } from "./select.js";
import { DEFAULT_FLAG } from "../sizes.js";

export type BgSettings = {
  method: string; mode: string; colour: string; tolerance: number; soft: number; despill: boolean; defringe: number;
  everywhere: boolean; border: number; grid: string; cell: number; haloWidth: number; haloTolerance: number;
  outlineDark: number; outlineGap: number;
};
// `preset` is "source", "art", a side in pixels as a string, or "custom" for `width` x `height`
// (which hold what is typed, so a number or the text of one).
type Resize = Schema<"ResizeKnobs">;
export type ResizeSettings = {
  preset: string; width: number | string; height: number | string; fit: Resize["fit"]; anchor: Resize["anchor"]; resample: Resize["resample"];
  trim: boolean;
};
// `reference` is the frame whose own height is the target when `target` is "frame".
export type CharacterSettings = {
  target: string; height: number | string; anchor: Schema<"NormaliseKnobs">["anchor"]; flag: number | string;
  resample: Schema<"NormaliseKnobs">["resample"]; grow: boolean; reference?: number;
};
export type AnchorSettings = { place: MarkKind; point: string; follow: boolean; shape: string; simplify: number; convex: boolean };
// `snap` is what a dragged side of the canvas lands on ("off" or a number), `anchor` the cell (0-8) the
// picture stays at as a size is typed.
export type CanvasSettings = { snap: string; anchor: string };
export type TransformSettings = { edges: Edges; pixels: string };

// `mode` is where the background's colour comes from: "removed" (read off the frame before its cut)
// or "colour" (chosen); `more` whether the seldom-touched knobs are shown.
export type StraySettings = {
  leftover: boolean; speck: boolean; pinhole: boolean; odd: boolean; mode: string; colour: string; tolerance: number;
  speckSize: number; leftoverSize: number; enclosed: boolean; grid: string; cell: number; more: boolean;
};

export type EditSettings = {
  tool: string; size: number; hardness: number; opacity: number; pressure: boolean; colour: string;
  pixelSize: number; pencilMode: string; pixelGrid: boolean; pickerWindow: number; pickerClose: number;
  tolerance: number; contiguous: boolean; selectHow: How; select: SelectRule; moreKnobs: boolean; guides: boolean;
  bg: BgSettings; resize: ResizeSettings; character: CharacterSettings; anchors: AnchorSettings; transform: TransformSettings;
  strays: StraySettings; canvas: CanvasSettings;
};

// A change to the settings: any knob, and part of a nested group.
export type SettingsPatch = Partial<Omit<EditSettings, "bg" | "resize" | "character" | "anchors" | "select" | "transform" | "strays" | "canvas">> & {
  bg?: Partial<BgSettings>;
  resize?: Partial<ResizeSettings>;
  character?: Partial<CharacterSettings>;
  anchors?: Partial<AnchorSettings>;
  select?: Partial<SelectRule>;
  transform?: Partial<TransformSettings>;
  strays?: Partial<StraySettings>;
  canvas?: Partial<CanvasSettings>;
};

// How far from a plain background's colour still counts as it.
const PLAIN_TOLERANCE = 12;

export const SETTINGS: EditSettings = {
  tool: "eraser",
  size: 20,
  hardness: 80,
  opacity: 100,
  pressure: true,
  colour: "#ff3b30",
  // The pencil: how many pixels a click covers, and whether it paints or takes them away.
  pixelSize: 1,
  pencilMode: "draw",
  // The grid between pixels, drawn when they are big enough to tell apart.
  pixelGrid: true,
  // The picker's nearby shades: the window of pixels it reads (odd, a side) and how close a shade must be.
  pickerWindow: 15,
  pickerClose: 12,
  // The magic wand: how near a colour must be to the one clicked, and whether only the region it is in.
  tolerance: 30,
  contiguous: true,
  // How the wand and the lasso lay what they pick onto the selection (select.ts HOWS); shift and alt override.
  selectHow: "replace",
  // The selection section (select.ts): the rule that picks pixels and how far a darker/lighter step
  // goes (percent). The magic wand's tolerance and contiguous are the two above.
  select: { mode: "band", width: 1, tolerance: 20, keepOutline: true, shade: 20 },
  // Whether background's seldom-touched knobs are shown. (Where the panel's tabs sit is a pref of
  // its own, `edit.docks`.)
  moreKnobs: false,
  // The median, the foot line and the frame's character box drawn over the picture.
  guides: false,
  bg: {
    method: "smooth", mode: "auto", colour: "#ffffff", tolerance: PLAIN_TOLERANCE, soft: 0, despill: false, defringe: 2,
    everywhere: false, border: 1, grid: "off", cell: 8, haloWidth: 2, haloTolerance: 128, outlineDark: 60, outlineGap: 1,
  },
  // The size the set is saved at. `preset` is "source", "art", a side in
  // pixels as a string, or "custom" for `width` x `height`.
  resize: {
    preset: "source", width: 64, height: 64, fit: "pad", anchor: "centre", resample: "snap", trim: true,
  },
  // The character's size across the set (size.py): the height frames are brought to ("median", or
  // a typed `height`), where they stand, how far off is off, and how a rescaled frame is resampled.
  character: { target: "median", height: 64, anchor: "feet", flag: DEFAULT_FLAG, resample: "nearest", grow: false },
  // The anchors tool (anchors.ts): what a click places, the selected point's
  // name, and whether a frame with no pivot is saved with one on its feet.
  anchors: { place: "pivot", point: "", follow: true, shape: "rect", simplify: 50, convex: false },
  // The transform tool (transforming.ts): what a turn does at the edges ("grow" the canvas or
  // "crop"), how a free angle resamples ("nearest" keeps pixel art crisp, "smooth").
  transform: { edges: "grow", pixels: "nearest" },
  // The canvas tool (canvas_sizing.ts).
  canvas: { snap: "off", anchor: "4" },
  // The strays tab (strays.ts): what is looked for, and what counts; sprite-cleaner's own defaults.
  strays: {
    leftover: true, speck: true, pinhole: true, odd: false, mode: "removed", colour: "#ffffff", tolerance: 48,
    speckSize: 4, leftoverSize: 16, enclosed: false, grid: "off", cell: 8, more: false,
  },
};

// What the host remembers is laid over SETTINGS once, on the first mount of
// the session; after that the module object is the truth. The tool in hand
// is not remembered: a reload starts on the eraser.
let recalled = false;
export function recallSettings(): EditSettings {
  if (recalled) return SETTINGS;
  recalled = true;
  const { tool, bg, resize, character, anchors, select, transform, strays, canvas, ...rest } = SETTINGS;
  const saved = remembered("edit.settings", { ...rest, bg: null, resize: null, character: null, anchors: null, select: null, transform: null, strays: null, canvas: null });
  const { bg: savedBg, resize: savedResize, character: savedCharacter, anchors: savedAnchors, select: savedSelect, transform: savedTransform, strays: savedStrays, canvas: savedCanvas, ...kept } = saved;
  Object.assign(SETTINGS, kept);
  SETTINGS.bg = layOver(bg, savedBg);
  SETTINGS.resize = layOver(resize, savedResize);
  SETTINGS.character = layOver(character, savedCharacter);
  SETTINGS.anchors = layOver(anchors, savedAnchors);
  SETTINGS.select = layOver(select, savedSelect);
  SETTINGS.transform = layOver(transform, savedTransform);
  SETTINGS.strays = layOver(strays, savedStrays);
  SETTINGS.canvas = layOver(canvas, savedCanvas);
  return SETTINGS;
}

export function rememberSettings(settings: EditSettings): void {
  const { tool, ...kept } = settings;
  remember("edit.settings", kept);
}

// The settings with every group copied, so a change to one never reaches the module's object.
export function copied(now: EditSettings): EditSettings {
  return {
    ...now, bg: { ...now.bg }, resize: { ...now.resize }, character: { ...now.character }, anchors: { ...now.anchors },
    select: { ...now.select }, transform: { ...now.transform }, strays: { ...now.strays }, canvas: { ...now.canvas },
  };
}

// `patch` laid over `was`, a group merged with what it had.
export function patched(was: EditSettings, patch: SettingsPatch): EditSettings {
  return {
    ...was,
    ...patch,
    bg: { ...was.bg, ...(patch.bg || {}) },
    resize: { ...was.resize, ...(patch.resize || {}) },
    character: { ...was.character, ...(patch.character || {}) },
    anchors: { ...was.anchors, ...(patch.anchors || {}) },
    select: { ...was.select, ...(patch.select || {}) },
    transform: { ...was.transform, ...(patch.transform || {}) },
    strays: { ...was.strays, ...(patch.strays || {}) },
    canvas: { ...was.canvas, ...(patch.canvas || {}) },
  };
}

// The size knobs as the save and the preview take them; null keeps the frames'
// own size.
export type ResizeKnobs = Pick<Resize, "fit" | "anchor" | "resample" | "trim"> & ({ art: true } | { width: number; height: number });

export function resizeKnobs(resize: ResizeSettings): ResizeKnobs | null {
  const { preset, fit, anchor, resample, trim } = resize;
  if (preset === "source") return null;
  // The art's own size reads no fit, anchor or resample: they go as the server's defaults.
  if (preset === "art") return { art: true, fit: "pad", anchor: "centre", resample: "snap", trim };
  const width = preset === "custom" ? Number(resize.width) : Number(preset);
  const height = preset === "custom" ? Number(resize.height) : width;
  return { width, height, fit, anchor, resample, trim };
}

export type NormaliseKnobs = Schema<"NormaliseKnobs">;

// The character knobs as the size survey and a normalise take them. A typed height that is
// half entered is not a target yet, so the set's median stands in.
export function normaliseKnobs(character: CharacterSettings, extra = {}, standing: { height: number } | null = null): NormaliseKnobs {
  const typed = character.target === "custom"
    ? Number(character.height)
    : character.target === "standing" && standing
    ? standing.height
    : 0;
  return {
    target: typed >= 1 ? typed : null,
    anchor: character.anchor,
    flag: Number(character.flag) || DEFAULT_FLAG,
    resample: character.resample,
    grow: !!character.grow,
    reference: character.target === "frame" ? character.reference || 0 : null,
    ...extra,
  };
}

// What clears a background painted to be keyed (a magenta or a green): a render's strays up to 40 a
// channel from its main colour, so the tolerance goes past that, and at 64 the greys of a character
// start to take a tint. Measured on Qwen Image renders.
export const BACKDROP_KEY = { mode: "auto", tolerance: 48, soft: 16, despill: true, everywhere: true, border: 1 };

// Whether the settings are already made for such a background: everywhere, and not at the tolerance
// a plain one starts with (the user may have moved it since).
export const isSetForBackdrop = (bg: BgSettings): boolean => bg.everywhere && bg.tolerance > PLAIN_TOLERANCE;

// Whether the method keys a background colour: checker samples its two and outline keys none.
export const isKeyed = (method: string): boolean => method !== "checker" && method !== "outline";

// The background-removal settings as the server's key route spells them.
export function bgKnobs(bg: BgSettings): Record<string, string | number | boolean> {
  return {
    color: bg.mode === "colour" ? bg.colour : "",
    tolerance: bg.tolerance,
    soft: bg.soft,
    despill: bg.despill,
    defringe: bg.defringe,
    everywhere: bg.everywhere,
    border: bg.border,
    method: bg.method,
    // "size" is the page's word for a grid the user counted; the server takes the number.
    grid: bg.grid === "size" ? bg.cell : bg.grid,
    halo_width: bg.haloWidth,
    halo_tolerance: bg.haloTolerance,
    outline_dark: bg.outlineDark,
    outline_gap: bg.outlineGap,
  };
}
