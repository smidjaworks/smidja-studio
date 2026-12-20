// The star of one picture: on a thumbnail, in a row of actions, or as a read-only mark.

import type { JSX } from "preact";
import { ICON, IconStar } from "../ui/icons.js";
import type { IconSize } from "../ui/icons.js";
import { t } from "../lib/i18n.js";

type StarButtonProps = {
  on: boolean;
  onClick?: () => void;
  size?: IconSize;
  inline?: boolean;
  readOnly?: boolean;
  label?: string;
};

// Over a thumbnail it is the round button that shows on hover; `inline` puts it in a row of
// actions, always shown, and lets the click reach the row; `readOnly` only marks a starred one (an
// empty space of the same width when not starred, so a list stays lined up). `label` names what
// is starred.
export function StarButton({ on, onClick, size = "md", inline = false, readOnly = false, label = t("this image") }: StarButtonProps): JSX.Element {
  if (readOnly) {
    return on
      ? <span class="star-mark" role="img" aria-label={t("starred")} title={t("starred")}><IconStar size={size} filled={true} /></span>
      : <span class="star-mark" style={{ width: (typeof size === "number" ? size : ICON[size]) + "px" }}></span>;
  }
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
