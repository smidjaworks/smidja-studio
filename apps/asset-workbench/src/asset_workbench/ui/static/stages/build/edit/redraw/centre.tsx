// The middle of the edit page *with AI*: the frame as it is, or the new one over it, moved and
// zoomed as by hand, and the bar docked under it (bar.tsx). No tool draws here: a drag moves the
// frame, and there is no menu.

import type { JSX } from "preact";
import { Loading } from "../../../../ui/empty.js";
import * as api from "../../../../lib/api.js";
import { t } from "../../../../lib/i18n.js";
import type { Editor } from "../editor.js";
import { leaveFilmstrip } from "../filmstrip.js";
import { GRID_ZOOM, ZoomHud } from "../viewport.js";
import { RedrawBar } from "./bar.js";
import type { Redraw } from "./redraw.js";

type CentreProps = { editor: Editor; redraw: Redraw };

// The frame's own pixels, hidden while the new picture stands in their place.
function ShownFrame({ editor: e, redraw }: CentreProps): JSX.Element | null {
  const { frame, zoom, pan } = e;
  const id = redraw.isBefore ? undefined : redraw.looked.get(e.active);
  if (!frame) return <Loading inline className="hud centre">{t("reading the frame…")}</Loading>;
  return (
    <div class="frame-wrap" style={`left:${pan.x}px;top:${pan.y}px;width:${frame.width * zoom}px;height:${frame.height * zoom}px`}>
      <canvas class={"pixels" + (id ? " under" : "")} ref={e.canvas}></canvas>
      {id && <img class="redrawn" src={api.generate.imageUrl(id)} alt={t("frame {n}, redrawn", { n: e.active + 1 })} draggable={false} />}
      {e.settings.pixelGrid && zoom >= GRID_ZOOM && <div class="pixel-grid" style={`background-size:${zoom}px ${zoom}px`}></div>}
    </div>
  );
}

// Which frame is shown, and whether it is the one the set has or a new one.
function ShownChips({ editor: e, redraw }: CentreProps): JSX.Element {
  const hasNew = redraw.looked.has(e.active);
  return (
    <div class="hud top-left">
      <span class="hud-chip">{t("frame {n} / {count}", { n: e.active + 1, count: e.frames.length })}</span>
      {e.frame && <span class="hud-chip">{e.frame.width}×{e.frame.height}</span>}
      {hasNew && <span class="hud-chip">{redraw.isBefore ? t("before") : t("after · not saved")}</span>}
    </div>
  );
}

export function RedrawCentre({ editor: e, redraw }: CentreProps): JSX.Element {
  const { pointer } = e.work;
  return (
    <div class="redraw-centre">
      <div class="edit-viewport hand" ref={e.viewport}
        onPointerDown={(event) => { e.film.stop(); leaveFilmstrip(); pointer.onPointerDown(event); }} onMouseDown={(event) => event.button === 1 && event.preventDefault()}
        onPointerMove={pointer.onPointerMove} onPointerUp={pointer.onPointerUp} onPointerCancel={pointer.onPointerUp}
        onLostPointerCapture={pointer.onPointerUp} onWheel={pointer.onWheel} onContextMenu={(event) => event.preventDefault()}>
        <ShownFrame editor={e} redraw={redraw} />
        <ShownChips editor={e} redraw={redraw} />
        <ZoomHud editor={e} />
      </div>
      <div class="host-ui"><RedrawBar editor={e} redraw={redraw} /></div>
    </div>
  );
}
