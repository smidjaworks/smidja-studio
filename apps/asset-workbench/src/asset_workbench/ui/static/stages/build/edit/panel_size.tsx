// The panel's size tab: the size the whole set is resized to (or saved at when the host keeps no
// sets): a preset, how a frame fits it, where it stays put, how its pixels are resampled, and what
// the set's resize preview said it will do. Its other half is the canvas (panel_canvas.tsx).

import type { JSX } from "preact";
import { AnchorGrid } from "../../../ui/anchor_grid.js";
import { checkedOf, Segmented, Switch } from "../../../ui/toggles.js";
import { NumberField } from "../../../ui/fields.js";
import { Select } from "../../../ui/select.js";
import { CanvasKnobs } from "./panel_canvas.js";
import type { CanvasPart } from "./panel_canvas.js";
import { Pills } from "./pills.js";
import { SaveSplitButton } from "./new_set_menu.js";
import { replacesNow } from "./save_choice.js";
import type { SaveChoice } from "./save_choice.js";
import { Body, TabFoot, Cap } from "./panel_parts.js";
import type { ResizeSettings } from "./settings.js";
import type { MenuButtonType } from "./panel_anchors.js";
import { inWords } from "./anchors.js";
import { t, tw, w } from "../../../lib/i18n.js";
import { sizeText } from "../../../lib/format.js";

// What the resize preview answered (the frame's picture aside).
type ResizeInfo = Schema<"ResizeInfo">;
type SetResize = (patch: Partial<ResizeSettings>) => void;

// The sizes a game asks for most, under "side"; the art's own size and a typed one are presets.
const SIDES = ["256", "128", "96", "64", "48", "32", "24", "16"];
const PRESETS: Segment[] = [["source", w("source")], ["art", w("art")], ["side", w("side")], ["custom", w("custom")]];

const FITS: [ResizeSettings["fit"], string][] = [["pad", w("pad")], ["crop", w("crop")], ["stretch", w("stretch")]];

const RESAMPLES: { value: ResizeSettings["resample"]; label: string; title: string }[] = [
  { value: "snap", label: w("snap"), title: w("pixel art: one colour per painted block, then to the size with hard pixels") },
  { value: "nearest", label: w("nearest"), title: w("hard pixels straight from the frame, soft edges and all") },
  { value: "smooth", label: w("smooth"), title: w("blended, for art that is not pixel art") },
];

// Where a frame stays put as it is fitted: resize.py knows the centre and the feet.
const ANCHOR_CELLS: Record<number, { value: ResizeSettings["anchor"]; label: string }> = {
  4: { value: "centre", label: w("centre") },
  7: { value: "feet", label: w("feet") },
};
const ANCHOR_WORDS: Record<string, string> = {
  centre: w("centre: the middle stays put"),
  feet: w("feet: the bottom-centre stays put, so a walk does not bob"),
};

const dims = (pair: number[] | null | undefined): string => (pair ? sizeText(pair[0], pair[1]) : "?");

// What the resize will do, as the preview of the set answered it: the source,
// the grid snapped to, the content after the snap and the trim, the size saved.
function readout(info: ResizeInfo): string {
  const grid = info.art_pixel > 1 ? " · " + t("{n} px grid", { n: info.art_pixel }) : "";
  const placed = dims(info.to) === dims(info.content) ? "" : ` → ${dims(info.to)}`;
  return `${dims(info.from)}${grid} → ${dims(info.content)}${placed}`;
}

export function sizeSummary(resize: ResizeSettings, info: ResizeInfo | null): string {
  if (resize.preset === "source") return t("source size");
  if (resize.preset === "art") return info ? t("art · {size}", { size: dims(info.to) }) : t("art");
  const side = resize.preset === "custom" ? `${resize.width}×${resize.height}` : `${resize.preset}×${resize.preset}`;
  if (resize.fit === "stretch") return `${side} · ${tw("stretch")}`;
  return `${side} · ${tw(resize.fit)} · ${tw(resize.anchor)}`;
}

