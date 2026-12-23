// The parts of the shared picker's body (picker.tsx): a dialog's two bar lines, or an inline
// picker's row of places over the grid; the side list of places; the filter and scope bars; the
// pictures used before; the grid of tiles under their groups (PickGrid, which other grids of pick
// tiles use too); and, inline, the pane that reads the prompt of the one pointed at.

import type { JSX } from "preact";
import { Tabs, tabPanel } from "../ui/tabs.js";
import { CouldNotLoad, EmptyState, Loading } from "../ui/empty.js";
import { IconImage } from "../ui/icons.js";
import { NO_SCOPE, ScopeBar, isScoped, pipelinesOf, runsOf } from "./gallery_scope.js";
import { ImageTile, PickGrid } from "./imagetile.js";
import { PickDetail } from "./pickdetail.js";
import { thumbRef } from "./thumb.js";
import { Thumb } from "./thumb.js";
import { TileSize } from "./tilesize.js";
import type { TileSizeName } from "./tilesize.js";
import { ShowMenu } from "./show_menu.js";
import { FilterBar, FilterNoMatch, NO_FILTER } from "./filter_bar.js";
import { TABS, nameOf, tileLabel, wordsOf } from "./picker_model.js";
import type { CustomPlace, PickerGroup, PickerItem, PlaceId } from "./picker_model.js";
import { Segmented } from "../ui/toggles.js";
import { DropVeil } from "../ui/drop_veil.js";
import { useFileInput } from "../ui/file_input.js";
import { joined } from "../lib/format.js";
import { useProgressive } from "../lib/hooks.js";
import { t, tw } from "../lib/i18n.js";

const NO_KEPT = new Set<string>();

export type Filter = typeof NO_FILTER;
export type Scope = typeof NO_SCOPE;

// A side list's row: a place's id, or a group's head.
export type SideEntry = string | { head: string };

type Pointed = {
  shown: PickerItem | null;
  handlers: (key: string) => Record<string, () => void>;
  clicked: (key: string) => void;
};

// What the body worked out, for its parts to draw.
// A place whose read failed: why, and asking it again.
export type Unread = { error: Error; retry: () => void };

export type PickerView = {
  tab: string;
  choose: (id: string) => void;
  filter: Filter;
  setFilter: (filter: Filter) => void;
  scope: Scope;
  setScope: (scope: Scope) => void;
  size: TileSizeName;
  setSize: (size: TileSizeName) => void;
  parts: Set<string>;
  all: PickerItem[];
  narrowed: PickerItem[];
  shown: PickerItem[];
  groups: PickerGroup[];
  chosen: ReadonlyArray<string>;
  multi: boolean;
  pointed: Pointed;
  isLoading: boolean;
  unread: Unread | null;
  // The id of the grid the place tabs control, null when there are no tabs.
  panel: string | null;
  lead: PickerItem[];
  counted: (id: string) => string;
  handleClick: (item: PickerItem, event: MouseEvent) => void;
  enlarge: (item: PickerItem) => void;
  // Files are dragged over the left pane of a two-pane picker that takes a file from disk.
  isDropOver: boolean;
};

// The body's own props, as the parts read them.
type PickerOptions = {
  places: ReadonlyArray<string>;
  refuse?: ((item: PickerItem) => string | null | undefined | false) | null;
  onUse?: ((item: PickerItem) => void) | null;
  onTake?: ((file: File) => void) | null;
  detail?: boolean;
  inline?: boolean;
  shelf?: boolean;
  noteOf?: ((item: PickerItem) => string | null) | null;
  onHold?: ((item: PickerItem) => (event: DragEvent) => void) | null;
  empty?: Record<string, string>;
  custom?: Record<string, CustomPlace>;
  side?: ReadonlyArray<SideEntry> | null;
};

type PickerPartProps = { picker: PickerView; options: PickerOptions };

const labelOf = (id: string, custom: Record<string, CustomPlace> = {}): string => custom[id]?.label || tw(TABS[id as PlaceId][0]);
// A place's tab: its name and how many pictures it holds.
const counted = (words: string, n: number | string): JSX.Element => <>{words} <span class="mono">{n}</span></>;
const placeTab = (picker: PickerView, custom: Record<string, CustomPlace> | undefined) =>
  (id: string) => [id, counted(labelOf(id, custom), picker.counted(id))] as const;

