// The assets' head and filter bar: the counts and the review, then the state, kind and pipeline,
// the search with its saved searches, the sort, what a tile shows, its size and the layout.

import type { JSX } from "preact";
import { t, tc, tn, tw } from "../../lib/i18n.js";
import * as api from "../../lib/api.js";
import { firstKeyOf } from "../../lib/keymap.js";
import { setHashParams } from "../../lib/route.js";
import { SelectBox } from "../../ui/select.js";
import { Segmented, counted } from "../../ui/toggles.js";
import { Chip, ChipGroup } from "../../ui/chip.js";
import { PageHead } from "../../ui/page_head.js";
import { TileSize } from "../../shared/tilesize.js";
import { PipelinePick } from "../../shared/pipeline_pick.js";
import { ShowMenu } from "../../shared/show_menu.js";
import { CopyFromGameButton } from "../../shared/copy_from_game.js";
import { AssetsSearch, valuesOf, withValues } from "../../shared/assets_search.js";
import type { SavedSearch } from "../../shared/assets_search.js";
import { hasSweeps } from "../gallery_sweeps.js";
import { IconGrid, IconList } from "../../ui/icons.js";
import { FRAME_SETS, KINDS, LAYOUTS, SORTS, STATES, asRenders, saysOwn, shownPick } from "./assets_model.js";
import { useSetCount } from "./sets_in_assets.js";
import { columnName } from "./assets_columns.js";
import type { Facets, Layout, View } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";

// Words with the key that does the same, as it is bound now; none, the words alone.
const withKey = (words: string, action: string): string => {
  const key = firstKeyOf("assets", action);
  return key ? `${words} (${key})` : words;
};

// The review's keys as they are bound now (assets_review.tsx has the scope); a dash for one without.
const reviewKeys = () => ({ keep: firstKeyOf("review", "keep") || "–", drop: firstKeyOf("review", "drop") || "–", skip: firstKeyOf("review", "skip") || "–" });

type AssetsHeadProps = { game: string | null | undefined; list: AssetsList; onImport: () => void; onCopy: () => void; onKeepShown: () => void };

// The title, what waits and what is kept, import from disk, copy from another game, keep shown, and review.
export function AssetsHead({ game, list, onImport, onCopy, onKeepShown }: AssetsHeadProps): JSX.Element {
  const waiting = list.counts.states.to_review;
  const notKept = list.marked.shown.filter((i) => i.state !== "kept");
  return (
    <PageHead title={t("assets")} hint={t("what {game} made and keeps", { game: game || t("this game") })}
      count={tn(waiting, "{n} to review", "{n} to review") + " · " + tn(list.counts.states.kept, "{n} kept", "{n} kept")}>
      <button type="button" class="btn tonal small" title={t("pictures and sounds from disk, kept at once; or drop them anywhere here")}
        onClick={onImport}>{t("import…")}</button>
      <CopyFromGameButton onOpen={onCopy} />
      <button type="button" class="btn tonal small" disabled={notKept.length === 0}
        onClick={onKeepShown}>{t("keep shown ({n})", { n: notKept.length })}</button>
      <button type="button" class="btn filled small" disabled={waiting === 0}
        title={t("one at a time: {keep} keeps, {drop} drops, {skip} skips", reviewKeys())}
        onClick={() => setHashParams({ review: "1" }, { push: true })}>{tn(waiting, "review {n} →", "review {n} →")}</button>
    </PageHead>
  );
}

type FacetsProps = { list: AssetsList; tabNames: Record<string, string> };

const FROM_DISK = "imported";

// What came from the person's disk (import…, or a source picture held here), as a chip after the
// kinds: it writes the search's `imported:yes`. There while anything did, or while it is on.
function FromDisk({ list }: { list: AssetsList }): JSX.Element | null {
  const { address, inCounts, foundCounts } = list;
  const isOn = valuesOf(address.query, FROM_DISK).includes("yes");
  if (!isOn && !inCounts.imported) return null;
  return <Chip className="from-disk" on={isOn} count={foundCounts.imported}
    onClick={() => address.setQuery(withValues(address.query, FROM_DISK, isOn ? [] : ["yes"]))}>{t("from disk")}</Chip>;
}

