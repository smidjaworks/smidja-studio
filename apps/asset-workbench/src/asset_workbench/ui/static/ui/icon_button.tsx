// A button that is only an icon: a close, a step, a remove, a toggle in a toolbar. Its `label` is
// what a screen reader says and, unless a `hint` says more, its tooltip too, so the two never drift
// apart. `size` is the icon's (sm in a row or a chip, md in a toolbar or a head); `tone="danger"`
// for a stop or a remove that cannot be taken back at once; `pressed` for a toggle (a loop, a
// sample, a pin), drawn `.on`. Anything after the icon (a count) is `children`.

import type { ButtonHTMLAttributes, ComponentChildren, ComponentType, JSX, Ref } from "preact";
import type { IconProps } from "./icons.js";

type ButtonAttributes = Omit<ButtonHTMLAttributes<HTMLButtonElement>, "icon" | "size" | "label" | "title" | "class" | "className" | "ref">;

export type IconButtonProps = ButtonAttributes & {
  icon: ComponentType<IconProps>;
  label: string;
  hint?: string;
  size?: "xs" | "sm" | "md";
  tone?: "danger";
  pressed?: boolean;
  filled?: boolean;
  className?: string;
  buttonRef?: Ref<HTMLButtonElement>;
  children?: ComponentChildren;
};

function classOf({ tone, pressed, className }: Pick<IconButtonProps, "tone" | "pressed" | "className">): string {
  return ["icon-btn", tone, pressed ? "on" : "", className ?? ""].filter(Boolean).join(" ");
}

export function IconButton(props: IconButtonProps): JSX.Element {
  const { icon: Icon, label, hint, size = "md", tone, pressed, filled, className, buttonRef, children, ...rest } = props;
  return (
    <button type="button" {...rest} ref={buttonRef} class={classOf({ tone, pressed, className })}
      aria-label={label} title={hint ?? label} aria-pressed={pressed ?? rest["aria-pressed"]}>
      <Icon size={size} filled={filled} />{children}
    </button>
  );
}