// An inline picker's row over the grid: the places as tabs, what the tiles show and how big they are.
export function PickerTop({ picker, options }: PickerPartProps): JSX.Element {
  const { places, custom } = options;
  return (
    <div class="pkr-top">
      {places.length > 1 && <Tabs className="pkr-tabs" label={t("where the pictures are")} value={picker.tab} onChange={picker.choose}
        panel={picker.panel ?? undefined} tabs={places.map(placeTab(picker, custom))} />}
      <span class="grow"></span>
      <ShowMenu place="pickers" />
      <TileSize value={picker.size} onChange={picker.setSize} />
    </div>
  );
}

// A shelf's row over the grid: where the pictures are, as one switch (the shelf's own tabs are above).
export function PickerSources({ picker, options }: PickerPartProps): JSX.Element | null {
  if (options.places.length < 2) return null;
  return <Segmented label={t("where the pictures are")} value={picker.tab} onChange={picker.choose}
    options={options.places.map((id) => ({ value: id, label: counted(labelOf(id, options.custom), picker.counted(id)) }))} />;
}

// The bar as two plain lines (D18, approved 2026-12-19): where the pictures are from, with "from
// disk…" a button that opens the system's window; then search, the filter, and the view. A side
// list of places (`side`) stands in for the tabs.
export function PickerLines({ picker, options }: PickerPartProps): JSX.Element {
  const { places, custom, side } = options;
  const tabs = side ? [] : places.filter((id) => id !== "disk");
  return (
    <>
      {(tabs.length > 1 || places.includes("disk")) && <div class="pkr-top pkr-where">
        {tabs.length > 1 && <Tabs className="pkr-tabs" label={t("where the pictures are")} value={picker.tab} onChange={picker.choose}
          panel={picker.panel ?? undefined} tabs={tabs.map(placeTab(picker, custom))} />}
        <span class="grow"></span>
        {places.includes("disk") && <FromDisk multi={picker.multi} onTake={(file) => options.onTake && options.onTake(file)} />}
      </div>}
      <div class="pkr-top pkr-view">
        <FilterBar items={picker.narrowed} filter={picker.filter} onChange={picker.setFilter} shown={picker.shown.length} searchable={true} />
        <ShowMenu place="pickers" />
        <TileSize value={picker.size} onChange={picker.setSize} />
      </div>
    </>
  );
}

// "from disk…": the system's own window, never a list the app draws; a file is used once.
export function FromDisk({ multi, onTake }: { multi: boolean; onTake: (file: File) => void }): JSX.Element {
  const take = (files: File[]) => (multi ? files : files.slice(0, 1)).forEach((file) => onTake(file));
  const files = useFileInput(take, { accept: "image/*", multiple: multi, label: multi ? t("choose image files") : t("choose an image file") });
  return <><button type="button" class="btn tonal small" title={t("A file from disk is used once and is not remembered.")}
    onClick={files.choose}>{t("from disk…")}</button>{files.input}</>;
}

// The places as a side list at the left of the left pane (references canvas B2), when the caller asks for one.
export function PickerPlaces({ picker, options }: PickerPartProps): JSX.Element | null {
  const { side, custom } = options;
  if (!side) return null;
  return (
    <nav class="pkr-side">
      <Tabs vertical label={t("where the pictures are")} value={picker.tab} onChange={picker.choose} panel={picker.panel ?? undefined}
        tabs={side.map((entry) => (typeof entry === "object" ? entry.head : [entry, <span class="set-nav-it"><span class="set-nav-name">{labelOf(entry, custom)}</span>
          <span class="mono hint">{picker.counted(entry).trim()}</span></span>] as const))} />
    </nav>
  );
}

type PickerTileProps = { item: PickerItem; picker: PickerView; options: PickerOptions };

// One picture to choose: its caption and small line by the parts shown, its place in the order.
function PickerTile({ item, picker, options }: PickerTileProps): JSX.Element {
  const { refuse, onUse, noteOf, onHold } = options;
  const chosenAt = picker.chosen.indexOf(item.key);
  const refused = (refuse && refuse(item)) || null;
  const words = wordsOf(item, picker.parts);
  return (
    <ImageTile pick thumb={<Thumb item={thumbRef(item)} w={320} alt={item.prompt || ""} />}
      caption={words[0] || ""} sub={joined(...words.slice(1), noteOf?.(item))} on={chosenAt >= 0} order={picker.multi && chosenAt >= 0 ? chosenAt + 1 : null}
      refused={refused} starred={!!item.starred && picker.parts.has("marks")} title={item.prompt || nameOf(item)}
      label={tileLabel(item, refused, chosenAt, picker.multi)}
      onClick={(event: MouseEvent) => picker.handleClick(item, event)} onDblClick={onUse ? () => onUse(item) : undefined}
      onEnlarge={() => picker.enlarge(item)} pointer={picker.pointed.handlers(item.key)} onHold={onHold?.(item)} />
  );
}

