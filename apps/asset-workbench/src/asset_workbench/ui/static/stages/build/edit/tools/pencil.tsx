// The pencil: whole pixels, 1 to 4 wide, joined by a straight line between the
// pointer's samples. A right drag erases (a still right click is the frame's menu); alt lends the picker; [ ] step the size.

import type { JSX } from "preact";
import { IconPencil } from "../../../../ui/icons.js";
import { Pills } from "../pills.js";
import { dab, inside, line, pencilFor } from "./paint.js";
import { Swatch } from "./options.js";
import type { Session } from "../model/session.js";
import type { Point } from "../model/types.js";
import type { Gesture, Tool, ToolCtx, ToolOptionsProps } from "./types.js";
import { inWords } from "../anchors.js";
import { clamp } from "../../../../lib/format.js";
import { t, w } from "../../../../lib/i18n.js";

const PENCIL_SIZES: [number, string][] = [[1, "1 px"], [2, "2"], [3, "3"], [4, "4"]];
const PENCIL_MODES: [string, string][] = [["draw", w("draw")], ["erase", w("erase")]];

type Stroke = { size: number; last: Point | null; session: Session };

function PencilOptions({ settings, setSettings, palette, sample }: ToolOptionsProps): JSX.Element {
  return (
    <>
      <span class="option-label">{t("size")}</span>
      <Pills value={settings.pixelSize} options={PENCIL_SIZES} onPick={(pixelSize) => setSettings({ pixelSize })} />
      <Swatch settings={settings} setSettings={setSettings} palette={palette} sample={sample} />
      <span class="vsep"></span>
      <Pills value={settings.pencilMode} options={inWords(PENCIL_MODES)} onPick={(pencilMode) => setSettings({ pencilMode })} />
    </>
  );
}

function drawTo(stroke: Stroke, p: Point): void {
  const here = { x: Math.floor(p.x), y: Math.floor(p.y) };
  line(stroke.last || here, here, (x, y) => {
    for (const target of stroke.session.targets) {
      stroke.session.touched(target, dab(target.frame, x, y, stroke.size, target.apply!)); // set as the stroke began
    }
  });
  stroke.last = here;
}

function start(ctx: ToolCtx, event: PointerEvent, p: Point, erase: boolean): Gesture {
  const { colour, pixelSize } = ctx.settings.get();
  const session = ctx.doc.edit(ctx.doc.targets(), ["cut", "paint", "paints"]);
  for (const target of session.targets) target.apply = inside(target.frame, pencilFor(target.layers, colour, erase));
  const stroke: Stroke = { size: pixelSize, last: null, session };
  ctx.view.capture(event);
  drawTo(stroke, p);
  return {
    coalesced: true,
    move: (sample) => drawTo(stroke, ctx.view.pixelAt(sample)),
    end: () => ctx.doc.commit(session, erase ? t("pencil erase") : t("pencil")),
  };
}

const pencil: Tool = {
  id: "pencil", label: w("pencil"), Icon: IconPencil, sep: true, alt: "picker",
  hint: w("pencil: a click paints one pixel, a drag a line, a right drag erases"),
  cursor: "pixel",
  cursorSide: (settings) => settings.pixelSize,
  Options: PencilOptions,
  down: (ctx, event, p) => start(ctx, event, p, ctx.settings.get().pencilMode === "erase"),
  rightDown: (ctx, event, p) => start(ctx, event, p, true),
  // The brush's [ ] would size the brush; the pencil steps through its own sizes instead.
  onKey(ctx, event, key) {
    // ctrl+[ ] are the turns (the edit scope's), heard with any tool in hand.
    if ((key !== "[" && key !== "]") || event.ctrlKey || event.metaKey) return false;
    const sizes = PENCIL_SIZES.map(([size]) => size);
    const at = sizes.indexOf(ctx.settings.get().pixelSize);
    const next = clamp(at + (key === "[" ? -1 : 1), 0, sizes.length - 1);
    ctx.settings.set({ pixelSize: sizes[next] });
    return true;
  },
};

export default pencil;
