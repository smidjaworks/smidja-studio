// The frame sets place's parts (frame_sets.tsx): the drawer for the set in focus, the toolbar
// over the grid, and one set's tile with its badge and menu.

import type { JSX } from "preact";
import { dayText } from "../../lib/format.js";
import { setHashParams } from "../../lib/route.js";
import { SelectBox as Dropdown } from "../../ui/select.js";
import { QueryInput } from "../../ui/query_input.js";
import { IconArrowRight, IconChecklist, IconExpand } from "../../ui/icons.js";
import { ItemMenu } from "../../shared/item_menu.js";
import type { ItemAction } from "../../shared/item_menu.js";
import { History } from "../../shared/history.js";
import { ImageTile } from "../../shared/imagetile.js";
import * as api from "../../lib/api.js";
import { ChipGroup } from "../../ui/chip.js";
import { Thumb } from "../../shared/thumb.js";
import { TileSize } from "../../shared/tilesize.js";
import type { TileSizeName } from "../../shared/tilesize.js";
import { EmptyState } from "../../ui/empty.js";
import { Drawer } from "../../ui/drawer.js";
import { FILTERS, LAYOUTS, SORTS, countOf, keyOf, sizeLine } from "./frame_sets_model.js";
import { Segmented } from "../../ui/toggles.js";
import type { FrameSource, ListedSet } from "./frame_sets_model.js";
import { t, tw } from "../../lib/i18n.js";

type SetDrawerProps = {
  set: ListedSet;
  onClose: () => void;
  onOpen: (set: ListedSet) => void;
  onShow: (set: ListedSet) => void;
  onRemove: (list: ListedSet[]) => void;
  onRename: (set: ListedSet) => void;
};

// The right-hand drawer, headed as the library's: what the set is, then its history (which says
// what it was made from), the catalog entries using it, and the ways on.
export function SetDrawer({ set, onClose, onOpen, onShow, onRemove, onRename }: SetDrawerProps): JSX.Element {
  return (
    <Drawer className="lib-drawer" label={t("about this frame set")} scrim onClose={onClose}
      lead={<Thumb item={{ kind: "frameset", ref: set.name, project: set.project_path }} lazy={false} />}
      title={set.name} titleTip={set.path}
      meta={[
        <span class="mono">{sizeLine(set)}</span>,
        `${set.project}${set.updated ? ` · ${dayText(set.updated)}` : ""}${set.external ? ` · ${t("a folder opened as it is")}` : ""}`,
      ]}
      foot={<div class="lib-drawer-actions">
        {!set.external && <button class="btn text small remove" onClick={() => onRemove([set])}>{t("remove…")}</button>}
        {!set.external && <button class="btn text small" onClick={() => onRename(set)}>{t("rename…")}</button>}
        <button class="btn tonal small" onClick={() => onShow(set)}>{t("show frames")}</button>
        <button class="btn filled small" onClick={() => onOpen(set)}>{t("open the set →")}</button>
      </div>}>
      {!set.external && <History key={keyOf(set)} kind="frameset" id={set.name} project={set.project_path}
        empty={t("Not made from another set, and nothing has been made from it yet.")} />}
      <div class="cap">{t("used by")}</div>
      {set.used_by.length === 0
        ? <EmptyState inline icon={IconChecklist} title={t("nothing links to this set")}>{t("A catalog slot that links it shows here.")}</EmptyState>
        : <ul class="fs-used">{set.used_by.map((use) => <li key={use}>{use}</li>)}</ul>}
    </Drawer>
  );
}

type SetToolsProps = {
  game: string | null;
  matched: ListedSet[];
  filter: string;
  onFilter: (filter: string) => void;
  query: string;
  onQuery: (query: string) => void;
  projects: FrameSource[];
  narrowed: FrameSource | null;
  sort: string;
  onSort: (sort: string) => void;
  tiles: TileSizeName;
  onTiles: (size: TileSizeName) => void;
  layout: string;
  onLayout: (layout: string) => void;
};