// The pictures used before, offered again above the grid.
function PickerRecent({ picker, onUse }: { picker: PickerView; onUse: PickerOptions["onUse"] }): JSX.Element {
  return (
    <div class="pkr-recent"><span class="hint">{t("used before")}</span>
      {picker.lead.map((item) => <ImageTile pick mini key={item.key} on={picker.chosen.includes(item.key)}
        label={t("use again: {name}", { name: nameOf(item) })} title={item.prompt || nameOf(item)} thumb={<Thumb item={thumbRef(item)} w={120} />}
        onClick={(event: MouseEvent) => picker.handleClick(item, event)} onDblClick={onUse ? () => onUse(item) : undefined} />)}
    </div>
  );
}

// The grid: reading, nothing there, nothing matching, or the tiles under their groups.
function PickerGrid({ picker, options }: PickerPartProps): JSX.Element {
  const { all, shown, groups, tab } = picker;
  if (picker.unread) return <CouldNotLoad inline title={t("could not read the pictures")} error={picker.unread.error} onRetry={picker.unread.retry} />;
  if (picker.isLoading) return <Loading inline>{t("reading the pictures…")}</Loading>;
  if (all.length === 0) return <EmptyState inline icon={IconImage} title={options.empty?.[tab] || t("nothing here yet")} />;
  if (shown.length === 0) {
    return (
      <FilterNoMatch filter={picker.filter} total={all.length} narrowing={isScoped(picker.scope)}
        onClear={() => { picker.setFilter(NO_FILTER); picker.setScope(NO_SCOPE); }} />
    );
  }
  return <PickerTiles key={tab} picker={picker} options={options} groups={groups} count={shown.length} />;
}

// The first `limit` tiles of the groups, in order; a group cut short keeps its head.
function groupsUpTo(groups: PickerGroup[], limit: number): PickerGroup[] {
  const drawn: PickerGroup[] = [];
  let left = limit;
  for (const group of groups) {
    if (left <= 0) break;
    drawn.push(group.items.length <= left ? group : { ...group, items: group.items.slice(0, left) });
    left -= group.items.length;
  }
  return drawn;
}

type PickerTilesProps = PickerPartProps & { groups: PickerGroup[]; count: number };

// The tiles under their groups, a batch at a time (useProgressive): a place of hundreds of
// pictures opens on the first batch, and the next is drawn as the grid scrolls near its end.
function PickerTiles({ picker, options, groups, count }: PickerTilesProps): JSX.Element {
  const batches = useProgressive(count);
  return (
    <>
      {groupsUpTo(groups, batches.limit).map((group) => (
        <section key={group.id}>
          {group.title && <div class="pkr-grp">{group.title}{group.hint && <> <span class="hint">{group.hint}</span></>}</div>}
          <PickGrid>{group.items.map((item) => <PickerTile key={item.key} item={item} picker={picker} options={options} />)}</PickGrid>
        </section>
      ))}
      {batches.held > 0 && <div class="lib-more" ref={(element) => { batches.sentinelRef.current = element; }}>
        <span class="hint">{t("showing {n} of {total}", { n: batches.limit, total: count })}</span>
        <button type="button" class="btn tonal" onClick={batches.more}>{t("show {n} more", { n: Math.min(96, batches.held) })}</button>
      </div>}
    </>
  );
}

// Under the top row: the bars, what was used before, the grid and, inline, the pane.
export function PickerMain({ picker, options }: PickerPartProps): JSX.Element {
  const { all, narrowed, tab } = picker;
  const hasScopes = tab === "renders" && (pipelinesOf(all).length > 1 || runsOf(all, NO_KEPT).length > 1);
  return (
    <>
      {all.length > 0 && <>
        {options.inline && <FilterBar starChip={!!options.shelf} items={narrowed} filter={picker.filter} onChange={picker.setFilter} shown={picker.shown.length} searchable={true} />}
        {hasScopes && <ScopeBar images={all} kept={NO_KEPT} scope={picker.scope} onChange={picker.setScope} />}
      </>}
      {picker.lead.length > 0 && <PickerRecent picker={picker} onUse={options.onUse} />}
      <div class="pkr-main" {...(picker.panel ? tabPanel(picker.panel, picker.tab) : {})}>
        <div class="pkr-scroll">
          {picker.isDropOver && <DropVeil title={picker.multi ? t("drop to add them from disk") : t("drop to add it from disk")}
            hint={t("A file from disk is used once and is not remembered.")} />}
          <PickerGrid picker={picker} options={options} />
        </div>
        {options.inline && options.detail !== false && <PickDetail img={picker.pointed.shown} />}
      </div>
    </>
  );
}
