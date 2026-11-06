// The mark of a feature that is experimental (experimental tag canvas 2026-11-04, 4A): it works,
// but may still change or go. One part, handed the item that carries `experimental` (and
// `added_in`, `label`), drawn at the size its place has room for, always in warn:
//
//   full   the badge "experimental" with the flask: settings › features, a place's head. With
//          `explains` it is a button whose menu says what it means, since when, and leads to
//          settings › features (2C).
//   mini   the small badge "experimental" at the end of a palette row (3A).
//   icon   the flask in a warn circle, in a rail place's corner (1A).
//
// An item that is not experimental draws nothing, so a caller passes every item alike. The item
// comes marked from its registry's accessor (lib/route.ts `navItems`); no flag is asked here.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { t, tw } from "../lib/i18n.js";
import { openSettings } from "../lib/settings_link.js";
import { IconFlask } from "./icons.js";
import { ContextMenu } from "./menus.js";

export type Marked = { label?: string; experimental?: boolean; added_in?: string };
export type MarkSize = "full" | "mini" | "icon";
type Point = { x: number; y: number };

type ExperimentalMarkProps = { item: Marked; size?: MarkSize; explains?: boolean };

export function ExperimentalMark({ item, size = "full", explains = false }: ExperimentalMarkProps): JSX.Element | null {
  if (!item.experimental) return null;
  if (size === "icon") return <span class="place-mark" aria-hidden="true"><IconFlask size="xs" stroke={2.4} /></span>;
  if (size === "mini") return <span class="badge warn mini" title={t("it works, but may still change or go")}>{t("experimental")}</span>;
  if (explains) return <ExplainingBadge item={item} />;
  return (
    <span class="badge warn" title={t("it works, but may still change or go")}>
      <IconFlask size="sm" />{t("experimental")}
    </span>
  );
}

type ExplainingBadgeProps = { item: Marked };

// The full badge as a button: a click opens the shared ContextMenu under it.
function ExplainingBadge({ item }: ExplainingBadgeProps): JSX.Element {
  const [menuAt, setMenuAt] = useState<Point | null>(null);
  const handleClick = (event: MouseEvent): void => {
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    setMenuAt({ x: box.left, y: box.bottom + 4 });
  };
  return (
    <>
      <button type="button" class="badge warn" aria-haspopup="menu" aria-expanded={!!menuAt}
        title={t("it works, but may still change or go")} onClick={handleClick}>
        <IconFlask size="sm" />{t("experimental")}
      </button>
      {menuAt && (
        <ContextMenu at={menuAt} label={t("experimental")} head={<MarkHead item={item} />}
          items={[{ id: "features", label: t("settings › features →") }]}
          onPick={() => openSettings("features")} onClose={() => setMenuAt(null)} />
      )}
    </>
  );
}

type MarkHeadProps = { item: Marked };

// What the menu is about: the place is experimental, what that means, and since when.
function MarkHead({ item }: MarkHeadProps): JSX.Element {
  return (
    <div class="exp-head">
      <span class="exp-head-name">{t("{name} is experimental", { name: tw(item.label ?? "") })}</span>
      <span class="exp-head-means">{t("it works, but may still change or go")}</span>
      {item.added_in && <span class="exp-head-added">{t("added in {version}", { version: item.added_in })}</span>}
    </div>
  );
}
