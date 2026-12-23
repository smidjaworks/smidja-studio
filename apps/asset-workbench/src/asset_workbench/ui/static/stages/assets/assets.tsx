// The assets place (assets canvas 2026-10-31, U1): what the game made and what it keeps, in one
// place. The renders wait *to review*; *keep* saves one to the library at once; *drop* puts one
// aside (restorable, or removed for good). It is the gallery and the library of before: every
// project of the game, every kind (stills, clips, tracks, sheets, animations), narrowed by a
// search the server reads (catalog/library_query.py, shared/assets_search.tsx) and listed a page
// at a time. To review is grouped by run, newest first; by prompt, by look and by sweep lay the
// same tiles out as the gallery did.
//
// Its parts: assets_model.ts (the words and rules), use_address.ts and use_pages.ts (what is
// asked for and read), use_assets_list.ts (the list, its marks and layout), use_viewer.ts,
// use_states.ts (keep, drop, remove), use_handoffs.tsx (on to compose, the catalog and the rest),
// use_grid.ts (the cursor and its keys), use_import.ts (files from disk, with import_model.ts,
// import_parts.tsx and import_dialog.tsx), and the drawing: assets_facets.tsx, assets_groups.tsx,
// asset_menu.tsx (a right-click's), assets_dialogs.tsx, assets_viewer.tsx.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { dropHashParam, setHashParams, useHashParam } from "../../lib/route.js";
import { JOB_PARAM, jobTerm, jobsIn, useRunTitle } from "../../shared/run_review.js";
import { usePlaceDrop } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { t, tn, w } from "../../lib/i18n.js";
import { usePlaceStatus } from "../../lib/place_status.js";
import { IconGrid } from "../../ui/icons.js";
import { KeyHints } from "../../ui/key_hints.js";
import { CouldNotLoad, EmptyState, Loading, NoMatch } from "../../ui/empty.js";
import { gridActions } from "../../lib/gridcursor.js";
import { defineKeys } from "../../lib/keymap.js";
import { TILE_SIZE_ACTIONS, tileClass } from "../../shared/tilesize.js";
import { PANE_ACTIONS } from "../../ui/details_pane.js";
import { CopyFromGame } from "../../shared/copy_from_game.js";
import { NO_FILTER } from "../../shared/filter_bar.js";
import { MarksBulk } from "../../shared/marks.js";
import { focusAgainWords } from "../../shared/again_words.js";
import { AskBar } from "../../shared/ask_bar.js";
import { MatchBar } from "../../shared/match_bar.js";
import { BuildBar } from "../../shared/build_bar.js";
import type { AskHeard } from "../../shared/ask_bar.js";
import { forgetAsk, noteAsk } from "./beside.js";
import { editKey } from "../../shared/edit_pictures.js";
import { editPicture } from "../../shared/make_list.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import { ReviewStage } from "../assets_review.js";
import { FRAME_SETS, GESTURES, PAGE, asNext } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import { pipelineTitle } from "../generate_tabs.js";
import { useAssetsList } from "./use_assets_list.js";
import type { AssetsList } from "./use_assets_list.js";
import { useViewer } from "./use_viewer.js";
import type { Viewer } from "./use_viewer.js";
import { useStates } from "./use_states.js";
import type { States } from "./use_states.js";
import { asRender, buildOrder, useHandoffs } from "./use_handoffs.js";
import type { AssetsWays, Handoffs } from "./use_handoffs.js";
import { useAssetsGrid } from "./use_grid.js";
import { SetsInAssets } from "./sets_in_assets.js";
import { AssetsFacets, AssetsHead } from "./assets_facets.js";
import { LaidTiles, tileOf } from "./assets_groups.js";
import type { TileContext } from "./assets_groups.js";
import { AssetMenu } from "./asset_menu.js";
import { AssetsDialogs, matchedLine } from "./assets_dialogs.js";
import { AssetsTable } from "./assets_table.js";
import { AssetsPane } from "./assets_pane.js";
import { RunAskBand } from "../../shared/run_ask.js";
import { AssetsViewer } from "./assets_viewer.js";
import { PictureEditor } from "./picture_editor.js";
import { useImport } from "./use_import.js";
import type { ImportWays } from "./use_import.js";
import { ImportParts } from "./import_parts.js";

