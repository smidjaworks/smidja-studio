// How a table is sorted by its headings (ui/data_table.tsx; desktop look canvas 2026-12-04, L2):
// one column at a time, a click on its heading sorts by it, a second click turns it around. The
// sort is the caller's state; this says what a click makes of it, what a heading's `aria-sort`
// says, and the rows in that order. A value of none (null, undefined, "") goes last either way,
// so the rows that say nothing never lead.

export type SortDirection = "ascending" | "descending";
export type TableSort = { column: string; direction: SortDirection } | null;
export type SortValue = string | number | boolean | null | undefined;

const turned = (direction: SortDirection): SortDirection => (direction === "ascending" ? "descending" : "ascending");

// The sort after a click on `column`'s heading: by it in `first` direction, or turned around
// when it already sorts by it.
export function nextSort(sort: TableSort, column: string, first: SortDirection = "ascending"): TableSort {
  if (sort && sort.column === column) return { column, direction: turned(sort.direction) };
  return { column, direction: first };
}

// A heading's aria-sort: its direction when the table is sorted by it, else none.
export const ariaSortOf = (sort: TableSort, column: string): SortDirection | "none" =>
  (sort && sort.column === column ? sort.direction : "none");

const isNone = (value: SortValue): boolean => value === null || value === undefined || value === "";

// Two values in ascending order: numbers as numbers, words as words (2 before 10, case aside).
export function compareValues(a: SortValue, b: SortValue): number {
  if (typeof a === "number" && typeof b === "number") return a - b;
  if (typeof a === "boolean" && typeof b === "boolean") return Number(a) - Number(b);
  return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: "base" });
}

// A copy of `rows` sorted by `valueOf` in `direction`; rows with equal values keep their order,
// and rows with none go last.
export function sortedRows<T>(rows: ReadonlyArray<T>, valueOf: (row: T) => SortValue, direction: SortDirection): T[] {
  const sign = direction === "ascending" ? 1 : -1;
  const keyed = rows.map((row, at) => ({ row, at, value: valueOf(row) }));
  keyed.sort((a, b) => {
    const noneA = isNone(a.value), noneB = isNone(b.value);
    if (noneA || noneB) return noneA === noneB ? a.at - b.at : noneA ? 1 : -1;
    return sign * compareValues(a.value, b.value) || a.at - b.at;
  });
  return keyed.map((one) => one.row);
}
