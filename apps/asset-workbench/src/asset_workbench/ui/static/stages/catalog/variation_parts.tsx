// A character family's two parts (docs/design/components.md): VariationChip, one of the family in
// the strip under a character's name (a `.fchip` with its portrait and two lines: its name, what
// it owns), and FollowsMark, what a variation's followed card or cell says (a link icon and "the
// base's", in secondary text; the card or cell around it is dashed and faded).

import type { JSX } from "preact";
import { IconLink } from "../../ui/icons.js";
import { Avatar } from "../../shared/catalog_status.js";
import { t } from "../../lib/i18n.js";

type VariationChipProps = { name: string; hint: string; src: string; isOn: boolean; onClick: () => void };

export function VariationChip({ name, hint, src, isOn, onClick }: VariationChipProps): JSX.Element {
  return (
    <button type="button" class={"fchip var-chip" + (isOn ? " on" : "")} aria-pressed={isOn} onClick={onClick}>
      <Avatar name={name} size="s" src={src} />
      <span class="var-chip-text"><b>{name}</b><span class="hint">{hint}</span></span>
    </button>
  );
}

type FollowsMarkProps = { label?: string };

// "the base's", or what it plays of the base ("Court robe's walk").
export function FollowsMark({ label }: FollowsMarkProps): JSX.Element {
  return <span class="follows-mark"><IconLink size="sm" /> {label ?? t("the base's")}</span>;
}
