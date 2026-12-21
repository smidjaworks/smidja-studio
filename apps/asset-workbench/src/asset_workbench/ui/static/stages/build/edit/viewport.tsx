// The middle of the edit workspace: the frame on its checkerboard with what is drawn over it (the
// selection's ants, the pixel grid, the transform box, the size guides, the anchors), the brush's
// cursor, the chips in its corners and the zoom; or compare, or the frame at its saved size.

import type { JSX } from "preact";
import { IconGrid } from "../../../ui/icons.js";
import { Loading } from "../../../ui/empty.js";
import { Segmented } from "../../../ui/toggles.js";
import { ZoomBox } from "../zoom_box.js";
import { entryOf } from "./anchors.js";
import { AnchorLayer } from "./anchor_layer.js";
import { SelectionAnts } from "./select_ants.js";
import { LoopPopover, SizeGuides, TransformBox } from "./overlays.js";
import { CompareView, VARIANTS } from "./compare.js";
import type { Variant } from "./compare.js";
import { ResizedView } from "./resized.js";
import { HudChips } from "./hud.js";
import { BgPreviewLayer } from "./bg_preview_layer.js";
import { StrayMarks } from "./stray_marks.js";
import { leaveFilmstrip } from "./filmstrip.js";
import { bgSummary } from "./panel_background.js";
import { bgKnobs } from "./settings.js";
import { compareKeyOf } from "./editor_derived.js";
import type { Editor } from "./editor.js";
import type { Turn } from "./turn_preview.js";
import type { Tool } from "./tools/index.js";
import type { Frame } from "./model/types.js";
import { t } from "../../../lib/i18n.js";
import { IconButton } from "../../../ui/icon_button.js";

// From this zoom a pixel is big enough for the grid between pixels to be worth drawing.
export const GRID_ZOOM = 8;

const stop = (event: Event) => event.stopPropagation();

type EditorProps = { editor: Editor };

// Source to edit, the other to see the size asked for: what the save writes, or for a set what the
// size tab's resize would make, there only while that tab is open.
function SizeToggle({ editor: e }: EditorProps): JSX.Element | null {
  if (!e.isSizeShown) return null;
  // Inside the viewport, whose pointerdown would start a stroke and capture the click.
  return (
    <div class="hud bottom-centre" onPointerDown={stop}>
      <Segmented className="size-toggle" label={t("show the frame at")} value={e.sizeView} onChange={e.setSizeView}
        options={[["saved", e.isResizePreview ? t("resized") : t("saved size")], ["source", t("source")]]} />
    </div>
  );
}

type FrameLayerProps = { editor: Editor; frame: Frame; current: string; turn: Turn };

// The frame and what is drawn over it, in the frame's pixels at the zoom.
function FrameLayer({ editor: e, frame, current, turn }: FrameLayerProps): JSX.Element {
  const { settings, zoom, pan, survey, active } = e;
  const anchors = settings.anchors;
  return (
    <div class={"frame-wrap" + (turn.preview ? " previewing" : "")}
      style={`left:${pan.x}px;top:${pan.y}px;width:${frame.width * zoom}px;height:${frame.height * zoom}px`}>
      <canvas class="pixels" ref={e.canvas}></canvas>
      {e.bgShown && <BgPreviewLayer preview={e.bgShown} split={e.split} onSplit={e.setSplit} what={bgSummary(settings.bg)} />}
      {!e.bgShown && e.strays.preview && <BgPreviewLayer preview={e.strays.preview} split={e.split} onSplit={e.setSplit} what={t("strays out")} />}
      {e.strays.isOn && !e.strays.preview && <StrayMarks strays={e.strays} zoom={zoom} />}
      {(frame.selection || e.selLoop) && <SelectionAnts path={frame.selectionPath} loop={e.selLoop} zoom={zoom} />}
      {settings.pixelGrid && zoom >= GRID_ZOOM && <div class="pixel-grid" style={`background-size:${zoom}px ${zoom}px`}></div>}
      {turn.box && <TransformBox box={turn.box} angle={turn.angle} zoom={zoom} preview={turn.preview} />}
      {settings.guides && survey && survey.frames[active] && <SizeGuides survey={survey} index={active} zoom={zoom} />}
      {(current === "anchors" || e.shown.includes("anchors")) &&
        <AnchorLayer entry={entryOf(e.held, active)} draft={e.draft} draftKind={anchors.place}
          draftShape={anchors.shape} corners={e.corners} cursor={e.rubber} lasso={e.lasso}
          pending={e.loop ? e.work.placing.loopShape() : null}
          width={frame.width} height={frame.height} zoom={zoom}
          selected={anchors.place === "point" ? "point:" + anchors.point : anchors.place} />}
    </div>
  );
}

type CursorProps = { editor: Editor; tool: Tool };