type SizeBoxProps = { pair: number[]; most: number; className: string; img: string | null };

function SizeBox({ pair, most, className, img }: SizeBoxProps): JSX.Element {
  const k = 96 / most;
  return (
    <span class="ba-cell">
      <span class={"ba-box " + className} style={`width:${Math.max(4, Math.round(pair[0] * k))}px;height:${Math.max(4, Math.round(pair[1] * k))}px`}>
        {img && <img src={img} alt="" draggable={false} />}
      </span>
      <span class="ba-dims">{dims(pair)}</span>
    </span>
  );
}

type BeforeAfterProps = { info: ResizeInfo | null; thumb: string };

// Before and after at one scale: the frame's size and the size saved, as boxes.
function BeforeAfter({ info, thumb }: BeforeAfterProps): JSX.Element | null {
  if (!info || !info.from || !info.to) return null;
  const most = Math.max(info.from[0], info.from[1], info.to[0], info.to[1], 1);
  return (
    <div class="ba" role="img" aria-label={t("before {from}, after {to}", { from: dims(info.from), to: dims(info.to) })}>
      <SizeBox pair={info.from} most={most} className="before" img={thumb} /><span class="ba-arrow" aria-hidden="true">→</span>
      <SizeBox pair={info.to} most={most} className="after" img={null} />
    </div>
  );
}

type FitKnobsProps = { resize: ResizeSettings; setResize: SetResize };

// How a frame fits the size, where it stays put and how its pixels are resampled.
function FitKnobs({ resize, setResize }: FitKnobsProps): JSX.Element {
  return (
    <>
      <Pills label={t("fit")} value={resize.fit} options={inWords(FITS)} onPick={(fit) => setResize({ fit })} />
      {resize.fit !== "stretch" &&
        <div class="knob-row pill-row"><span class="row-label">{t("anchor")}</span>
          <AnchorGrid label={t("anchor")} value={resize.anchor} options={ANCHOR_CELLS}
            onChange={(anchor) => setResize({ anchor })} caption={tw(ANCHOR_WORDS[resize.anchor])} />
        </div>}
      <Pills label={t("resample")} value={resize.resample}
        options={RESAMPLES.map((each) => ({ ...each, label: tw(each.label), title: tw(each.title) }))}
        onPick={(resample) => setResize({ resample })} />
    </>
  );
}

type SizePickProps = { resize: ResizeSettings; setResize: SetResize; frameCount: number; derives: boolean };

// The preset, the side or the typed width and height.
function SizePick({ resize, setResize, frameCount, derives }: SizePickProps): JSX.Element {
  const preset = SIDES.includes(resize.preset) ? "side" : resize.preset;
  const pickPreset = (next: string) => setResize({ preset: next === "side" ? (SIDES.includes(resize.preset) ? resize.preset : "64") : next });
  return (
    <>
      <Pills label={t("preset")} value={preset} options={PRESETS} onPick={pickPreset} />
      {preset === "side" &&
        <Select label={t("size")} title={derives ? t("every frame ({n}) is resized to this size", { n: frameCount }) : t("every frame ({n}) is saved at this size", { n: frameCount })}
          value={resize.preset} options={SIDES} onChange={(e) => setResize({ preset: e.currentTarget.value })} />}
      {resize.preset === "custom" &&
        <div class="pair">
          <NumberField label={t("width")} min="1" max="4096" value={resize.width} onInput={(e) => setResize({ width: e.currentTarget.value })} />
          <NumberField label={t("height")} min="1" max="4096" value={resize.height} onInput={(e) => setResize({ height: e.currentTarget.value })} />
        </div>}
    </>
  );
}

type ResizeReadoutProps = { info: ResizeInfo; thumb: string };

function ResizeReadout({ info, thumb }: ResizeReadoutProps): JSX.Element {
  return (
    <>
      <Cap>{t("before · after")}</Cap><BeforeAfter info={info} thumb={thumb} />
      <p class="panel-hint size-readout" title={readout(info)}>{readout(info)}</p>
      {info.note && <p class="panel-hint size-info">{info.note}</p>}
    </>
  );
}

