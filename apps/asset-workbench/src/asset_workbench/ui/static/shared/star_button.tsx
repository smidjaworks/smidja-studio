// The star of one picture: on a thumbnail, or in a row of actions.

import type { JSX } from "preact";
import { IconStar } from "../ui/icons.js";
import type { IconSize } from "../ui/icons.js";
import { t } from "../lib/i18n.js";

type StarButtonProps = {
  on: boolean;
  onClick?: () => void;
  size?: IconSize;
  inline?: boolean;
  label?: string;
};

// Over a thumbnail it is the round button that shows on hover; `inline` puts it in a row of
// actions, always shown, and lets the click reach the row. `label` names what is starred.
export function StarButton({ on, onClick, size = "md", inline = false, label = t("this image") }: StarButtonProps): JSX.Element {
  const handleClick = (event: MouseEvent) => {
    if (!inline) event.stopPropagation();
    if (onClick) onClick();
  };
  return <button type="button" class={"star-btn" + (inline ? " inline" : "") + (on ? " on" : "")} aria-pressed={on}
    aria-label={on ? t("unstar {name}", { name: label }) : t("star {name}", { name: label })}
    title={on ? t("starred") : t("star")}
    onClick={handleClick}>
    <IconStar size={size} filled={on} />
  </button>;
}
