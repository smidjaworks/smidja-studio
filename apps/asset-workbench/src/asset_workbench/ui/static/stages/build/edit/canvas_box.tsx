// The canvas tool over the frame: the canvas as it would be, held by eight handles, the room it adds
// (a checkerboard or the backdrop), what it leaves out dimmed, the frame's own edge dashed, what each
// side gains on a chip and the size under it. In the frame's pixels, placed by `zoom`; a press goes to
// the tool (tools/canvas.tsx), which finds what it holds.

import type { JSX } from "preact";
import { HANDLES } from "../../../shared/crop_drag.js";
import { sizeText } from "../../../lib/format.js";
import type { CanvasSizing } from "./canvas_sizing.js";
import type { Side } from "./model/canvas.js";
import type { Size } from "./model/types.js";

const SIDES: Side[] = ["left", "right", "top", "bottom"];

export const gained = (n: number): string => (n > 0 ? `+${n}` : `−${Math.abs(n)}`);

type CanvasBoxProps = { sizing: CanvasSizing; frame: Size; zoom: number };

// The room added: a border as wide as each side gains, so a hole in the frame shows none of it.
function NewRoom({ sizing, frame, zoom }: CanvasBoxProps): JSX.Element {
  const { sides, room, backdrop } = sizing;
  const out = (side: Side) => Math.max(0, sides[side]) * zoom;
  const isFilled = room === "backdrop" && !!backdrop;
  return <div class={"canvas-room" + (isFilled ? "" : " clear")} aria-hidden="true" style={{
    left: `${-out("left")}px`, top: `${-out("top")}px`,
    width: `${frame.width * zoom + out("left") + out("right")}px`, height: `${frame.height * zoom + out("top") + out("bottom")}px`,
    borderWidth: `${out("top")}px ${out("right")}px ${out("bottom")}px ${out("left")}px`, borderColor: isFilled ? backdrop : "transparent",
  }}></div>;
}

export function CanvasBox({ sizing, frame, zoom }: CanvasBoxProps): JSX.Element {
  const { sides, size, isPending } = sizing;
  return (
    <>
      {isPending && <NewRoom sizing={sizing} frame={frame} zoom={zoom} />}
      {isPending && <span class="crop-ghost canvas-was" aria-hidden="true"></span>}
      <div class="canvas-box" style={`left:${-sides.left * zoom}px;top:${-sides.top * zoom}px;width:${size.width * zoom}px;height:${size.height * zoom}px`}>
        {HANDLES.map((handle) => <span key={handle} class="crop-handle" data-at={handle} aria-hidden="true"></span>)}
        {SIDES.filter((side) => sides[side] !== 0).map((side) =>
          <span key={side} class={"canvas-gain" + (sides[side] < 0 ? " cut" : "")} data-side={side}>{gained(sides[side])}</span>)}
        {isPending && <span class="canvas-size">{sizeText(size.width, size.height)}</span>}
      </div>
    </>
  );
}
