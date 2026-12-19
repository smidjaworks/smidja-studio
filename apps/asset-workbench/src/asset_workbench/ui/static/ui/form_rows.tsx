// A form dialog's body as rows (approved 2026-12-19, "Dialogs, one set", L2): one row per decision,
// its word and at most one hint on the left, the control in a 300 px column on the right. The rows
// are the settings' own `.set-row` (ui/setting_row.tsx), so a form and a settings page read alike.
// A control that needs the width (a list, a table, a long text) takes the whole row, `wide`: the
// words over it. A short number takes a narrower column, `narrow` (160). The body is the dialog's
// `.dialog-body`, so it scrolls past the dialog's ceiling while the head and the foot stay; a list
// inside a wide row may scroll on its own (`.form-rows-list`).
//
// Put it in a `Dialog size="rows"` (680 wide) with a `DialogHeader` and a `DialogFoot`:
//
//   <FormRows>
//     <FormRow label={t("flip")}><Segmented … /></FormRow>
//     <FormRow label={t("new frame set")} hint={t("free")}><input class="select text" … /></FormRow>
//     <FormRow label={t("versions")} hint={t("3 of 5 go")} wide><table …/></FormRow>
//     <FormNote>{t("Every frame is flipped …")}</FormNote>
//   </FormRows>

import type { ComponentChildren, JSX } from "preact";

type FormRowsProps = { label?: string; children?: ComponentChildren };

// The body of rows, a line between each.
export function FormRows({ label, children }: FormRowsProps): JSX.Element {
  return <div class="dialog-body form-rows" role={label ? "group" : undefined} aria-label={label}>{children}</div>;
}

type FormRowProps = {
  label: ComponentChildren;
  hint?: ComponentChildren;
  wide?: boolean;
  narrow?: boolean;
  error?: ComponentChildren;
  children?: ComponentChildren;
};

// One decision: its word (and a help "?" after it, as part of `label`, where one is needed), one
// hint, the control; `error` a refusal of this field under the row.
export function FormRow({ label, hint = null, wide = false, narrow = false, error = null, children }: FormRowProps): JSX.Element {
  return (
    <div class={"set-row" + (wide ? " wide" : narrow ? " narrow" : "")}>
      <div class="set-row-words">
        <span class="set-row-name">{label}</span>
        {hint && <span class="set-row-hint">{hint}</span>}
      </div>
      <div class="set-row-control">{children}</div>
      {error && <p class="set-row-error" role="alert">{error}</p>}
    </div>
  );
}

// A closing sentence under the rows, when one is truly needed (what the result keeps).
export function FormNote({ children }: { children?: ComponentChildren }): JSX.Element {
  return <p class="hint form-note">{children}</p>;
}
