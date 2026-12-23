// The note over the open project's steps while its render line is held: after a restart it
// opens paused when a render was cut off or others were waiting, and it pauses itself when
// ComfyUI stops answering (the render it was on held, to go on), so nothing renders until the
// person says so.
// `HeldLineNote` is the note itself, which the recipes line's note (recipe_held_note.tsx) draws too.

import type { ComponentChildren, JSX } from "preact";
import { classes } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import { IconPlay } from "../ui/icons.js";
import { ServiceNotice } from "../ui/service_notice.js";
import { heldOf } from "../state/progress.js";
import type { RenderControls, RenderLine } from "../state/progress.js";

export { heldOf };

type HeldLine = { line: RenderLine | null } & Pick<RenderControls, "resume" | "clear">;

type Held = ReturnType<typeof heldOf>;

// The renders waiting behind what was cut off, said after it.
function waitingText({ leftOver, cutOff }: Held): string {
  const waiting = leftOver.length - (cutOff ? 1 : 0);
  if (waiting <= 0) return "";
  return cutOff ? tn(waiting, ", and {n} render is waiting", ", and {n} renders are waiting")
    : tn(waiting, ": {n} render is waiting", ": {n} renders are waiting");
}

// The render cut off in the middle, by a restart or by ComfyUI going quiet: held, it goes on
// with what it had left (and picks up the image ComfyUI made meanwhile).
function cutOffText({ heldBy, cutOff, cutOffLeft }: Held): string {
  const words = { left: cutOffLeft, all: (cutOff?.items || []).length || "?" };
  return heldBy === "comfy"
    ? t("ComfyUI was not reachable in the middle of a render. {left} of its {all} images are still to make", words)
    : t("the workbench restarted in the middle of a render. {left} of its {all} images are still to make", words);
}

// What the note says after "Rendering is paused:".
function heldText(held: Held): string {
  const { heldBy, leftOver, cutOff } = held;
  if (heldBy === "comfy" && !cutOff) {
    return tn(leftOver.length, "ComfyUI was not reachable, so the render after it waits. Start ComfyUI again, then resume.",
      "ComfyUI was not reachable, so the {n} renders after it wait. Start ComfyUI again, then resume.");
  }
  const what = cutOff ? cutOffText(held) : t("the workbench restarted with renders in its line");
  const end = heldBy === "comfy" ? " " + t("Start ComfyUI again, then resume.") : "";
  return `${what}${waitingText(held)}.${end}`;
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
  const actions = <>
    <button type="button" class="btn filled small" title={t("carry on, in the order they were asked for")} onClick={asking(onResume)}><IconPlay size="sm" /> {t("resume")}</button>
    <button type="button" class="btn text small" title={t("take them off the line")} onClick={asking(onClear)}>{t("clear the line")}</button>
  </>;
  return <ServiceNotice state="paused" className={classes("held", className)} title={title} actions={actions}>{children}</ServiceNotice>;
}
