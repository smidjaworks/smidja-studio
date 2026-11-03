// A rail of places drawn from a list of items, the shape nav.json declares: one button each, an
// icon over its label, the current one lit. An item's `group` is a class on its button and the
// last of a run of one group also gets `<group>-last` ("foot" sits at the rail's foot, apart from
// the rest); an item's `heading` names the run it starts, drawn above it (a hidden item hands
// its heading to the next one shown); `badges` puts a count on an item by id, `hidden` leaves ids
// out. What an item opens is the caller's: `onPick(id)`. The items' paths are the router's (lib/route.js).
//
// An item's icon is named, not imported: "sparkles" is ui/icons.tsx's IconSparkles, "arrow-left"
// its IconArrowLeft (tests/ui/test_nav.py fails on a name icons.tsx does not have).

import type { ComponentType, JSX } from "preact";
import * as icons from "./icons.js";
import type { IconProps } from "./icons.js";
import { t, tw } from "../lib/i18n.js";

export type NavItem = {
  id: string;
  label: string;
  icon: string;
  path: string;
  title?: string;
  group?: string;
  heading?: string;
  half?: "make" | "build";
  aliases?: string[];
};

type NavBadge = { count: number; title: string };

const ICONS_BY_NAME = icons as unknown as Record<string, ComponentType<IconProps> | undefined>;

// The icon a kebab-case name stands for, as nav.json names it.
export function iconOf(name: string): ComponentType<IconProps> | null {
  const pascal = String(name || "").split("-").map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join("");
  return ICONS_BY_NAME["Icon" + pascal] || null;
}

// The items not hidden, each with the heading of a hidden one before it carried over.
function shownItems(items: ReadonlyArray<NavItem>, hidden: ReadonlyArray<string>): NavItem[] {
  const shown: NavItem[] = [];
  let carried: string | undefined;
  for (const item of items) {
    if (hidden.includes(item.id)) carried = item.heading ?? carried;
    else {
      shown.push({ ...item, heading: item.heading ?? carried });
      carried = undefined;
    }
  }
  return shown;
}

type PlaceProps = { item: NavItem; isLast: boolean; isCurrent: boolean; badge?: NavBadge; onPick: (id: string) => void };

function Place({ item, isLast, isCurrent, badge, onPick }: PlaceProps): JSX.Element {
  const { id, label, icon, title = "", group } = item;
  const Icon = iconOf(icon);
  return (
    <button type="button"
      class={"place place-" + id + (group ? " " + group : "") + (isLast ? ` ${group}-last` : "") + (isCurrent ? " on" : "")}
      aria-current={isCurrent ? "page" : undefined}
      title={badge ? `${tw(title)} · ${badge.title}` : tw(title)} onClick={() => onPick(id)}>
      {Icon && <Icon size={20} />}<span class="place-label">{tw(label)}</span>
      {badge && <span class="place-badge mono">{badge.count > 9 ? "9+" : badge.count}</span>}
    </button>
  );
}

// items     the rail's items, in order
// current   the lit item's id (null lights none)
// label     the nav's accessible name
type NavRailProps = {
  items: NavItem[];
  current: string | null;
  onPick: (id: string) => void;
  badges?: Record<string, NavBadge>;
  hidden?: string[];
  label?: string;
};

export function NavRail({ items, current, onPick, badges = {}, hidden = [], label = t("places") }: NavRailProps): JSX.Element {
  const shown = shownItems(items, hidden);
  return (
    <nav class="places" aria-label={label}>
      {shown.map((item, at) => [
        item.heading && <div class="place-head" key={"head-" + item.id}><span>{tw(item.heading)}</span></div>,
        <Place key={item.id} item={item} isLast={!!item.group && shown[at + 1]?.group !== item.group}
          isCurrent={current === item.id} badge={badges[item.id]} onPick={onPick} />,
      ])}
    </nav>
  );
}