export { STATES } from "./assets_model.js";
// A picture's moves in another place's page: a character's moves tab (stages/catalog/moves_tab.tsx).
export { CharacterMoves } from "./picture_moves.js";
export { CharacterSides } from "./picture_sides.js";
export type { SideId } from "./picture_sides_model.js";
export { usePictureHost, usePicturePage } from "./use_picture_page.js";
export type { Entry } from "./assets_model.js";

// The assets' keys (lib/keymap.js): the grid cursor's around its own.
defineKeys("assets", gridActions({
  keep: { keys: ["k", "space"], label: w("keep") },
  drop: { keys: ["d"], label: w("drop") },
  star: { keys: ["s"], label: w("star") },
  again: { keys: ["r"], label: w("again, new seed"), hint: false },
  select: { keys: ["x"], label: w("select"), hint: false },
  selectAll: { keys: ["ctrl+a"], label: w("select all shown"), hint: false },
  menu: { keys: ["contextmenu", "f10"], label: w("menu"), hint: false },
  play: { keys: ["p"], label: w("play a track") },
  remove: { keys: ["delete", "backspace"], label: w("remove") },
  details: { keys: ["enter"], label: w("details"), fixed: true },
  ...TILE_SIZE_ACTIONS,
  ...PANE_ACTIONS,
  tilesView: { keys: ["ctrl+1"], label: w("tiles view"), hint: false },
  detailsView: { keys: ["ctrl+2"], label: w("details view"), hint: false },
}));

type AssetsViewProps = AssetsWays & {
  game?: string | null;
  folder?: string | null;
  tabNames?: Record<string, string>;
  workflows?: TileContext["workflows"];
  onChanged?: (() => void) | null;
  // Opens the recipes place, for the band shown while a run waits to have its renders kept.
  onRecipes?: (() => void) | null;
  // What import takes and whether it lists the files first (settings › assets).
  importing: ImportWays;
};

type Parts = { list: AssetsList; viewer: Viewer; states: States; handoffs: Handoffs; ways: AssetsWays };

// `folder` is the open project's (its renders are the ones build, compare and edit take);
// `tabNames` names the generate tabs by id; `onChanged` hears that the counts moved (the rail's
// badge); `onBuilt`, `onCatalog` and `onToPrompts` carry a pick on to compose, the catalog and
// the prompts step (the viewer's history opens the frame set an output was built from). Files
// dropped anywhere on the place are imported (`importing`). With ?edit=<id> in the address the
// place is the edit page of that picture (picture_editor.tsx) until it goes back.
export function AssetsView(props: AssetsViewProps): JSX.Element {
  const editing = useHashParam("edit");
  return editing ? <PictureEditor id={editing} /> : <AssetsPlace {...props} />;
}

