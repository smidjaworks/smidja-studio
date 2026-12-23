// The colour work's group rows (colour_panel.tsx; edit's colours tab and the recolour dialog): one row a colour group, with its shades and
// its name (one button that picks it; rename… in its menu makes the name a field), its share of
// the set, what its colour becomes, its lock and its menu (rename, join with another, split,
// reset). Hovering a row lights the group on the canvas.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { InlineName } from "../ui/fields.js";
import { IconButton } from "../ui/icon_button.js";
import { IconLock, IconMore, IconUnlock } from "../ui/icons.js";
import { MenuButton } from "../ui/menus.js";
import { hexOf, hexToRgb, isStill, movedColour } from "./colour_math.js";
import type { Group, Move, Moves, Table } from "./colour_math.js";
import { canSplit, nameOf, GROUP_NAME_MAX } from "./colour_table.js";
import { t, tn } from "../lib/i18n.js";

// What a row can do; the panel makes them of the colour work in hand.
export type RowActs = {
  pick: (id: string | null) => void;
  light: (id: string | null) => void;
  rename: (id: string, name: string) => void;
  lock: (id: string, isLocked: boolean) => void;
  join: (into: string, gone: string) => void;
  split: (id: string) => void;
  rest: (id: string) => void;
};

const MOST_SHADES = 6;

// A few of the group's shades, dark to light, spread evenly over all it has.
function shadesShown(group: Group): string[] {
  const all = group.shades.map((shade) => shade.colour);
  if (all.length <= MOST_SHADES) return all;
  return Array.from({ length: MOST_SHADES }, (_, place) => all[Math.round((place * (all.length - 1)) / (MOST_SHADES - 1))]);
}

// The group's share of the set's pixels, as a row has room for.
function shareOf(group: Group, table: Table): string {
  const share = table.pixels ? (group.count / table.pixels) * 100 : 0;
  return share >= 1 ? `${Math.round(share)}%` : "<1%";
}

function menuItems(group: Group, table: Table, isMoved: boolean): MenuItem[] {
  const others = table.groups.filter((other) => other.id !== group.id);
  return [
    { id: "rename", label: t("rename…") },
    { id: "split", label: t("split in two"), desc: t("by hue, else where its shades step furthest in lightness"), disabled: !canSplit(group) },
    { id: "lock", label: group.locked ? t("unlock") : t("lock"), desc: t("a locked group is left out of every look") },
    { id: "rest", label: t("reset"), disabled: !isMoved },
    ...(others.length ? ["divider" as const] : []),
    ...others.map((other) => ({ id: `join:${other.id}`, label: t("join with {name}", { name: nameOf(other) }) })),
  ];
}

function runMenu(id: string, group: Group, acts: RowActs, rename: () => void): void {
  if (id === "rename") rename();
  else if (id === "split") acts.split(group.id);
  else if (id === "lock") acts.lock(group.id, !group.locked);
  else if (id === "rest") acts.rest(group.id);
  else if (id.startsWith("join:")) acts.join(group.id, id.slice(5));
}

type ColourRowProps = { group: Group; table: Table; move: Move | undefined; isPicked: boolean; busy: boolean; acts: RowActs };

const Shades = ({ group }: { group: Group }): JSX.Element =>
  <span class="colour-shades">{shadesShown(group).map((colour) => <i key={colour} style={`background:${colour}`}></i>)}</span>;

type PickProps = { group: Group; name: string; isPicked: boolean; acts: RowActs; isRenaming: boolean; setRenaming: (isRenaming: boolean) => void };

// The group's shades and its name, one button that picks it; while it is renamed, the name is a field.
function GroupPick({ group, name, isPicked, acts, isRenaming, setRenaming }: PickProps): JSX.Element {
  if (isRenaming) {
    return <span class="colour-pick renaming"><Shades group={group} />
      <InlineName name={name} label={t("group name")} className="colour-name" maxLength={GROUP_NAME_MAX} editing onEditing={setRenaming}
        onRename={(typed) => acts.rename(group.id, typed)} /></span>;
  }
  return (
    <button type="button" class="colour-pick" aria-pressed={isPicked} aria-label={t("change {name}", { name })}
      title={tn(group.shades.length, "{n} shade · {count} px", "{n} shades · {count} px", { count: group.count })}
      onClick={() => acts.pick(isPicked ? null : group.id)}>
      <Shades group={group} /><span class="colour-name">{name}</span>
    </button>
  );
}

function ColourRow({ group, table, move, isPicked, busy, acts }: ColourRowProps): JSX.Element {
  const isMoved = !isStill(move) && !group.locked;
  const name = nameOf(group);
  const LockIcon = group.locked ? IconLock : IconUnlock;
  const [isRenaming, setRenaming] = useState(false);
  return (
    <li class={"colour-row" + (isPicked ? " on" : "") + (group.locked ? " locked" : "")} data-group={group.id}
      onPointerEnter={() => acts.light(group.id)} onPointerLeave={() => acts.light(null)}>
      <GroupPick group={group} name={name} isPicked={isPicked} acts={acts} isRenaming={isRenaming} setRenaming={setRenaming} />
      {isMoved && <i class="colour-after" title={t("what its colour becomes")}
        style={`background:${hexOf(...movedColour(...hexToRgb(group.colour), group, move!))}`}></i>}
      <span class="colour-share mono">{shareOf(group, table)}</span>
      <IconButton icon={LockIcon} size="sm" className="colour-lock" pressed={!!group.locked} disabled={busy}
        label={t("lock {name}", { name })} hint={group.locked ? t("locked: left out of every look") : t("lock: leave it out of every look")}
        onClick={() => acts.lock(group.id, !group.locked)} />
      <MenuButton label={t("{name}: more", { name })} icon={<IconMore size="sm" />} disabled={busy}
        items={menuItems(group, table, isMoved)} onPick={(id) => runMenu(id, group, acts, () => setRenaming(true))} />
    </li>
  );
}

type ColourRowsProps = { table: Table; moves: Moves; picked: string | null; busy: boolean; acts: RowActs };

export function ColourRows({ table, moves, picked, busy, acts }: ColourRowsProps): JSX.Element {
  return (
    <ul class="colour-rows" aria-label={t("colour groups")}>
      {table.groups.map((group) =>
        <ColourRow key={group.id} group={group} table={table} move={moves[group.id]} isPicked={picked === group.id} busy={busy} acts={acts} />)}
    </ul>
  );
}
