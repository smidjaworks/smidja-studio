// Make moves' first step, the picture (TODO canvas 2026-11-16, P2 + W1): on the left the clip's
// canvas at its size with the picture at its own (moves_canvas_view.tsx), on the right the canvas's
// fields over what every move shares (moves_shared.tsx). The second step (moves_ask.tsx) sums it
// up in one line, which leads back here.

import type { JSX } from "preact";
import { sizeText } from "../../lib/format.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { faceOf, keptCount } from "./moves_model.js";
import { canvasSize, anchorWords, fillWords } from "./moves_canvas.js";
import { CanvasFields, CanvasPreview, canvasLine } from "./moves_canvas_view.js";
import { AskShared } from "./moves_shared.js";
import type { Moves } from "./use_moves.js";
import type { Ask } from "./moves_ask.js";

type StepProps = { moves: Moves; ask: Ask };

export function PictureBody({ moves, ask }: StepProps): JSX.Element {
  const { canvas } = moves.session;
  const { size } = ask.picture;
  return (
    <div class="moves-picture">
      <div class="moves-picture-view">
        <CanvasPreview canvas={canvas} picture={ask.picture} />
        {size && <span class="moves-canvas-line">{canvasLine(canvas, size)}</span>}
      </div>
      <div class="moves-picture-side">
        <CanvasFields moves={moves} picture={ask.picture} />
        <AskShared moves={moves} ask={ask} />
      </div>
    </div>
  );
}

export function PictureFoot({ moves }: { moves: Moves }): JSX.Element {
  return (
    <>
      <span class="hint grow">{t("next: what each move does")}</span>
      <button type="button" class="btn text" onClick={moves.onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" onClick={() => moves.setAskStep(2)}>{t("next: the moves…")}</button>
    </>
  );
}

// The first step in words: the clip's size, where the character sits and on what, the way it
// faces, whether it is said, the ticks.
const sizeOf = ({ w, h }: { w: number; h: number }): string => sizeText(w, h);

function pictureWords(moves: Moves, ask: Ask): string {
  const { canvas, faces, said, keeps } = moves.session;
  const size = ask.picture.size;
  const placed = canvas.preset === "picture" ? [t("as the picture")] : [tw(anchorWords(canvas.anchor)), tw(fillWords(canvas.fill))];
  return [
    ...(size ? [t("clip {size}", { size: sizeOf(canvasSize(canvas, size)) })] : []), ...placed,
    t("faces {way}", { way: tw(faceOf(faces).label) }),
    said.text.trim() ? t("the character said") : t("the character not said"),
    tn(keptCount(keeps), "{n} sprite rule", "{n} sprite rules"),
  ].join(" · ");
}

/** The first step as one line atop the second: the canvas small, the picture's name, what was
 * set, and the way back to change it. */
export function PictureSummary({ moves, ask, onChange = () => moves.setAskStep(1), change = t("← change") }: StepProps & { onChange?: () => void; change?: string }): JSX.Element {
  return (
    <div class="moves-summary">
      <CanvasPreview small canvas={moves.session.canvas} picture={ask.picture} />
      <span class="moves-summary-words">
        <span>{t("every move starts from {name}", { name: moves.source.name })}</span>
        <span class="hint">{pictureWords(moves, ask)}</span>
      </span>
      <button type="button" class="btn text small" onClick={onChange}>{change}</button>
    </div>
  );
}
