// The catalog's frame (TODO canvas 2026-12-19, approved 13, boards ok-k1 to ok-k10): every tab is one
// toolbar (its search and filters on the left, one tonal action on the right, no title row) over
// what it shows. A thing tab (characters, backgrounds, assets, setup) shows a 280 list beside the
// detail with its one head (`.cat-split`, `.cat-detail`); a view tab (coverage, gaps, line-up,
// relations) its view at the full width.

import type { ComponentChildren, JSX } from "preact";
import { TextField } from "../../ui/fields.js";
import { Segmented } from "../../ui/toggles.js";
import { IconPlus } from "../../ui/icons.js";
import { ROLES } from "../../shared/catalog_status.js";
import { t, tw } from "../../lib/i18n.js";

// A tab's page: its toolbar, then what it shows.
export function CatFrame({ tools, children }: { tools: ComponentChildren; children: ComponentChildren }): JSX.Element {
  return (
    <div class="cat-page cat-frame">
      <div class="cat-tools">{tools}</div>
      {children}
    </div>
  );
}

type CatSearchProps = { label: string; value: string; onQuery: (query: string) => void };

// The toolbar's search, first on its left.
export function CatSearch({ label, value, onQuery }: CatSearchProps): JSX.Element {
  return <TextField bare type="search" className="select text fbar-search cat-search" label={label} placeholder={label}
    value={value} onInput={(event) => onQuery(event.currentTarget.value)} />;
}

// The toolbar's one action, tonal, on its right: "+ character", "+ area", "+ asset".
export function CatAdd({ noun, onAdd }: { noun: string; onAdd: () => void }): JSX.Element {
  return <><span class="grow"></span><button type="button" class="btn tonal small" onClick={onAdd}><IconPlus size="sm" /> {noun}</button></>;
}

// The roles as a filter: all, then each role.
export function RoleFilter({ value, onChange }: { value: string; onChange: (role: string) => void }): JSX.Element {
  const options = [["all", t("all")], ...ROLES.map((name) => [name, tw(name)])] as [string, string][];
  return <Segmented label={t("role")} value={value} onChange={onChange} options={options} />;
}

// The two coverage matrices' columns: a head (who the row is of), one per animation or layer, how much
// is done. Narrower than its least width, the matrix scrolls: a column keeps CELL, and the
// done column room for its ring and numbers.
const DONE = 150;
const CELL = 112;
const DONE_ROOM = 190;

export const matrixGrid = (head: number, columns: number): string =>
  `grid-template-columns: ${head}px repeat(${Math.max(columns, 1)}, minmax(0, 1fr)) ${DONE}px; min-width: ${head + columns * CELL + DONE_ROOM}px`;

// Whether a name holds what was searched for, in any case.
export const matches = (name: string, query: string): boolean => name.toLowerCase().includes(query.trim().toLowerCase());