// Which sets (with their counts), then the search, the source, the order and the tile size.
export function SetTools({ game, matched, filter, onFilter, query, onQuery, projects, narrowed, sort, onSort, tiles, onTiles, layout, onLayout }: SetToolsProps): JSX.Element {
  return (
    <>
      <ChipGroup className="lib-kinds" label={t("which sets")} value={filter} onChange={onFilter}
        options={FILTERS.map((each) => ({ value: each.id, label: tw(each.label), count: countOf(matched, each) }))} />
      <div class="lib-tools">
        <div class="lib-search">
          <QueryInput label={t("search frame sets")} value={query} onChange={onQuery} keys={[]} suggestions={[]}
            placeholder={t("search a name, source or the set it was made from")} />
        </div>
        {projects.length > 1 && <div class="lib-pick"><span>{t("source")}</span>
          <Dropdown label={t("source")} value={narrowed ? narrowed.id : "all"}
            onChange={(event) => setHashParams({ project: event.currentTarget.value === "all" ? null : event.currentTarget.value })}
            options={[
              { value: "all", label: t("all sources"), detail: game ? t("everything in {game}", { game }) : t("everything in this game") },
              ...projects.map((source, index) => ({ value: source.id, label: source.label, detail: index === 0 ? t("the main folder") : t("footage folder") })),
            ]} /></div>}
        <div class="lib-pick"><span>{t("sort")}</span>
          <Dropdown label={t("sort")} value={sort} onChange={(event) => onSort(event.currentTarget.value)}
            options={SORTS.map((each) => [each.id, tw(each.label)])} /></div>
        <div class="lib-pick"><span>{t("size")}</span><TileSize value={tiles} onChange={onTiles} /></div>
        <Segmented label={t("layout")} value={layout} onChange={onLayout}
          options={LAYOUTS.map(([id, label]) => ({ value: id, label: tw(label) }))} />
      </div>
    </>
  );
}

// A set's badge: what it was made from, or that it is a folder opened as it is.
// (Called, not drawn as a component, so a set with neither passes no badge at all.)
function badgeOf(set: ListedSet): JSX.Element | null {
  if (set.from) return <span class="kind-badge fs-badge" title={t("made from {name}", { name: set.from })}>↩ {set.from}</span>;
  return set.external ? <span class="kind-badge fs-badge" title={set.path}>{t("folder")}</span> : null;
}

type SetTileProps = {
  set: ListedSet;
  at: number;
  isCursor: boolean;
  isFocus: boolean;
  isSelected: boolean;
  onFocus: () => void;
  onShow: (set: ListedSet) => void;
  onOpen: (set: ListedSet) => void;
  onSelect: (set: ListedSet) => void;
  onRemove: (list: ListedSet[]) => void;
  // What the set can become (shared/set_make.tsx), first in its menu.
  makes: ItemAction[];
  // A copy of it, and its saved sheet offered to the catalog: the rows "this set ▾" has too.
  keeps: ItemAction[];
};

// One set's card. Its ItemMenu: what it can become, then show frames, open the set (on the step
// it would resume at), duplicate, assign to catalog…, rename set…, and remove… last unless the set
// is a folder opened as it is.
export function SetTile({ set, at, isCursor, isFocus, isSelected, onFocus, onShow, onOpen, onSelect, onRemove, makes, keeps }: SetTileProps): JSX.Element {
  const menu = <ItemMenu label={t("{name}: make from it, show frames, open, copy, rename or remove", { name: set.name })}
    title={t("make from it, show frames, open, copy, rename or remove")} onRemove={set.external ? null : () => onRemove([set])}
    items={[
      ...makes,
      { id: "show", label: t("show frames"), icon: <IconExpand size="md" />, onPick: () => onShow(set) },
      { id: "open", label: t("open the set"), icon: <IconArrowRight size="md" />, onPick: () => onOpen(set) },
      ...keeps,
    ]} />;
  return (
    <ImageTile item={{ prompt: set.name }} at={at} cursor={isCursor}
      src={api.catalog.framesetThumbUrl(set.project_path, set.name, 320)} badge={badgeOf(set)}
      className={"static" + (isFocus ? " focus" : "")}
      selected={isSelected}
      onClick={onFocus}
      onOpen={() => onShow(set)} dblOpen={false} openLabel={t("show every frame")} openTitle={t("show frames")}
      onSelect={set.external ? undefined : () => onSelect(set)}
      caption={<span class="fs-cap" title={`${set.name}
${set.project}${set.from ? ` · ${t("made from {name}", { name: set.from })}` : ""}`}>
        <span class="name">{set.name}</span><span class="mono lib-date">{sizeLine(set)}</span></span>}
      tools={menu} />
  );
}
