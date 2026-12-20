// One inline notice for a service that does not answer, said where its work starts (TODO canvas
// 2026-11-20, N1). One look in every place, a warn-tinted band; the state picks its icon and
// whether it is announced at once:
//
//   down       the service is not reachable                      an alert, the warn mark
//   key        it answers, but would not take the key            an alert, the warn mark
//   untested   it has not been tried yet, so may well answer      a status, the warn mark
//   paused     work waits for it, held until the person resumes   a status, the pause mark
//   saved      what is shown is kept, not read from it            a status, the warn mark
//
// `compact` is the one-line form, for a surface that only needs to know (a dialog's render, the
// fields read from a workflow): smaller, and its actions are left to the caller (usually none).
// `title` is said first, in bold ("Rendering is paused:"); the sentence is the children, and
// `actions` the buttons at its end.

import type { ComponentChildren, JSX } from "preact";
import { IconAlert, IconPause } from "./icons.js";
import { classes } from "../lib/format.js";

export type NoticeState = "down" | "key" | "untested" | "paused" | "saved";

type ServiceNoticeProps = {
  state: NoticeState;
  compact?: boolean;
  className?: string;
  title?: string;
  actions?: ComponentChildren;
  children: ComponentChildren;
};

const isAlert = (state: NoticeState, compact: boolean): boolean => !compact && (state === "down" || state === "key");

export function ServiceNotice({ state, compact = false, className = "", title = "", actions = null, children }: ServiceNoticeProps): JSX.Element {
  const size = compact ? "md" : "lg";
  const names = classes("service-notice", state, compact && "compact", className);
  return (
    <div class={names} role={isAlert(state, compact) ? "alert" : "status"}>
      {state === "paused" ? <IconPause size={size} /> : <IconAlert size={size} />}
      <span class="service-notice-text">{title && <b>{title} </b>}{children}</span>
      {actions && <><span class="grow"></span>{actions}</>}
    </div>
  );
}
