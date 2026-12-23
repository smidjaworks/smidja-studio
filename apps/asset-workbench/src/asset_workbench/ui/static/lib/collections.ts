// Small list and set helpers the pages share: a list indexed by id, a shift-click's range, a row
// moved in a copy of a list, a set or a list with one key flipped. Each answers a new value and leaves what it was given alone,
// so a state setter can take the answer as it is.

// A map from `id` to item, for a list looked up by id more than once.
export const indexById = <T extends { id: unknown }>(list: ReadonlyArray<T>): Map<T["id"], T> =>
  new Map(list.map((item) => [item.id, item]));

// What a shift-click takes: the items from the one keyed `from` to the one keyed `to`, both in,
// in the list's order whichever came first; null when either is not in the list (or no `from`).
export function rangeBetween<T, K>(list: ReadonlyArray<T>, keyOf: (item: T) => K, from: K | null, to: K): T[] | null {
  if (from === null) return null;
  const start = list.findIndex((item) => keyOf(item) === from);
  const end = list.findIndex((item) => keyOf(item) === to);
  if (start < 0 || end < 0) return null;
  return list.slice(Math.min(start, end), Math.max(start, end) + 1);
}

// The item at `from` moved to `to`, in a copy of `list`.
export function moved<T>(list: ReadonlyArray<T>, from: number, to: number): T[] {
  const next = [...list];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}

// A copy of `set` with `key` flipped: taken out when it was in, put in when it was not. With
// `on` given, put in (true) or taken out (false) whatever it was.
export function toggled<T>(set: ReadonlySet<T>, key: T, on?: boolean): Set<T> {
  const next = new Set(set);
  const keep = on === undefined ? !next.has(key) : on;
  if (keep) next.add(key);
  else next.delete(key);
  return next;
}

// A copy of `list` with `item` taken out when it was in, or put at the end when it was not: a
// chip or a row ticked among several.
export const toggledIn = <T>(list: ReadonlyArray<T>, item: T): T[] =>
  (list.includes(item) ? list.filter((each) => each !== item) : [...list, item]);

// The keys of `all` with those `order` names first, in its order, then the rest as they come
// (a registry's scopes: the ones settings names, then any declared without a name).
export function orderedFirst<T>(order: ReadonlyArray<T>, all: Iterable<T>): T[] {
  const every = [...all];
  return [...order.filter((key) => every.includes(key)), ...every.filter((key) => !order.includes(key))];
}

// Each name with how often it comes, the most often first, then by name.
export function countedDesc(names: Iterable<string>): [string, number][] {
  const counts = new Map<string, number>();
  for (const name of names) counts.set(name, (counts.get(name) || 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}
