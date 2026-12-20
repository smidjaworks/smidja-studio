// What MenuButton and ContextMenu (ui/menus.tsx) share about a list of actions: the rows that can
// be picked (dividers left out), stepping the highlight past disabled ones, finding an item.

export type MenuAction = Exclude<MenuItem, "divider">;

// The rows that can be highlighted, in order: every item but the dividers.
export function actionsOf(items: ReadonlyArray<MenuItem>): MenuAction[] {
  return items.filter((item): item is MenuAction => item !== "divider");
}

// The head a row opens its group with: its `group`, when the action before it has another (or none).
export function groupHead(actions: ReadonlyArray<MenuAction>, place: number): string | null {
  const group = actions[place]?.group;
  return group && (place === 0 || actions[place - 1].group !== group) ? group : null;
}

// The next row from `from`, `by` places on (1 down, -1 up), wrapping round and skipping disabled
// ones; null when every row is disabled.
export function nextEnabled(actions: ReadonlyArray<MenuAction>, from: number, by: number): number | null {
  let at = from;
  for (let tries = 0; tries < actions.length; tries++) {
    at = (at + by + actions.length) % actions.length;
    if (!actions[at].disabled) return at;
  }
  return null;
}

// The first row that can be picked, or 0.
export function firstEnabled(actions: ReadonlyArray<MenuAction>): number {
  return Math.max(0, actions.findIndex((action) => !action.disabled));
}

// The item called `id` among `items` and their submenus, or null: what a ContextMenu's onPick names.
export function findItem(items: ReadonlyArray<MenuItem>, id: string): MenuAction | null {
  for (const item of items) {
    if (item === "divider") continue;
    if (item.id === id) return item;
    const inner = item.items ? findItem(item.items, id) : null;
    if (inner) return inner;
  }
  return null;
}