// The first row: the review state with its counts, the kind, what came from disk, and the pipeline when there are several.
function FacetsPicks({ list }: FacetsProps): JSX.Element {
  const { address, counts, inCounts, foundCounts, marked } = list;
  const { state, kind, query } = address;
  const totalAll = counts.states.to_review + counts.states.kept + counts.states.dropped;
  const setCount = useSetCount(list.revision);
  // A pick takes the place of what the search itself said of it.
  const unsaid = (key: "state" | "kind") => { if (saysOwn(query, key)) address.setQuery(withValues(query, key, [])); };
  const kindCount = (id: string, { kinds }: Pick<Facets, "kinds">) => (id === "all" ? Object.values(kinds).reduce((a, b) => a + b, 0)
    : id === FRAME_SETS ? setCount : kinds[id] || 0);
  return (
    <div class="fbar-row">
      <Segmented label={t("review state")} value={state && shownPick(query, "state", state)} onChange={(chosen) => { unsaid("state"); address.setState(chosen); marked.bulk.onClear(); }}
        options={STATES.map(([id, label]) => ({ value: id, label: counted(tw(label), id === "all" ? totalAll : counts.states[id]) }))} />
      <span class="fbar-sep"></span>
      <ChipGroup className="lib-kinds" label={t("kind")} value={shownPick(query, "kind", kind)} onChange={(chosen) => { unsaid("kind"); address.setKind(chosen); }}
        options={KINDS.filter((k) => !k.ifAny || kindCount(k.id, inCounts) > 0 || kind === k.id)
          .map((k) => ({ value: k.id, label: tw(k.label), count: kindCount(k.id, foundCounts) }))} />
      <FromDisk list={list} />
      {inCounts.pipelines.length > 1 && <><span class="fbar-sep"></span>
        <PipelinePick pipelines={inCounts.pipelines} total={kindCount("all", inCounts)} value={valuesOf(query, "pipeline")}
          onChange={(picked) => address.setQuery(withValues(query, "pipeline", picked))} /></>}
    </div>
  );
}

const BY_COLUMN = "column";

// The sort: the server's newest, oldest and starred first; or, while a heading of the details view
// sorts the rows, *by* that column (picking one of the others hands the sort back to the server).
function SortPick({ list }: { list: AssetsList }): JSX.Element {
  const { address, seeing } = list;
  const by = seeing.byColumn;
  const options: [string, string][] = [...SORTS.map(([id, label]): [string, string] => [id, tw(label)]),
    ...(by ? [[BY_COLUMN, t("by {column}", { column: columnName(by.column) })] as [string, string]] : [])];
  const pick = (value: string) => { if (value === BY_COLUMN) return; seeing.setByColumn(null); address.setSort(value); };
  return <div class="lib-pick"><span>{t("sort")}</span>
    <SelectBox label={t("sort")} value={by ? BY_COLUMN : address.sort} onChange={(e) => pick(e.currentTarget.value)} options={options} /></div>;
}

// The second row: the search, the sort, what a tile shows, its size and the layout.
function FacetsSearch({ list, tabNames }: FacetsProps): JSX.Element {
  const { address, inCounts, showBanner, fail, changed, layout } = list;
  const { query } = address;
  const saveCollection = (name: string) => api.library.saveCollection(name, query.trim())
    .then((r) => { showBanner(r.replaced ? t("replaced the search “{name}”", { name: r.collection.name }) : t("saved the search “{name}”", { name: r.collection.name })); changed(); return true; })
    .catch((e) => { fail(e); return false; });
  const dropCollection = (saved: SavedSearch) => api.library.removeCollection(saved.id).then(changed).catch(fail);
  const layouts = LAYOUTS.filter(([id]) => id !== "sweep" || hasSweeps(asRenders(list.marked.shown)) || layout === "sweep");
  return (
    <div class="fbar-row">
      <AssetsSearch value={query} onChange={address.setQuery} facets={inCounts} tabNames={tabNames}
        scope={list.scope} problems={list.pages.problems} collections={list.collections} onSave={saveCollection} onRemove={dropCollection} />
      <SortPick list={list} />
      <ShowMenu place="assets" />
      <TileSize value={list.tiles} onChange={list.setTiles} />
      <Segmented<View> label={t("view")} value={list.seeing.view} onChange={list.seeing.setView} className="view-switch" options={[
        { value: "tiles", label: <IconGrid size="sm" />, name: tc("assets view", "tiles"), title: withKey(tc("assets view", "tiles"), "tilesView") },
        { value: "details", label: <IconList size="sm" />, name: t("details"), title: withKey(t("details"), "detailsView") }]} />
      <Segmented label={t("layout")} value={layout} onChange={(chosen: Layout) => list.setLayout(chosen)}
        options={layouts.map(([id, label]): Segment => [id, tw(label)])} />
    </div>
  );
}

// The filters: what is picked, and how it is searched and laid out.
// `kindsOnly`: the first row alone, over the frame sets, which bring their own search and sort.
export function AssetsFacets({ list, tabNames, kindsOnly = false }: FacetsProps & { kindsOnly?: boolean }): JSX.Element {
  return (
    <div class="fbar assets-facets" role="group" aria-label={t("assets filters")}>
      <FacetsPicks list={list} tabNames={tabNames} />
      {!kindsOnly && <FacetsSearch list={list} tabNames={tabNames} />}
    </div>
  );
}
