// What the edit page says at the window's foot (lib/place_status.ts), in words and without a key: the
// play, the save just made, the frames the work goes to, what the tool in hand does. It draws
// nothing itself.

import { joined } from "../../../lib/format.js";
import { usePlaceStatus } from "../../../lib/place_status.js";
import { t, tn, tw } from "../../../lib/i18n.js";
import type { Editor } from "./editor.js";
import type { Tool } from "./tools/index.js";

// Where the work goes: the checked frames, and the open one when it is not among them.
function checkedLine({ checked, active }: Editor): string {
  const count = checked.size;
  if (!count) return "";
  return checked.has(active)
    ? tn(count, "{n} frame checked: what you do goes to it", "{n} frames checked: what you do goes to them")
    : tn(count, "{n} frame checked: what you do goes to it and this one", "{n} frames checked: what you do goes to them and this one");
}

// What the tool in hand does, and that a selection held keeps it inside.
function toolLine(e: Editor, tool: Tool): string {
  const isSelected = !!e.frame && !!e.frame.selection;
  return joined(tw(tool.hint), isSelected && (tool.id === "transform" ? t("it turns the selection") : t("inside the selection")));
}

function statusParts(e: Editor, tool: Tool): (string | false)[] {
  if (e.film.playing) return [tn(e.film.count, "playing {n} frame at {fps} fps", "playing {n} frames at {fps} fps", { fps: e.film.fps })];
  if (e.isAi) return [];
  return [
    e.saved && !!e.version && t("saved v{n}", { n: e.version.current }),
    checkedLine(e),
    e.isResizePreview ? t("nothing is resized until you press resize") : e.sizing.isPending ? t("the frames are as they were until you set the canvas") : toolLine(e, tool),
    !!e.strays.here && e.strays.here.cut && t("strays: click a mark to keep it"),
  ];
}

export function EditStatus({ editor, tool }: { editor: Editor; tool: Tool }): null {
  usePlaceStatus(statusParts(editor, tool));
  return null;
}