function AssetsPlace({ game, folder, tabNames = {}, workflows = [], onChanged, onBuilt, onCatalog, onToPrompts, moreTo, onOpenSet, onRecipes = null, importing: importWays }: AssetsViewProps): JSX.Element {
  const ways: AssetsWays = { onBuilt, onCatalog, onToPrompts, moreTo, onOpenSet };
  const names = { tab: (id: string) => tabNames[id] || id, pipeline: (workflow: string) => pipelineTitle(workflows, workflow) };
  const list = useAssetsList(folder, onChanged, names);
  const viewer = useViewer(list);
  const states = useStates(list, viewer);
  const handoffs = useHandoffs(list, viewer, states, ways);
  const grid = useAssetsGrid(list, viewer, states, handoffs);
  const [isCopying, setCopying] = useState(false);
  const importing = useImport(list, importWays);
  const [dragged, dropHandlers] = usePlaceDrop(importing.take);
  useAssetsStatus(list);
  const parts: Parts = { list, viewer, states, handoffs, ways };
  const numbered = handoffs.is.buildingBar ? buildOrder(list).map((item) => item.id) : null;
  const tile = tileOf({ list, states, grid, tabNames, workflows, numbered, onOpen: viewer.setOpen });
  const isOpen = viewer.open !== null && viewer.items.length > 0;
  return (
    <>
    {/* Under an open picture the place stays as it was, scroll and all, and out of reach. */}
    <div class="stage assets" inert={isOpen} {...dropHandlers}>
      <ImportParts importing={importing} dragged={dragged} game={game} onError={list.fail} />
      <AssetsHead game={game} list={list} onImport={importing.choose} onCopy={() => setCopying(true)} onKeepShown={() => states.keepAll(list.marked.shown)} />
      <RunAskBand onRecipes={onRecipes} />
      <Review list={list} states={states} srcOf={viewer.srcOf} />
      {isCopying && <CopyFromGame kind="library" onCopied={() => { list.changed(); list.pages.reload(); }}
        onClose={() => setCopying(false)} />}
      <div class="stage-body">
        {list.address.kind === FRAME_SETS
          ? <><AssetsFacets kindsOnly list={list} tabNames={tabNames} /><SetsInAssets game={game ?? null} onOpenSet={onOpenSet} onChanged={onChanged} /></>
          : <AssetsBody parts={parts} grid={grid} tile={tile} tabNames={tabNames} workflows={workflows} />}
      </div>
      {grid.menuAt && <AssetMenu at={grid.menuAt} list={list} viewer={viewer} states={states} handoffs={handoffs} onClose={grid.closeMenu} />}
    </div>
    {isOpen && <AssetsViewer list={list} viewer={viewer} states={states} handoffs={handoffs} onCatalog={ways.onCatalog} />}
    <AssetsDialogs list={list} states={states} handoffs={handoffs} ways={ways} />
    </>
  );
}

// What the status bar says of the assets: how many wait to review, and how many are selected.
function useAssetsStatus(list: AssetsList): void {
  const waiting = list.counts.states.to_review;
  const selected = list.marked.selected.size;
  usePlaceStatus([tn(waiting, "{n} to review", "{n} to review"), selected > 0 && tn(selected, "{n} selected", "{n} selected")]);
}

type ReviewProps = { list: AssetsList; states: States; srcOf: Viewer["srcOf"] };

// The review stage (U2) is in the address (?review=1), so a toast's link opens it and Back
// leaves it; the assets are read again on the way out. With ?job= it reviews one run alone
// (shared/run_review.ts): its chip, or leaving, drops the job from the address.
function Review({ list, states, srcOf }: ReviewProps): JSX.Element | null {
  const isReviewing = useHashParam("review") === "1";
  const jobs = jobsIn(useHashParam(JOB_PARAM));
  const runTitle = useRunTitle(jobs);
  if (!isReviewing) return null;
  const closeReview = () => {
    if (!dropHashParam("review")) setHashParams({ [JOB_PARAM]: null });
    list.changed();
    list.pages.reload();
  };
  const run = jobs.length ? { title: runTitle || t("this run"), onAll: () => setHashParams({ [JOB_PARAM]: null }) } : null;
  return <ReviewStage query={[list.narrowing, "state:review", jobTerm(jobs)].filter(Boolean).join(" ")} sort={list.address.sort} run={run}
    srcOf={srcOf} onState={(item, next) => states.setStateOf([item], asNext(next), { quiet: true })}
    onStar={(item) => api.assets.mark([item.id], { starred: !item.starred }).catch(list.fail)}
    onClose={closeReview} onError={list.fail} />;
}

type AssetsBodyProps = { parts: Parts; grid: ReturnType<typeof useAssetsGrid>; tile: ReturnType<typeof tileOf>; tabNames: Record<string, string>; workflows: TileContext["workflows"] };

