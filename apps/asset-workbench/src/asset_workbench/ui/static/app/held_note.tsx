// The note over the open project's steps while its render line is held: after a restart it
// opens paused when a render was cut off or others were waiting, and it pauses itself when
// ComfyUI stops answering with renders waiting, so nothing renders until the person says so.

import type { JSX } from "preact";
import { t, tn } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import { IconPause, IconPlay } from "../ui/icons.js";
import type { RenderControls, RenderLine } from "../state/progress.js";

type HeldLine = { line: RenderLine | null } & Pick<RenderControls, "resume" | "clear">;

// Why the line is held ("restarted" or "comfy"), what is left in it, and the render cut off.
export function heldOf(line: RenderLine | null) {
  const heldBy = line && line.paused && (line.reason === "restarted" || line.reason === "comfy") ? line.reason : null;
  const leftOver = heldBy && line ? line.entries.filter((entry) => entry.state === "waiting" || entry.state === "interrupted") : [];
  const cutOff = leftOver.find((entry) => entry.state === "interrupted");
  const cutOffLeft = cutOff ? (cutOff.items || []).filter((item) => item.status === "queued" || item.status === "running").length : 0;
  return { heldBy, leftOver, cutOff, cutOffLeft };
}

// What the note says after "Rendering is paused:".
function heldText(held: ReturnType<typeof heldOf>): string {
  const { heldBy, leftOver, cutOff, cutOffLeft } = held;
  if (heldBy === "comfy") {
    return tn(leftOver.length, "ComfyUI stopped answering, so the render after it waits. Start ComfyUI again, then resume.",
      "ComfyUI stopped answering, so the {n} renders after it wait. Start ComfyUI again, then resume.");
  }
  const what = cutOff
    ? t("the workbench restarted in the middle of a render. {left} of its {all} images are still to make",
      { left: cutOffLeft, all: (cutOff.items || []).length || "?" })
    : t("the workbench restarted with renders in its line");
  const rest = leftOver.length - (cutOff ? 1 : 0) > 0
    ? (cutOff ? tn(leftOver.length - 1, ", and {n} render is waiting", ", and {n} renders are waiting")
      : tn(leftOver.length, ": {n} render is waiting", ": {n} renders are waiting"))
    : "";
  return `${what}${rest}.`;
}

type HeldNoteProps = { renderLine: HeldLine };

export function HeldNote({ renderLine }: HeldNoteProps): JSX.Element | null {
  const showBanner = useBanner();
  const held = heldOf(renderLine.line);
  if (held.leftOver.length === 0) return null;
  return (
    <div class="waiting-note held" role="status">
      <IconPause size="md" />
      <span><b>{t("Rendering is paused:")}</b> {heldText(held)}</span>
      <span class="grow"></span>
      <button class="btn filled small" title={t("carry on, in the order they were asked for")}
        onClick={() => renderLine.resume().catch((error) => showBanner.error(error))}><IconPlay size="sm" /> {t("resume")}</button>
      <button class="btn text small" title={t("take them off the line")}
        onClick={() => renderLine.clear().catch((error) => showBanner.error(error))}>{t("clear the line")}</button>
    </div>
  );
}
