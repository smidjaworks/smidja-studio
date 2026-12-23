// What went wrong in a dialog (dialog captions canvas 2026-11-17, D1): one block at the end of the
// dialog's body, or of its form's column, so nothing above it moves when it comes. A warning icon,
// then the words, through errorText: a refusal's {code, message, params} or a sentence already said.
// `children`, when given, are the words instead (a sentence with a part in bold); `error` still says
// whether there is one. Nothing is drawn while there is no error.

import type { ComponentChildren, JSX } from "preact";
import { classes } from "../lib/format.js";
import { errorText } from "../lib/i18n.js";
import { IconWarn } from "./icons.js";

type DialogErrorProps = { error: unknown; className?: string; children?: ComponentChildren };

export function DialogError({ error, className = "", children }: DialogErrorProps): JSX.Element | null {
  const text = error ? errorText(error) : "";
  if (!text) return null;
  return (
    <div class={classes("dialog-error", className)} role="alert">
      <IconWarn size="md" />
      <span>{children ?? text}</span>
    </div>
  );
}
