// The note over the open project's steps while its render line is held: after a restart it
// opens paused when a render was cut off or others were waiting, and it pauses itself when
// ComfyUI stops answering with renders waiting, so nothing renders until the person says so.
// `HeldLineNote` is the note itself, which the recipes line's note (recipe_held_note.tsx) draws too.

import type { ComponentChildren, JSX } from "preact";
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
  const held = heldOf(renderLine.line);
  if (held.leftOver.length === 0) return null;
  return <HeldLineNote title={t("Rendering is paused:")} onResume={renderLine.resume} onClear={renderLine.clear}>{heldText(held)}</HeldLineNote>;
}

type HeldLineNoteProps = {
  // What is held, in bold ("Rendering is paused:"), then why and what waits (children).
  title: string;
  children: ComponentChildren;
  className?: string;
  onResume: () => Promise<unknown>;
  onClear: () => Promise<unknown>;
};

// A held line's note: what is held and why, resume, and clear the line. A refusal goes to the banner.
export function HeldLineNote({ title, children, className = "", onResume, onClear }: HeldLineNoteProps): JSX.Element {
  const showBanner = useBanner();
  const asking = (ask: () => Promise<unknown>) => () => { ask().catch((error) => showBanner.error(error)); };
  return (
    <div class={"waiting-note held" + (className ? " " + className : "")} role="status">
      <IconPause size="md" />
      <span><b>{title}</b> {children}</span>
      <span class="grow"></span>
      <button type="button" class="btn filled small" title={t("carry on, in the order they were asked for")} onClick={asking(onResume)}><IconPlay size="sm" /> {t("resume")}</button>
      <button type="button" class="btn text small" title={t("take them off the line")} onClick={asking(onClear)}>{t("clear the line")}</button>
    </div>
  );
}
