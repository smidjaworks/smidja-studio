// The arrow keys of a group where one item is chosen and holds the focus (a tablist, a
// radiogroup): Tabs, the panel docks' strips and OptionCards answer their items' keydown with
// `rovingKeys`. An arrow chooses the item before or after (wrapping round) and moves the focus
// there; the items are the focused one's siblings that carry `data-rove` with their id.
//
//   <button data-rove={id} tabindex={on ? 0 : -1} onKeyDown={(e) => rovingKeys(e, ids, id, onChange)}>
//
// `axis` says which arrows move: "row" ← →, "column" ↑ ↓, "both" all four (a radio row).

export type RovingAxis = "row" | "column" | "both";

const STEPS: Record<RovingAxis, Record<string, number>> = {
  row: { ArrowRight: 1, ArrowLeft: -1 },
  column: { ArrowDown: 1, ArrowUp: -1 },
  both: { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 },
};

// The id an arrow key moves to from `from` among `ids`, or null for any other key.
export function rovedTo(key: string, ids: ReadonlyArray<string>, from: string, axis: RovingAxis = "row"): string | null {
  const step = STEPS[axis][key];
  if (!step || !ids.length) return null;
  return ids[(ids.indexOf(from) + step + ids.length) % ids.length];
}

// An item's keydown: an arrow chooses the next item (`onPick`) and moves the focus to it.
export function rovingKeys(
  event: KeyboardEvent, ids: ReadonlyArray<string>, from: string, onPick: (id: string) => void, axis: RovingAxis = "row",
): void {
  const next = rovedTo(event.key, ids, from, axis);
  if (next === null) return;
  event.preventDefault();
  onPick(next);
  const group = (event.currentTarget as HTMLElement).parentElement;
  group?.querySelector<HTMLElement>(`[data-rove="${CSS.escape(next)}"]`)?.focus();
}
