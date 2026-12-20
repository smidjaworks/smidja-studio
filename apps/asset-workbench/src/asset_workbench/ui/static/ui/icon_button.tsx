// A button that is only an icon: a close, a step, a remove, a toggle in a toolbar. Its `label` is
// what a screen reader says and, unless a `hint` says more, its tooltip too, so the two never drift
// apart. `size` is the icon's (sm in a row or a chip, md in a toolbar or a head), and sets the box on
// the control scale: md is `--control-sm` (28) square, sm and xs `--control-xs` (24), never a size
// of the place's own; `tone="danger"` for a stop or a remove that cannot be taken back at once;
// `pressed` for a toggle (a loop, a sample, a pin), drawn `.on`. Anything after the icon (a count) is
// `children`. `look` replaces `.icon-btn` with another part's classes for a button that is only an
// icon but drawn as that part: a square `.btn`, a mark over a picture, a viewer's arrow.

import type { ButtonHTMLAttributes, ComponentChildren, ComponentType, JSX, Ref } from "preact";
import type { IconProps, IconSize } from "./icons.js";
import { classes } from "../lib/format.js";

type ButtonAttributes = Omit<ButtonHTMLAttributes<HTMLButtonElement>, "icon" | "size" | "label" | "title" | "class" | "className" | "ref">;

export type IconButtonProps = ButtonAttributes & {
  icon: ComponentType<IconProps>;
  label: string;
  hint?: string;
  size?: IconSize;
  tone?: "danger";
  pressed?: boolean;
  filled?: boolean;
  stroke?: number;
  className?: string;
  look?: string;
  buttonRef?: Ref<HTMLButtonElement>;
  children?: ComponentChildren;
};

function classOf({ size, tone, pressed, className, look }: Pick<IconButtonProps, "size" | "tone" | "pressed" | "className" | "look">): string {
  return classes(look ?? "icon-btn", !look && (size === "sm" || size === "xs") && "small", tone, pressed && "on", className);
}

export function IconButton(props: IconButtonProps): JSX.Element {
  const { icon: Icon, label, hint, size = "md", tone, pressed, filled, stroke, className, look, buttonRef, children, ...rest } = props;
  return (
    <button type="button" {...rest} ref={buttonRef} class={classOf({ size, tone, pressed, className, look })}
      aria-label={label} title={hint ?? label} aria-pressed={pressed ?? rest["aria-pressed"]}>
      <Icon size={size} filled={filled} stroke={stroke} />{children}
    </button>
  );
}
