// The sheet page's preview card: the sheet as the knobs lay it out (its grid numbered, each joined
// set's frames tinted, its cells dragged into another order), the saved sheet's animations
// (animate.tsx), or its frame data headed by the atlas check, as the Segmented in its head chooses.

import type { JSX, RefObject } from "preact";
import { EmptySlot, Loading } from "../../../ui/empty.js";
import { IconGrid } from "../../../ui/icons.js";
import { Segmented } from "../../../ui/toggles.js";
import { AtlasCheck } from "./pack_check.js";
import { FrameData } from "./pack_data.js";
import { SheetAnimations } from "../animate/animate.js";
import { boxStyle, tint } from "./pack_model.js";
import type { GridCell, Layout, LayoutFrame, LayoutSheet } from "./pack_model.js";
import { t, tn } from "../../../lib/i18n.js";

type CellDrag = { overlay: JSX.Element | null; line: JSX.Element | null; ordered: boolean; leftOut: number };

type PreviewCardProps = {
  view: string;
  onView: (view: string) => void;
  layout: Layout | null;
  preview: string | null;
  snapPair: string | null;
  // The saved sheet's revision, null until read.
  revision: string | null;
  onAnimationsSaved: () => void;
  // The data view: whether the atlas carries it, and turning it on.
  frameData: boolean;
  onFrameData: () => void;
  name: string;
  picture: Omit<SheetPictureProps, "src">;
  cellDrag: CellDrag;
  onFileOrder: () => void;
  onBringBack: () => void;
};

export function PreviewCard({ view, onView, layout, preview, snapPair, revision, onAnimationsSaved, frameData, onFrameData,
  name, picture, cellDrag, onFileOrder, onBringBack }: PreviewCardProps): JSX.Element {
  const sheet = layout && layout.sheet;
  return (
    <div class="card wide">
      <PreviewHead view={view} onView={onView} sheet={sheet} laidOut={!!layout} />
      <div class="pack-view">
        {view === "animations" && revision === null
          ? <Loading slot className="stage-slot">{t("reading the sheet…")}</Loading>
          : view === "animations"
          ? <SheetAnimations version={revision} onSaved={onAnimationsSaved} onPack={() => onView("sheet")} />
          : <>
              <SheetStats layout={layout} />
              {view === "sheet" && cellDrag.line && <div class="hint pack-order">{cellDrag.line}
                {cellDrag.ordered && <button type="button" class="btn text small"
                  title={t("every set's frames back in the order of their files")} onClick={onFileOrder}>{t("back to file order")}</button>}
                {cellDrag.leftOut > 0 && <button type="button" class="btn text small"
                  title={t("put every frame taken off back on the sheet")} onClick={onBringBack}>
                  {tn(cellDrag.leftOut, "bring back {n} frame", "bring back {n} frames")}</button>}</div>}
              {view === "data" && layout
                ? <><AtlasCheck layout={layout} /><FrameData layout={layout} on={frameData} name={name} onTurnOn={onFrameData} /></>
                : !preview
                ? <EmptySlot className="stage-slot" icon={IconGrid}>{t("the sheet shows here")}</EmptySlot>
                : <SheetPicture {...picture} src={preview} />}
              {snapPair && <>
                <div class="card-label sub">{t("first frame · before and after")}</div>
                <div class="checker snap-pair"><img src={snapPair} alt={t("the first frame before and after pixel snap")} /></div>
              </>}
            </>}
      </div>
    </div>
  );
}

type PreviewHeadProps = { view: string; onView: (view: string) => void; sheet: LayoutSheet | null; laidOut: boolean };

// Animations second: the sheet's real playing (TODO 2026-11-18). The play view that played the
// unsaved sheet through its atlas went; its check heads the data view.
function PreviewHead({ view, onView, sheet, laidOut }: PreviewHeadProps): JSX.Element {
  return (
    <div class="card-head">
      <div class="card-label">
        {view === "animations" ? t("the saved sheet's animations")
          : sheet ? t("sheet preview · {width}×{height}", { width: sheet.width, height: sheet.height }) : t("sheet preview")}
      </div>
      <Segmented label={t("preview")} value={view} onChange={onView} options={[
        { value: "sheet", label: t("sheet") },
        { value: "animations", label: t("animations"), title: t("the animations the saved sheet carries: idle, run, attack") },
        { value: "data", label: t("data"), disabled: !laidOut, title: t("each frame's rect, pivot, boxes and points, as the atlas will carry them, and whether every box is found") },
      ]} />
    </div>
  );
}

// How the sheet is laid out, and how much of it the sprites cover.
function SheetStats({ layout }: { layout: Layout | null }): JSX.Element {
  const sheet = layout && layout.sheet;
  if (!layout || !sheet) return <div class="stats">{t("turn the knobs to see a sheet")}</div>;
  const used = Math.round(layout.occupancy * 100);
  return (
    <div class="stats">
      {sheet.layout === "grid"
        ? t("grid, {columns}×{rows} of {width}×{height} cells",
          { columns: sheet.columns, rows: sheet.rows, width: sheet.cell.width, height: sheet.cell.height })
        : t("packed")}
      <span class="occupancy" title={t("fraction of the sheet covered by sprites")}>
        <span style={`width: ${used}%`}></span>
      </span>
      {t("{used}% used", { used })}
    </div>
  );
}

type SheetPictureProps = {
  src: string;
  sheet: LayoutSheet | null;
  imgRef: RefObject<HTMLImageElement | null>;
  zoom: number;
  pixelated: boolean;
  cells: GridCell[];
  // Each joined set's frames, by its place on the sheet (-1 outside every set).
  regions: { frame: LayoutFrame; at: number }[];
  overlay: JSX.Element | null;
};

// The sheet's width on the preview: its own (a whole number of times larger when snapped small),
// never wider than the checker nor taller than it (--pack-fit-h, build.css), so a 1-column sheet
// and an 8-column one both sit whole inside the card's one height (S2).
function fittedWidth(sheet: LayoutSheet, zoom: number): string {
  return `width: min(${sheet.width * zoom}px, 100cqw, calc(var(--pack-fit-h) * ${sheet.width} / ${sheet.height}))`;
}

// The sheet itself, fitted, its grid numbered over it (or the cells dragged), and each joined
// set's frames tinted as its row.
function SheetPicture({ src, sheet, imgRef, zoom, pixelated, cells, regions, overlay }: SheetPictureProps): JSX.Element {
  return (
    <>
      <div class={"checker" + (pixelated ? " pixelated" : "")}>
        <div class="pack-sheet">
          <img ref={imgRef} src={src} alt={t("sheet preview")} style={sheet ? fittedWidth(sheet, zoom) : ""} />
          {overlay || sheet && cells.length > 0 && <div class="pack-grid" aria-hidden="true">
            {cells.map((c) => <span key={c.n} class="pack-cell" style={boxStyle(c, sheet)}>
              {(sheet.columns <= 16) && <span class="pack-cell-n">{c.n}</span>}</span>)}
          </div>}
          {sheet && regions.map(({ frame, at }) => at >= 0 && <span key={frame.index} class="pack-region" aria-hidden="true"
            style={`${tint(at)}; ${boxStyle(frame, sheet)}`}></span>)}
        </div>
      </div>
      {zoom > 1 && <div class="stats">{t("drawn {zoom}× larger", { zoom })}</div>}
    </>
  );
}
