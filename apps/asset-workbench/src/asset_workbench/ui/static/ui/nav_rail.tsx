// A rail of places drawn from a list of items, the shape nav.json declares: one button each, an
// icon over its label, the current one lit. An item's `group` is a class on its button and the
// last of a run of one group also gets `<group>-last` ("foot" sits at the rail's foot, apart from
// the rest); an item's `heading` names the run it starts, drawn above it (a hidden item hands
// its heading to the next one shown); `badges` puts a count on an item by id, `hidden` leaves ids
// out. What an item opens is the caller's: `onPick(id)`. The items' paths are the router's (lib/route.js).
// An item that is `experimental` (its feature's mark, joined on by lib/route.ts) carries the flask in
// its corner and its tooltip ends "· experimental"; a count, when it has one, keeps the corner and
// the flask moves to the other (experimental tag canvas 2026-11-04, 1A).
//
// An item's icon is named, not imported: "sparkles" is ui/icons.tsx's IconSparkles, "arrow-left"
// its IconArrowLeft (tests/ui/test_nav.py fails on a name icons.tsx does not have).

import type { ComponentType, JSX } from "preact";
import * as icons from "./icons.js";
import type { IconProps } from "./icons.js";
import { ExperimentalMark } from "./experimental_mark.js";
import { badgeText, joined } from "../lib/format.js";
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
  experimental?: boolean;
  added_in?: string;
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

// A place's tooltip: its title, then its count's words, then "experimental" when it is.
function placeTitle(item: NavItem, badge: NavBadge | undefined): string {
  const words = [tw(item.title ?? ""), badge?.title, item.experimental ? t("experimental") : null];
  return joined(...words);
}

function Place({ item, isLast, isCurrent, badge, onPick }: PlaceProps): JSX.Element {
  const { id, label, icon, group } = item;
  const Icon = iconOf(icon);
  return (
    <button type="button"
      class={"place place-" + id + (group ? " " + group : "") + (isLast ? ` ${group}-last` : "") + (isCurrent ? " on" : "")}
      aria-current={isCurrent ? "page" : undefined}
      title={placeTitle(item, badge)} onClick={() => onPick(id)}>
      {Icon && <Icon size={20} />}<span class="place-label">{tw(label)}</span>
      {badge && <span class="place-badge mono">{badgeText(badge.count)}</span>}
      <ExperimentalMark item={item} size="icon" />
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

// The shown items as runs: a run starts at a heading, and the foot (the game, the guide) is a run
// of its own, drawn loose at the rail's foot.
function runsOf(shown: ReadonlyArray<NavItem>): NavItem[][] {
  const runs: NavItem[][] = [];
  shown.forEach((item, at) => {
    const before = shown[at - 1];
    const starts = at === 0 || !!item.heading || (item.group === "foot") !== (before?.group === "foot");
    if (starts) runs.push([item]);
    else runs[runs.length - 1].push(item);
  });
  return runs;
}

export function NavRail({ items, current, onPick, badges = {}, hidden = [], label = t("places") }: NavRailProps): JSX.Element {
  const shown = shownItems(items, hidden);
  const place = (item: NavItem) => <Place key={item.id} item={item} isLast={!!item.group && shown[shown.indexOf(item) + 1]?.group !== item.group}
    isCurrent={current === item.id} badge={badges[item.id]} onPick={onPick} />;
  return (
    <nav class="places" aria-label={label}>
      {runsOf(shown).map((run) => (run[0].group === "foot" ? run.map(place)
        : <div class="place-run" key={"run-" + run[0].id} role="group" aria-label={run[0].heading ? tw(run[0].heading) : undefined}>
          {run[0].heading && <div class="place-head" aria-hidden="true"><span>{tw(run[0].heading)}</span></div>}
          {run.map(place)}
        </div>))}
    </nav>
  );
}
