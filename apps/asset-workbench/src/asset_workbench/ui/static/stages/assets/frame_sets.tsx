// The frame sets place: the open game's sets, from its own folder and each footage folder it
// reads (canvas 2026-10-24, S2), with what each takes on disk, what was made from it and which
// catalog entries use it. It narrows to one source (?project=<id>), and a set can be opened in
// its build step or removed from here. Laid out as the library is: the same toolbar, cards, keys
// and a drawer for the one in focus. What it lists is frame_sets_model.ts; its drawer, toolbar
// and tiles are frame_sets_parts.tsx.

import type { JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import { useHashParam } from "../../lib/route.js";
import { gridActions, useGridCursor } from "../../lib/gridcursor.js";
import { defineKeys } from "../../lib/keymap.js";
import { useBanner } from "../../ui/banner.js";
import { KeyHints } from "../../ui/key_hints.js";
import { IconChecklist, IconChevronLeft, IconCopy, IconFilm, IconPencil } from "../../ui/icons.js";
import { FrameSetViewer } from "../../shared/frameviewer.js";
import { RemoveSheet, removedLine } from "../../shared/removeset.js";
import { RenameSetDialog, renamedLine } from "../../shared/renameset.js";
import type { RenamedSet } from "../../shared/renameset.js";
import * as api from "../../lib/api.js";
import { TILE_SIZE_ACTIONS, tileClass, tileSizeActions, useTileSize } from "../../shared/tilesize.js";
import { useAnswer } from "../../lib/hooks.js";
import { CouldNotLoad, EmptyState, Loading, NoMatch } from "../../ui/empty.js";
import { PageHead } from "../../ui/page_head.js";
import { toggled } from "../../lib/collections.js";
import { RemoveSelected, SelectionBar } from "../../shared/selection_bar.js";
import { countLine, filterTest, keyOf, listedSets, listedSheets, matchingSets, removable, sourceGroups } from "./frame_sets_model.js";
import type { ListedSet, ListedSheet, RemovableSet, SetToRemove, SourceGroup } from "./frame_sets_model.js";
import { usePref } from "../../lib/prefs.js";
import { SetTile, SetTools, SheetTile } from "./frame_sets_parts.js";
import { SetBand, useColumns, withBand } from "./set_band.js";
import { assignRows, assignSavedSheet, duplicateRow, duplicateSet, renameRow, setMakeActions } from "../../shared/set_make.js";
import { AssignDialog, assignedLine } from "../../shared/assign_dialog.js";
import type { ItemAction } from "../../shared/item_menu.js";
import { MirrorSheet, mirroredLine } from "../../shared/mirror_sheet.js";
import { BelongsToDialog, belongedLine } from "../../shared/belongs_to.js";
import { SetsByCharacter } from "./sets_by_character.js";
import { charactersOf, setTree } from "./sets_tree_model.js";
import { t, tn, w } from "../../lib/i18n.js";

// The frame sets' keys (lib/keymap.js), under the grid, as in the library; a click opens the drawer.
defineKeys("framesets", gridActions({
  select: { keys: ["x"], label: w("select") },
  remove: { keys: ["delete", "backspace"], label: w("remove") },
  details: { keys: ["enter"], label: w("details"), fixed: true },
  ...TILE_SIZE_ACTIONS,
}));

type OpenedSet = { project_path: string; set: string; sheet?: string };

type FrameSetsPlaceProps = {
  game: string | null;
  version: number;
  onChanged: () => void;
  onOpenSet: (opened: OpenedSet) => void;
  onBack?: (() => void) | null;
  // In assets, under its kind chips (board K): no head of its own, the tiles in the assets' body.
  inAssets?: boolean;
};

// What the place holds: the overview, how it is narrowed, filtered, searched and ordered, and
// which sets are in focus, selected, being removed or shown in the viewer (each by keyOf).
function useFrameSets(version: number) {
  // The source the list is narrowed to (its id), kept in the address; none lists every source.
  const projectId = useHashParam("project");
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("newest");
  const [layout, setLayout] = usePref("framesets.layout", "grid");
  // The tile size is remembered for the whole workbench, not per game.
  const [tiles, setTiles] = useTileSize("framesets", "global");
  const [focus, setFocus] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [removing, setRemoving] = useState<SetToRemove[] | null>(null);
  const [viewing, setViewing] = useState<string | null>(null);
  // The set a mirrored copy is being made of.
  const [mirroring, setMirroring] = useState<ListedSet | null>(null);
  // A set's saved sheet, offered to the catalog.
  const [assigning, setAssigning] = useState<Schema<"LibraryEntry"> | null>(null);
  // The set a new name is asked for.
  const [renaming, setRenaming] = useState<ListedSet | null>(null);
  // The set whose character is asked (*belongs to…*, the tree's rows).
  const [belonging, setBelonging] = useState<ListedSet | null>(null);
  const showBanner = useBanner();
  const asked = useAnswer(() => api.framesets.overview(), [version], { onErrorShown: showBanner.error });
  const { answer: overview, reload: load } = asked;
  const projects = overview ? overview.projects : [];
  const narrowed = projects.find((source) => source.id === projectId) || null;
  const all = listedSets(projects, narrowed, sort);
  const matched = matchingSets(all, query);
  const shown = matched.filter(filterTest(filter));
  return {
    overview, failed: asked.error, load, projects, narrowed, all, matched, shown,
    filter, setFilter, query, setQuery, sort, setSort, tiles, setTiles, layout, setLayout,
    focus, setFocus, selected, setSelected, removing, setRemoving, viewing, setViewing, mirroring, setMirroring,
    assigning, setAssigning, renaming, setRenaming, belonging, setBelonging, characters: charactersOf(projects),
  };
}

type FrameSetsState = ReturnType<typeof useFrameSets>;

// The dialogs a set's menu and band open, and what follows each: its done line (said by the shared
// dialog's module), the list read again, and the drawer and viewer let go of a set gone or renamed.
function useSetDialogs(state: FrameSetsState, onChanged: () => void) {
  const showBanner = useBanner();
  const failed = (error: unknown): void => { showBanner.error(error as Error); };
  const changed = (line: string): void => { showBanner.done(line); state.load(); onChanged(); };
  const letGo = (): void => { state.setFocus(null); state.setViewing(null); };
  // A set made from another (an edit, a mirrored copy) joins the list.
  const made = (): void => { state.setMirroring(null); state.load(); onChanged(); };
  const mirrored = (result: Answer<"mirrorFrameSet">): void => { state.setMirroring(null); changed(mirroredLine(result)); };
  // What a set can become, first in its tile's menu; a folder opened as it is makes nothing here.
  const makes = (set: ListedSet): ItemAction[] => (set.external ? [] : setMakeActions({
    set: { name: set.name, count: set.count, project: set.project_path }, taken: state.all.map((one) => one.name),
    onMirror: () => state.setMirroring(set), onMade: made, onError: failed,
  }));
  // The rows "this set ▾" has beside the makes (shared/set_make.tsx): an unchanged copy, the set's
  // saved sheet offered to the catalog, and a new name. A folder opened as it is has none.
  const duplicate = (set: ListedSet): void => { duplicateSet(set.name, state.all.map((one) => one.name)).then(changed).catch(failed); };
  const assign = (set: ListedSet): void => {
    assignSavedSheet(set.name).then((found) => (found.saved ? state.setAssigning(found.saved) : showBanner(found.missing))).catch(failed);
  };
  const keeps = (set: ListedSet): ItemAction[] => (set.external ? [] : [
    { ...duplicateRow(set.name, false), icon: <IconCopy size="md" />, onPick: () => duplicate(set) },
    ...assignRows().map((row) => ({ ...row, icon: <IconChecklist size="md" />, onPick: () => assign(set) })),
    { ...renameRow(false), icon: <IconPencil size="md" />, onPick: () => state.setRenaming(set) },
  ]);
  const assigned = (slots: unknown[]): void => { state.setAssigning(null); changed(assignedLine(slots)); };
  const renamed = (result: RenamedSet): void => { state.setRenaming(null); letGo(); changed(renamedLine(result)); };
  const done = (results: unknown[]): void => { state.setRemoving(null); state.setSelected(new Set()); letGo(); changed(removedLine(results)); };
  const belonged = (row: Answer<"setFrameSetCharacter">): void => { state.setBelonging(null); changed(belongedLine(row, state.characters)); };
  return { makes, keeps, assigned, mirrored, renamed, done, belonged };
}

// Which sets are chosen and shown: open one, show it in the viewer, select it, ask to remove, and
// step the viewer.
function useSetSelection(state: FrameSetsState, onOpenSet: FrameSetsPlaceProps["onOpenSet"]) {
  const { shown, viewing, setViewing, setSelected, setRemoving } = state;
  const ask = (list: RemovableSet[]): void => { if (removable(list).length) setRemoving(removable(list)); };
  const open = (set: RemovableSet): void => onOpenSet({ project_path: set.project_path, set: set.name });
  // A sheet opens on the sheet place, with the set it is packed from.
  const openSheet = (row: ListedSheet): void => onOpenSet({ project_path: row.project_path, set: row.set, sheet: row.name });
  const show = (set: ListedSet): void => setViewing(keyOf(set));
  const toggle = (set: ListedSet): void => setSelected((before) => toggled(before, keyOf(set)));
  // The viewer's [ and ] go to the set before or after it, in the order the grid shows.
  const step = (delta: number): void => {
    const at = shown.findIndex((set) => keyOf(set) === viewing);
    const next = shown[at + delta];
    if (next) setViewing(keyOf(next));
  };
  return { ask, open, openSheet, show, toggle, step };
}

// What is done to the sets: what is chosen and shown, and what the dialogs do.
function useSetActions(state: FrameSetsState, { onOpenSet, onChanged }: Pick<FrameSetsPlaceProps, "onOpenSet" | "onChanged">) {
  return { ...useSetSelection(state, onOpenSet), ...useSetDialogs(state, onChanged) };
}

type SetActions = ReturnType<typeof useSetActions>;

// The keyboard cursor (lib/gridcursor.js), as in the library. Delete takes the selection when
// there is one, else the tile under the cursor, else the set opened in place. Read from a
// ref set each render, since the listener is put back only after the next paint.
function useFrameSetKeys(state: FrameSetsState, chosen: ListedSet[], focused: ListedSet | null, isViewing: boolean, actions: SetActions) {
  const { shown, tiles, setTiles, setSelected, setFocus } = state;
  const chosenNow = useRef<ListedSet[]>([]);
  chosenNow.current = chosen.length ? chosen : focused ? [focused] : [];
  const under = (at: number | null): ListedSet | null => (at === null ? null : shown[at]);
  return useGridCursor({
    count: shown.length, active: state.overview !== null && state.removing === null && !isViewing,
    // Escape closes the set opened in place first, then clears the selection.
    onEscape: () => (state.focus !== null ? setFocus(null) : setSelected(new Set())), scope: "framesets",
    on: {
      ...tileSizeActions(tiles, setTiles),
      remove: (event, at) => {
        const set = under(at);
        const list = chosen.length || !set ? chosenNow.current : [set];
        if (!removable(list).length) return false;
        event.preventDefault();
        actions.ask(list);
      },
      select: (event, at) => {
        const set = under(at);
        if (!set || set.external) return false;
        event.preventDefault();
        actions.toggle(set);
      },
      details: (event, at) => {
        const set = under(at);
        const target = event.target as HTMLElement | null; // a key's target is an element
        if (!set || (target && /^(BUTTON|A)$/.test(target.tagName))) return false;
        event.preventDefault();
        setFocus(state.focus === keyOf(set) ? null : keyOf(set));
      },
    },
  });
}

type SetGridProps = {
  state: FrameSetsState;
  actions: SetActions;
  cursor: number | null;
  gridRef: AnyRef;
  bulkBar: JSX.Element | false;
};

// The tiles, or why there are none, with the key hints under them.
function SetGrid({ state, actions, cursor, gridRef, bulkBar }: SetGridProps): JSX.Element {
  const { all, shown, query, focus, setFocus, selected } = state;
  // Before the empty branch: a hook is called on every render. The first tile tells a grid that
  // shows other sets (a group of its own when by source) from the one measured.
  const columns = useColumns(gridRef, `${state.layout} ${state.tiles} ${shown.length} ${shown.length ? keyOf(shown[0]) : ""}`);
  if (shown.length === 0) {
    return <>{bulkBar}{all.length === 0
      ? <EmptyState icon={IconFilm} title={t("no frame sets from this source")}>{t("Pick all sources.")}</EmptyState>
      : <NoMatch title={query.trim() ? t("no set matches “{query}”", { query: query.trim() }) : t("no set matches")}
        clear={t("clear filters, show all {n}", { n: all.length })} onClear={() => { state.setQuery(""); state.setFilter("all"); }}>{t("The search and the filter above hide every set.")}</NoMatch>}</>;
  }
  const tile = (set: ListedSet) => {
    const at = shown.indexOf(set);
    return <SetTile key={keyOf(set)} set={set} at={at} isCursor={at === cursor}
      isFocus={focus === keyOf(set)} isSelected={selected.has(keyOf(set))}
      onFocus={() => setFocus(focus === keyOf(set) ? null : keyOf(set))}
      onShow={actions.show} onOpen={actions.open} onSelect={actions.toggle} onRemove={actions.ask} makes={actions.makes(set)} keeps={actions.keeps(set)} />;
  };
  // The set in focus opens in a band under its row (board O), the grid kept in view.
  const opened = shown.find((set) => keyOf(set) === focus) || null;
  const band = opened && <SetBand key={keyOf(opened)} set={opened} onOpen={actions.open} onShow={actions.show}
    onRename={(set) => state.setRenaming(set)} onRemove={actions.ask} onClose={() => setFocus(null)} />;
  const laid = (sets: ListedSet[]) => withBand(sets, opened && sets.includes(opened) ? opened : null, columns, tile, band || null);
  if (state.layout === "character") return <><SetsTree state={state} actions={actions} /><KeyHints scope="framesets" dock={bulkBar} /></>;
  return (
    <>
      {state.layout === "source"
        ? <div ref={gridRef}>{sourceGroups(shown, state.all, listedSheets(state.projects, state.narrowed)).map((group) =>
          <SourceSection key={group.key} group={group} tiles={state.tiles} laid={laid} onSheet={actions.openSheet} />)}</div>
        : <div class={"gallery-grid " + tileClass(state.tiles)} ref={gridRef}>{laid(shown)}</div>}
      <KeyHints scope="framesets" dock={bulkBar} />
    </>
  );
}

// The sets as one tree by character (sets and characters canvas 2026-11-23, C1).
function SetsTree({ state, actions }: { state: FrameSetsState; actions: SetActions }): JSX.Element {
  const tree = setTree(state.shown, state.all, listedSheets(state.projects, state.narrowed), state.characters);
  return <SetsByCharacter tree={tree} characters={state.characters}
    actions={{ onShow: actions.show, onOpen: actions.open, onSheet: actions.openSheet, onBelongs: state.setBelonging }} />;
}

// One source and the sets that came of it (build places rethink canvas 2026-11-17, B).
type SourceSectionProps = { group: SourceGroup; tiles: string; laid: (sets: ListedSet[]) => JSX.Element[]; onSheet: (row: ListedSheet) => void };

function SourceSection({ group, tiles, laid, onSheet }: SourceSectionProps): JSX.Element {
  return (
    <section class="prompt-group source-group" aria-label={t("{source} and what was made from it", { source: group.label })}>
      <div class="group-head"><span class="group-text" title={group.label}>{t("{source} and what was made from it", { source: group.label })}</span>
        <span class="hint">{tn(group.sets.length, "{n} frame set", "{n} frame sets")}</span></div>
      <div class={"gallery-grid " + tileClass(tiles)}>{laid(group.sets)}
        {group.sheets.map((row) => <SheetTile key={row.name} row={row} onOpen={onSheet} />)}</div>
      {group.alsoOn.length > 0 && <p class="hint fs-also-on">{t("also on the sheet {names}", { names: group.alsoOn.map((row) => row.name).join(", ") })}</p>}
    </section>
  );
}

// The page's body: reading, nothing yet, or the toolbar over the grid.
function SetsBody({ game, state, actions, cursor, gridRef, bulkBar }: SetGridProps & { game: string | null }): JSX.Element {
  if (state.overview === null && state.failed) return <CouldNotLoad title={t("the frame sets could not be read")} error={state.failed} onRetry={state.load} />;
  if (state.overview === null) return <Loading>{t("reading the frame sets…")}</Loading>;
  if (state.all.length === 0 && !state.narrowed) {
    return <EmptyState icon={IconFilm} title={t("no frame sets yet")}>{t("Build one from kept renders in assets, import a folder or a video, or add footage to the game from its tab.")}</EmptyState>;
  }
  return (
    <>
      <SetTools game={game} matched={state.matched} filter={state.filter} onFilter={state.setFilter}
        query={state.query} onQuery={state.setQuery} projects={state.projects} narrowed={state.narrowed}
        sort={state.sort} onSort={state.setSort} tiles={state.tiles} onTiles={state.setTiles}
        layout={state.layout} onLayout={state.setLayout} />
      <SetGrid state={state} actions={actions} cursor={cursor} gridRef={gridRef} bulkBar={bulkBar} />
    </>
  );
}

// The head of the place, left out in assets, whose own head says where the sets are.
function SetsHead({ game, state, onBack }: { game: string | null; state: FrameSetsState; onBack?: (() => void) | null }): JSX.Element {
  const { overview, all } = state;
  return (
    <PageHead title={t("frame sets")} hint={game ? t("the sets of {game}, from every source", { game }) : t("the sets of this game, from every source")}
      count={overview !== null && countLine(all, state.projects, state.narrowed)}>
      {onBack && overview && overview.active && overview.active.set && <button type="button" class="btn text small" onClick={onBack}><IconChevronLeft size="md" /> {t("back to {name}", { name: overview.active.set })}</button>}
    </PageHead>
  );
}

export function FrameSetsPlace({ game, version, onChanged, onOpenSet, onBack, inAssets = false }: FrameSetsPlaceProps): JSX.Element {
  const state = useFrameSets(version);
  const { overview, all, shown, focus, setFocus, selected, setSelected, removing, setRemoving, viewing, setViewing } = state;
  const actions = useSetActions(state, { onOpenSet, onChanged });
  const focused = all.find((set) => keyOf(set) === focus) || null;
  const viewed = shown.find((set) => keyOf(set) === viewing) || null;
  const chosen = all.filter((set) => selected.has(keyOf(set)));
  const { cursor, gridRef } = useFrameSetKeys(state, chosen, focused, viewed !== null, actions);
  // Floats over the grid, docked above the key hints, so selecting never moves a tile.
  const bulkBar = chosen.length > 0 && <SelectionBar count={chosen.length} label={t("selected frame sets")} onClear={() => setSelected(new Set())}>
    <span class="grow"></span>
    <RemoveSelected count={chosen.length} onClick={() => actions.ask(chosen)} />
  </SelectionBar>;
  return (
    <div class={inAssets ? "assets-sets" : "stage library"}>
      {!inAssets && <SetsHead game={game} state={state} onBack={onBack} />}
      <div class="lib-split">
        <div class="stage-body">
          <SetsBody game={game} state={state} actions={actions} cursor={cursor} gridRef={gridRef} bulkBar={bulkBar} />
        </div>
      </div>
      {viewed && <FrameSetViewer key={viewing} set={viewed} onClose={() => setViewing(null)} onOpen={actions.open} onStep={actions.step}
        onRemove={viewed.external ? undefined : (set) => { setViewing(null); actions.ask([set]); }} />}
      {removing && <RemoveSheet sets={removing} onClose={() => setRemoving(null)} onDone={actions.done} />}
      {state.renaming && <RenameSetDialog set={{ name: state.renaming.name, count: state.renaming.count, project: state.renaming.project_path }}
        onClose={() => state.setRenaming(null)} onDone={actions.renamed} />}
      {state.assigning && <AssignDialog entry={state.assigning} onClose={() => state.setAssigning(null)}
        onDone={actions.assigned} />}
      {state.belonging && state.belonging.id && <BelongsToDialog characters={state.characters} onClose={() => state.setBelonging(null)} onDone={actions.belonged}
        set={{ id: state.belonging.id, name: state.belonging.name, project: state.belonging.project_path, character_id: state.belonging.character_id }} />}
      {state.mirroring && <MirrorSheet set={state.mirroring.name} taken={new Set(all.map((set) => set.name))}
        onClose={() => state.setMirroring(null)}
        onDone={actions.mirrored} />}
    </div>
  );
}