// `next` is the number the set's next version takes, which a resize is saved as (A1); `onNewSet`
// asks a name and makes a new set of it instead.
export type SizeTabProps = {
  // The frames' own size, "384×384".
  source: string;
  resize: ResizeSettings; setResize: SetResize; info: ResizeInfo | null; frameCount: number;
  derives: boolean; ready: boolean; busy: boolean; onResize: () => void; thumb: string;
  next: number | null; onNewSet: (() => void) | null; MenuButton: MenuButtonType | null;
  // "crop…": the set cut to one box (crop_dialog.tsx), for a host that keeps versions.
  onCrop?: (() => void) | null;
  // The canvas half while the canvas tool is in hand, null for the scale; `onHalf` picks one.
  canvas: CanvasPart | null; onHalf: (half: "canvas" | "scale") => void;
};

// What the resize button says: the version it saves, or the one it replaces (3A).
function resizeLabel(next: number | null, choice: SaveChoice | null): string {
  if (choice && replacesNow(choice)) return t("resize · replace v{n}", { n: choice.current });
  return next ? t("resize · save v{n}", { n: next }) : t("resize · save a version");
}

// With *source* chosen: the size the frames are, and that another one lands on them all.
function sourceLine(source: string, frameCount: number, derives: boolean): string {
  if (!derives) return t("frames are saved at their own size.");
  const set = frameCount > 1 && t("A set has one size: another one resizes all {n} frames.", { n: frameCount });
  return [t("{size}, as it came.", { size: source }), set].filter(Boolean).join(" ");
}

// *canvas* adds room or cuts, nothing scaled (the canvas tool's numbers); *scale* resizes the frames.
export function SizeTab(props: SizeTabProps): JSX.Element {
  const { canvas, onHalf, onCrop = null, busy } = props;
  return (
    <Body className="size-section">
      <Segmented wide label={t("canvas or scale")} value={canvas ? "canvas" : "scale"} onChange={onHalf} options={[
        { value: "canvas", label: t("canvas"), title: t("room added round the picture, or cut off it") },
        { value: "scale", label: t("scale"), title: t("the picture itself made smaller or larger") },
      ]} />
      {canvas ? <CanvasKnobs part={canvas} /> : <ScaleKnobs {...props} />}
      {onCrop && <button type="button" class="btn tonal small" disabled={busy} onClick={onCrop}
        title={t("cut the frames to one box, found around the character")}>{t("crop…")}</button>}
    </Body>
  );
}

function ScaleKnobs({ source, resize, setResize, info, frameCount, derives, ready, busy, onResize, thumb, next, onNewSet, MenuButton }: SizeTabProps): JSX.Element {
  const isArt = resize.preset === "art";
  const isResizing = resize.preset !== "source";
  return (
    <>
      <SizePick resize={resize} setResize={setResize} frameCount={frameCount} derives={derives} />
      {isResizing && !isArt && <FitKnobs resize={resize} setResize={setResize} />}
      {isResizing && <Switch label={t("trim to the sprite first")} checked={resize.trim} onChange={(e) => setResize({ trim: checkedOf(e) })} />}
      {isArt && <p class="panel-hint">{t("one pixel per painted block, nothing scaled")}</p>}
      {isResizing && info && <ResizeReadout info={info} thumb={thumb} />}
      {!isResizing && <p class="panel-hint">{sourceLine(source, frameCount, derives)}</p>}
      {derives && isResizing && frameCount > 1 && <p class="panel-hint">{t("A set has one size, so this resizes all {n} frames.", { n: frameCount })}</p>}
      {derives && isResizing &&
        <TabFoot>
          <SaveSplitButton filled={false} label={(choice) => resizeLabel(next, choice)} onClick={onResize} disabled={busy || !ready}
            title={t("all {n} frames at this size, as the set's next version; the versions before it stay", { n: frameCount })}
            MenuButton={onNewSet ? MenuButton : null} onNewSet={onNewSet} />
        </TabFoot>}
    </>
  );
}
