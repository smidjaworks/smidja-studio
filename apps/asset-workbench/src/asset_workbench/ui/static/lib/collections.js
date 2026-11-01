// @ts-check
"use strict";

// Small list and set helpers the pages share: a list indexed by id, a row moved in a copy of a
// list, a set with one key flipped. Each answers a new value and leaves what it was given alone,
// so a state setter can take the answer as it is.

// A map from `id` to item, for a list looked up by id more than once.
/**
 * @template {{ id: any }} T
 * @param {ReadonlyArray<T>} list
 * @returns {Map<T["id"], T>}
 */
export const indexById = (list) => new Map(list.map((item) => [item.id, item]));

// The item at `from` moved to `to`, in a copy of `list`.
/**
 * @template T
 * @param {ReadonlyArray<T>} list
 * @param {number} from
 * @param {number} to
 * @returns {T[]}
 */
export function moved(list, from, to) {
  const next = [...list];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}

// A copy of `set` with `key` flipped: taken out when it was in, put in when it was not. With
// `on` given, put in (true) or taken out (false) whatever it was.
/**
 * @template T
 * @param {ReadonlySet<T>} set
 * @param {T} key
 * @param {boolean} [on]
 * @returns {Set<T>}
 */
export function toggled(set, key, on) {
  const next = new Set(set);
  const keep = on === undefined ? !next.has(key) : on;
  if (keep) next.add(key);
  else next.delete(key);
  return next;
}