// A brush's circle is its size at the zoom; the pencil's and picker's square is the pixels it covers.
function BrushCursor({ editor: e, tool }: CursorProps): JSX.Element | null {
  if (!tool.cursor || e.sampling) return null;
  const isPixel = tool.cursor === "pixel";
  const side = tool.cursorSide!(e.settings) * e.zoom; // a tool with a cursor says its side
  const shown = isPixel ? side : Math.max(4, side);
  return <div class={"brush-cursor" + (isPixel ? " pixel" : "")} ref={e.cursorEl}
    style={`width:${shown}px;height:${shown}px;display:${e.hovering ? "block" : "none"}`}></div>;
}

export function ZoomHud({ editor: e }: EditorProps): JSX.Element {
  const { view, frame, settings, setSettings } = e;
  const canGrid = e.zoom >= GRID_ZOOM;
  return (
    <ZoomBox className="hud bottom-right" zoom={e.zoom} onZoom={view.zoomBy} keys onPointerDown={stop}>
      <span class="vsep"></span>
      <button type="button" class="fit" title={t("real size (1)")} onClick={() => view.actualSize(frame)}>1:1</button>
      <button type="button" class="fit" title={t("fit (0)")} onClick={() => view.fit(frame)}>{t("fit")}</button>
      <span class="vsep"></span>
      <IconButton icon={IconGrid} size="sm" look="gridtoggle" pressed={canGrid && settings.pixelGrid} disabled={!canGrid} label={t("pixel grid")}
        hint={canGrid ? t("pixel grid (#)") : t("pixel grid: shown from 800%")}
        onClick={() => setSettings({ pixelGrid: !settings.pixelGrid })} />
    </ZoomBox>
  );
}

type ViewportProps = { editor: Editor; tool: Tool; turn: Turn };

function EditViewport({ editor: e, tool, turn }: ViewportProps): JSX.Element {
  const { frame, settings, loop, work } = e;
  const { pointer } = work;
  return (
    <div class={"edit-viewport" + (e.sampling ? " sampling" : tool.viewClass ? " " + tool.viewClass : "")} ref={e.viewport}
      onPointerDown={(event) => { e.film.stop(); leaveFilmstrip(); pointer.onPointerDown(event); }} onMouseDown={(event) => event.button === 1 && event.preventDefault()}
      onPointerMove={pointer.onPointerMove} onPointerUp={pointer.onPointerUp} onPointerCancel={pointer.onPointerUp}
      onLostPointerCapture={pointer.onPointerUp} onPointerLeave={() => e.setHovering(false)} onPointerEnter={() => e.setHovering(true)}
      onWheel={pointer.onWheel} onContextMenu={(event) => event.preventDefault()}>
      {frame && <FrameLayer editor={e} frame={frame} current={tool.id} turn={turn} />}
      <BrushCursor editor={e} tool={tool} />
      {loop &&
        <LoopPopover count={loop.length} corners={(work.placing.loopShape() || { points: [] }).points.length}
          simplify={settings.anchors.simplify} onSimplify={(simplify) => e.setAnchors({ simplify })}
          convex={settings.anchors.convex} onConvex={(convex) => e.setAnchors({ convex })}
          onAgain={() => e.setLoop(null)} onAccept={work.placing.acceptLoop} />}
      <HudChips editor={e} current={tool.id} />
      <ZoomHud editor={e} />
      {!frame && <Loading inline className="hud centre">{t("reading the frame…")}</Loading>}
      <SizeToggle editor={e} />
    </div>
  );
}

type CompareProps = { editor: Editor; frame: Frame };

// Compare keys the frame under the panel's knobs, each method and grid in turn.
function Compare({ editor: e, frame }: CompareProps): JSX.Element {
  const { settings } = e;
  const bgGrid = settings.bg.grid === "auto" ? "auto" : "off";
  const useVariant = (variant: Variant) => {
    const patch = { method: variant.method, grid: variant.grid };
    e.setBg(patch);
    e.setComparing(false);
    e.work.actions.removeBackground(patch);
  };
  return <CompareView index={e.active} frame={frame} frameCount={e.frames.length}
    knobsFor={(variant) => bgKnobs({ ...settings.bg, method: variant.method, grid: variant.grid })}
    baseKey={compareKeyOf(settings)} revision={e.stage.revision} inUse={(VARIANTS.find((v) => v.method === settings.bg.method && v.grid === bgGrid) || { id: undefined }).id}
    busy={e.busy} onUse={useVariant} onClose={() => e.setComparing(false)} />;
}

// Compare while it is open, else the saved size while it is shown, else the frame to edit.
export function EditCentre({ editor: e, tool, turn }: ViewportProps): JSX.Element {
  if (e.comparing && e.frame) return <Compare editor={e} frame={e.frame} />;
  if (e.showSaved) {
    return <ResizedView preview={e.resizeInfo} index={e.active} frameCount={e.frames.length}><SizeToggle editor={e} /></ResizedView>;
  }
  return <EditViewport editor={e} tool={tool} turn={turn} />;
}
