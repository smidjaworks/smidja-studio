// The transform tool on the canvas: the box a free turn turns, the frame as the turn waiting would
// leave it (made again only when the angle, the frame or the tool's knobs change), and the tool's
// part of the options bar.

import { useRef } from "../../../vendor/hooks.module.js";
import { number } from "../../../ui/fields.js";
import type { TurnPreview } from "./transforming.js";
import type { TransformBar } from "./tools/index.js";
import type { Editor } from "./editor.js";
import type { Rect } from "./model/types.js";

export type Turn = { angle: number; box: Rect | null; preview: TurnPreview | null };

export function useTurnPreview(e: Editor, current: string): Turn {
  const { frame, active, settings } = e;
  const angle = number(e.turnText) || 0;
  const box = current === "transform" && frame ? e.work.transforming.boxOf(frame) : null;
  const key = box && frame && angle % 360 ? JSON.stringify([active, frame.version, frame.width, frame.selectionCount, angle, settings.transform]) : "";
  const previewRef = useRef<{ key: string; preview: TurnPreview | null }>({ key: "", preview: null });
  if (previewRef.current.key !== key) previewRef.current = { key, preview: key && frame ? e.work.transforming.previewOf(frame, angle) : null };
  return { angle, box, preview: previewRef.current.preview };
}

export function transformBarOf(e: Editor, turn: Turn, batchCount: number): TransformBar {
  return {
    text: e.turnText, setText: e.setTurnText, count: batchCount, pending: !!(turn.angle % 360),
    run: (spec) => e.work.transforming.apply(spec, e.settings.transform.on), apply: e.work.applyTurn, cancel: () => e.setTurnText(""),
  };
}