// The rows as tiles or as the details view's table, and the next page's button.
function AssetsShown({ parts, grid, tile, tabNames, workflows }: AssetsBodyProps): JSX.Element {
  const { list, states, handoffs, viewer, ways } = parts;
  const { pages } = list;
  const more = pages.hasMore && <div class="lib-more" ref={grid.sentinelRef}>
    <span class="hint">{t("showing {n} of {total}", { n: list.all.length, total: pages.total })}</span>
    <button type="button" class="btn tonal" onClick={pages.more}>{t("show {n} more", { n: Math.min(PAGE, pages.total - list.all.length) })}</button>
  </div>;
  if (list.seeing.view === "details") {
    return <div class="assets-list" onClick={grid.clickAway}>
      <AssetsTable list={list} states={states} handoffs={handoffs} grid={grid} tabNames={tabNames} workflows={workflows}
        canBuild={!!ways.onBuilt} canCatalog={!!ways.onCatalog} onOpen={viewer.setOpen} />{more}</div>;
  }
  return <div ref={grid.gridRef} class={"assets-list " + tileClass(list.tiles)} onClick={grid.clickAway}>
    <LaidTiles list={list} states={states} handoffs={handoffs} tile={tile} tabNames={tabNames}
      canBuild={!!ways.onBuilt} canCatalog={!!ways.onCatalog} />{more}</div>;
}

// Reading, nothing made yet, or the filters and what fits them, with the details pane beside.
function AssetsBody(props: AssetsBodyProps): JSX.Element {
  const { parts, grid, tabNames, workflows } = props;
  const { list } = parts;
  const { counts, address, narrowing, pages, marked } = list;
  const totalAll = counts.states.to_review + counts.states.kept + counts.states.dropped;
  if (list.failed) return <CouldNotLoad title={t("the assets could not be read")} error={list.failed} onRetry={list.reread} />;
  if (list.facets === null || address.state === null) return <Loading>{t("reading the assets…")}</Loading>;
  if (totalAll === 0 && narrowing === "") {
    return <EmptyState icon={IconGrid} title={t("nothing made yet")}>{t("render in generate; what it makes waits here for review, and what you keep is saved")}</EmptyState>;
  }
  const bulkBar = <AssetsBulk parts={parts} />;
  const clearAll = () => { address.setQuery(""); address.setKind("all"); marked.setFilter(NO_FILTER); };
  return (
    <>
      <AssetsFacets list={list} tabNames={tabNames} />
      {pages.entries === null
        ? <Loading>{t("reading the assets…")}</Loading>
        : marked.shown.length === 0
        ? <>{bulkBar}<NoMatch onClear={clearAll}>{address.state === "to_review"
            ? t("Nothing waits for review here.") : t("Nothing here fits.")}</NoMatch></>
        : <><div class={"assets-split" + (list.seeing.isPaneOpen ? "" : " pane-folded")}>
            <AssetsShown {...props} />
            <AssetsPane list={list} tabNames={tabNames} workflows={workflows} cursor={grid.cursor} states={parts.states}
              onDetails={parts.viewer.setOpen} againOf={parts.handoffs.againOf} />
          </div>
          <KeyHints scope="assets" keys={GESTURES} dock={bulkBar} /></>}
    </>
  );
}

// What was asked stands beside its pictures (beside.ts); made while only what is kept is shown,
// it is out of sight, so a note leads there.
function askHeard(list: AssetsList): AskHeard {
  const sources = list.marked.bulk.items.map((item) => item.id);
  const { address } = list;
  const isSeen = address.state === "to_review" || address.state === "all";
  return {
    onAsked: (id, total) => noteAsk({ id, sources, total }),
    onMade: (count) => {
      if (!isSeen && count) list.showBanner.done(tn(count, "{n} edit waits to review", "{n} edits wait to review"),
        { action: { label: t("see them"), onClick: () => address.setState("to_review") } });
    },
    onGone: forgetAsk,
  };
}

type AssetsBulkProps = { parts: Parts };

