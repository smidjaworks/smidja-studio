// The sheet page's preview card: the sheet as the knobs lay it out (its grid numbered, each joined
// set's frames tinted, its cells dragged into another order), played through its atlas, its frame
// data, or the saved sheet's animations (animate.tsx), as the Segmented in its head chooses.

import type { JSX, RefObject } from "preact";
import { EmptySlot, Loading } from "../../../ui/empty.js";
import { IconGrid } from "../../../ui/icons.js";
import { Segmented } from "../../../ui/toggles.js";
import { SheetPlayer } from "./pack_play.js";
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
  const snapped = layout && layout.pixel_snap;
  return (
    <div class="card wide">
      <PreviewHead view={view} onView={onView} sheet={sheet} played={!!(preview && layout)} laidOut={!!layout} />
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
              ? <FrameData layout={layout} on={frameData} name={name} onTurnOn={onFrameData} />
              : view === "play" && preview && layout
              ? <SheetPlayer src={preview} layout={layout} fps={12} pixelated={!!(snapped && snapped.size > 1)} />
              : !preview
              ? <EmptySlot className="stage-slot" icon={IconGrid}>{t("the sheet shows here")}</EmptySlot>
              : <SheetPicture {...picture} src={preview} />}
            {snapPair && <>
              <div class="card-label sub">{t("first frame · before and after")}</div>
              <div class="checker snap-pair"><img src={snapPair} alt={t("the first frame before and after pixel snap")} /></div>
            </>}
          </>}
    </div>
  );
}

type PreviewHeadProps = { view: string; onView: (view: string) => void; sheet: LayoutSheet | null; played: boolean; laidOut: boolean };

function PreviewHead({ view, onView, sheet, played, laidOut }: PreviewHeadProps): JSX.Element {
  return (
    <div class="card-head">
      <div class="card-label">
        {view === "animations" ? t("the saved sheet's animations")
          : sheet ? t("sheet preview · {width}×{height}", { width: sheet.width, height: sheet.height }) : t("sheet preview")}
      </div>
      <Segmented label={t("preview")} value={view} onChange={onView} options={[
        { value: "sheet", label: t("sheet") },
        { value: "data", label: t("data"), disabled: !laidOut, title: t("each frame's rect, pivot, boxes and points, as the atlas will carry them") },
        { value: "animations", label: t("animations"), title: t("the animations the saved sheet carries: idle, run, attack") },
        // Last: a check of the atlas before a save, where animations is the sheet's real playing.
        { value: "play", label: t("play"), disabled: !played, title: t("play the sheet through the atlas the save would write") },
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

// The sheet itself, a whole number of times larger when snapped small, its grid numbered over it
// (or the cells dragged), and each joined set's frames tinted as its row.
function SheetPicture({ src, sheet, imgRef, zoom, pixelated, cells, regions, overlay }: SheetPictureProps): JSX.Element {
  return (
    <>
      <div class={"checker" + (pixelated ? " pixelated" : "")}>
        <div class="pack-sheet">
          <img ref={imgRef} src={src} alt={t("sheet preview")} style={sheet && zoom > 1 ? `width: ${sheet.width * zoom}px` : ""} />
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
