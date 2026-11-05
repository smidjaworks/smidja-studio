// The anchors tool: place a pivot, boxes and named points. The marks and their
// arithmetic are ../anchors.ts; the placing work is ../placing.ts, reached
// here through `ctx.anchors` with the half-made shapes the canvas draws.

import type { JSX } from "preact";
import { IconAnchor } from "../../../../ui/icons.js";
import { knob } from "../../../../lib/knobs.js";
import { APPLY, PLACES, SHAPES, inWords } from "../anchors.js";
import type { MarkKind } from "../anchors.js";
import { Pills } from "../pills.js";
import { Check } from "../../../../ui/toggles.js";
import { checkedOf } from "../inputs.js";
import type { Tool, ToolCtx, ToolOptionsProps } from "./types.js";
import { t, tw, w } from "../../../../lib/i18n.js";

const ARROWS: Record<string, [number, number]> = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, -1], arrowdown: [0, 1] };

function AnchorOptions({ settings, setSettings, checkedCount }: ToolOptionsProps): JSX.Element {
  const pickShape = (shape: string) => {
    // A shape is for a box: choosing one from pivot or point moves to the hurtbox.
    const isBox = settings.anchors.place === "hurtbox" || settings.anchors.place === "hitbox";
    setSettings({ anchors: isBox ? { shape } : { shape, place: "hurtbox" } });
  };
  return (
    <>
      <span class="option-label">{t("place")}</span>
      <Pills value={settings.anchors.place} options={inWords(PLACES)} onPick={(place: MarkKind) => setSettings({ anchors: { place } })} />
      <span class="option-label" title={t("the shape of a hurtbox or hitbox")}>{t("shape")}</span>
      <Pills value={settings.anchors.shape} options={inWords(SHAPES)} onPick={pickShape} />
      <span class="option-label">{t("apply to")}</span>
      <Pills value={settings.anchors.apply}
        options={APPLY.map(([key, text]) => [key, key === "checked" ? t("checked · {n}", { n: checkedCount }) : tw(text)])}
        onPick={(apply: string) => setSettings({ anchors: { apply } })} />
      <Check label={t("pivot follows foot line")} checked={settings.anchors.follow}
        onChange={(e) => setSettings({ anchors: { follow: checkedOf(e) } })} />
    </>
  );
}

// The half-made shape's keys: Escape drops it, Enter closes it, Backspace takes a corner back.
function draftKey(ctx: ToolCtx, event: KeyboardEvent, key: string): boolean {
  const a = ctx.anchors;
  const corners = a.corners();
  const loop = a.loop();
  if (key === "escape" && (corners || loop)) {
    a.dropDraft();
    return true;
  }
  if (key === "enter" && (corners || loop)) {
    event.preventDefault();
    if (corners) a.closePolygon(corners);
    else a.acceptLoop();
    return true;
  }
  if (key === "backspace" && corners) {
    event.preventDefault();
    a.dropCorner();
    return true;
  }
  return false;
}

// The marks' keys: Delete takes one (shift: all on the frame), ctrl+D copies the previous frame's,
// the arrows nudge the selected one.
function markKey(ctx: ToolCtx, event: KeyboardEvent, key: string): boolean {
  const a = ctx.anchors;
  if (key === "delete") {
    event.preventDefault();
    a.acts.deleteMark(event.shiftKey);
    return true;
  }
  if ((event.ctrlKey || event.metaKey) && key === "d") {
    event.preventDefault();
    a.acts.copyPrevious();
    return true;
  }
  const step = ARROWS[key];
  const by = event.shiftKey ? knob("edit", "nudge_shift", 8) : 1;
  // No mark to nudge: the arrows step frames, as with any tool.
  if (step && a.nudge(step[0] * by, step[1] * by)) {
    event.preventDefault();
    return true;
  }
  return false;
}

const anchors: Tool = {
  id: "anchors", label: w("anchors"), Icon: IconAnchor, sep: true,
  hint: w("click or drag to place · arrows nudge · ctrl+d copies the previous frame's marks"),
  viewClass: "anchoring",
  Options: AnchorOptions,
  down: (ctx, event, p) => ctx.anchors.start(event, p),
  // The rubber band from the last polygon corner to the pointer.
  hover(ctx, p) {
    if (ctx.anchors.corners()) ctx.anchors.rubber(p);
  },
  onKey: (ctx, event, key) => draftKey(ctx, event, key) || markKey(ctx, event, key),
  // Marks have their own undo, ahead of the frame's strokes while this tool is in hand.
  history: {
    can: (ctx, dir) => !!ctx.anchors.history(dir < 0 ? "anchorHistory" : "anchorRedo").length,
    step: (ctx, dir) => (dir < 0 ? ctx.anchors.stepMarks("anchorHistory", "anchorRedo") : ctx.anchors.stepMarks("anchorRedo", "anchorHistory")),
  },
};

export default anchors;