// The bar that builds a frame set of the pictures selected, in their order; it goes when none is left.
function useBuilding({ list, handoffs, ways }: Parts): JSX.Element | null {
  const isOpen = !!handoffs.is.buildingBar;
  const rows = isOpen ? buildOrder(list) : [];
  useEffect(() => { if (isOpen && !rows.length) handoffs.close("buildingBar"); }, [isOpen, rows.length]);
  if (!isOpen || !rows.length || !ways.onBuilt) return null;
  const close = () => handoffs.close("buildingBar");
  return <BuildBar renders={rows.map((item) => asRender(item).id)} pictures={handoffs.subjectsOf(rows).map(editPicture)} onBack={close}
    onBuilt={(result, then) => { close(); ways.onBuilt?.(result, then); }}
    onOtherWays={() => { close(); handoffs.open("building", rows.map(asRender)); }} />;
}

// The bar while it asks: what should change on the pictures, or the second matched to the first.
// Null when it asks nothing, and once what it asked of is no longer selected.
function useAsking({ list, handoffs }: Parts): JSX.Element | null {
  const { asking, matchingTwo } = handoffs.is;
  const { items } = list.marked.bulk;
  const pictures = handoffs.subjectsOf(items);
  const canAsk = pictures.length > 0 && pictures.every((picture) => picture.isPicture);
  const two = (matchingTwo ?? []).map((id) => ({ id, at: items.findIndex((item) => item.id === id) }));
  const canMatch = items.length === 2 && two.length === 2 && two.every((one) => one.at >= 0);
  useEffect(() => { if (asking && !canAsk) handoffs.close("asking"); }, [asking, canAsk]);
  useEffect(() => { if (matchingTwo && !canMatch) handoffs.close("matchingTwo"); }, [matchingTwo, canMatch]);
  if (matchingTwo && canMatch) {
    const [measure, other] = two.map(({ id, at }) => ({ id, picture: editPicture(pictures[at]) }));
    const close = () => handoffs.close("matchingTwo");
    return <MatchBar measure={measure} other={other} onBack={close} onOtherWays={() => { close(); handoffs.open("matching", matchingTwo); }}
      onMatched={(answer) => { list.showBanner.done(matchedLine(answer)); list.changed(); list.pages.reload(); }} />;
  }
  if (!asking || !canAsk) return null;
  const asked = pictures.map(editPicture);
  return <AskBar key={editKey(asked)} pictures={asked} onBack={() => handoffs.close("asking")} heard={askHeard(list)} />;
}

// The bar's *again…* (TODO canvas 2026-12-19, 1): the details pane opens with the cursor in the
// asset's words, to render them changed or with a new seed; with no words to change, a new seed.
const againFromBar = ({ list, handoffs }: Parts) => (item: Entry): void => {
  const again = handoffs.againOf(item);
  if (!item.prompt) { again.open(); return; }
  if (!list.seeing.isPaneOpen) list.seeing.togglePane();
  setTimeout(() => { if (!focusAgainWords()) again.open(); }, 0);
};

// The selection's bar: what can be made of it, keep, export, the rarer actions, build, remove; or
// what one of them asks.
function AssetsBulk({ parts }: AssetsBulkProps): JSX.Element {
  const { list, states, handoffs, ways } = parts;
  const { marked } = list;
  const asking = useAsking(parts);
  const building = useBuilding(parts);
  if (asking) return asking;
  if (building) return building;
  const [one] = marked.bulk.items.length === 1 ? marked.bulk.items : [];
  return <MarksBulk marked={marked} onAgain={one && !handoffs.againOf(one).why ? againFromBar(parts) : undefined}
    allKept={marked.bulk.items.length > 0 && marked.bulk.items.every((i) => i.state === "kept")}
    onKeep={(chosen) => { states.setStateOf(chosen, chosen.every((i) => i.state === "kept") ? "to_review" : "kept"); }}
    onCompare={handoffs.toCompare}
    onExport={handoffs.exportAs} canContact
    onCatalog={ways.onCatalog ? handoffs.toCatalog : undefined}
    onMatch={handoffs.toMatch}
    makeOf={handoffs.subjectsOf} makeContext={handoffs.madeContext}
    onBuild={ways.onBuilt ? handoffs.toBuild : undefined}
    onDelete={states.setRemoving} />;
}
