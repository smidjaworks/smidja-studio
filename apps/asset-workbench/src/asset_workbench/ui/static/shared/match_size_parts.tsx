// Match size's parts (shared/match_size.tsx is the dialog): the reference strip, a picture with
// its character's box drawn on it (scaled about the box's anchor for the picture after), and the
// table of several pictures matched to one height.

import type { ComponentChildren, JSX } from "preact";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { Thumb } from "./thumb.js";

type Height = Schema<"PictureHeight">;
export type Anchor = NonNullable<Schema<"PictureMatchKnobs">["anchor"]>;
export type Resample = NonNullable<Schema<"PictureMatchKnobs">["resample"]>;

// How the pixels of a scaled picture are made.
export const resamples = (): Choice[] => [
  { value: "nearest", label: t("nearest (pixel art)") },
  { value: "smooth", label: t("smooth (Lanczos)") },
];

// The scale that brings a picture's character to `target`, two decimals as the server says it.
export const scaleText = (height: number, target: number): string => "×" + (target / height).toFixed(2);

type StripProps = { pictures: ReadonlyArray<{ id: string; label: string }>; chosen: string | null; onChoose: (id: string) => void };

// The pictures offered as the reference, one chosen: a row of small tiles.
export function ReferenceStrip({ pictures, chosen, onChoose }: StripProps): JSX.Element {
  return (
    <div class="ref-strip" role="group" aria-label={t("reference")}>
      {pictures.map((picture) => (
        <button type="button" key={picture.id} class={"ref-strip-tile" + (picture.id === chosen ? " on" : "")}
          aria-pressed={picture.id === chosen} title={picture.label} onClick={() => onChoose(picture.id)}>
          <Thumb src={api.library.thumbUrl(picture.id, 128)} alt={picture.label} />
        </button>
      ))}
    </div>
  );
}

// Where the box's anchor line is, in the picture's pixels.
function anchorY(height: Height, anchor: Anchor): number {
  return anchor === "feet" ? height.top + height.height : anchor === "centre" ? height.top + height.height / 2 : height.top;
}

type FigureProps = {
  height: Height; caption: string; scale?: number | null; anchor?: Anchor; showBox?: boolean;
  side?: number; children?: ComponentChildren;
};

// A picture on its canvas with its character's box; given a `scale`, the picture after: scaled
// about the box's anchor line and centre, cut at the canvas, as the server lays it on. `side` is the
// longest side it is drawn at; `children` stand under the caption (the reference's "choose another…").
export function MatchFigure({ height, caption, scale = null, anchor = "feet", showBox = true, side = 216, children }: FigureProps): JSX.Element {
  const ratio = side / Math.max(height.canvas_width, height.canvas_height);
  const px = (value: number) => `${value * ratio}px`;
  const originX = height.left + height.width / 2;
  const move = scale
    ? `transform-origin:${px(originX)} ${px(anchorY(height, anchor))};transform:scale(${scale});`
    : "";
  return (
    <figure class="match-fig">
      <div class="match-canvas" style={`width:${px(height.canvas_width)};height:${px(height.canvas_height)}`}>
        <div class="match-moved" style={`width:${px(height.canvas_width)};height:${px(height.canvas_height)};${move}`}>
          <Thumb src={api.library.thumbUrl(height.id, 512)} alt={height.label} draggable={false} lazy={false} />
          {showBox && height.height > 0 && <span class="match-box"
            style={`left:${px(height.left)};top:${px(height.top)};width:${px(height.width)};height:${px(height.height)}`}></span>}
          {showBox && height.height > 0 && <span class="match-line" style={`top:${px(height.top)};width:${px(height.canvas_width)}`}></span>}
        </div>
      </div>
      <figcaption>{caption}</figcaption>
      {children}
    </figure>
  );
}

type TableProps = { pictures: ReadonlyArray<Height>; target: number | null };

// Several pictures, each measured, the height it goes to and its scale (`kept` when it is there).
export function MatchTable({ pictures, target }: TableProps): JSX.Element {
  return (
    <table class="match-table" aria-label={t("pictures")}>
      <thead><tr><th></th><th>{t("picture")}</th><th>{t("measured")}</th><th>{t("to")}</th><th>{t("scale")}</th></tr></thead>
      <tbody>
        {pictures.map((picture) => {
          const isKept = !target || !picture.height || picture.height === target;
          return <tr key={picture.id}>
            <td><span class="match-table-th"><Thumb src={api.library.thumbUrl(picture.id, 96)} alt={picture.label} /></span></td>
            <td>{picture.label}</td>
            <td class="mono">{picture.height ? `${picture.height} px` : t("nothing to measure")}</td>
            <td class="mono">{target ? `→ ${target} px` : "—"}</td>
            <td class="mono">{isKept ? t("kept") : scaleText(picture.height, target)}</td>
          </tr>;
        })}
      </tbody>
    </table>
  );
}
