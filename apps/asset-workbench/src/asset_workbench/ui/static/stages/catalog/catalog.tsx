// The catalog's page: whichever tab is on show, and the drawer being edited. The data and the tab are
// held by `useCatalog` (state.ts) in the app, because the row above the page shows the tabs and their
// counts; this is only the body under that row.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { AssetsTab } from "./assets.js";
import { BackgroundsTab } from "./backgrounds.js";
import { CellDrawer } from "./cell_drawer.js";
import { CharactersTab } from "./characters.js";
import { CoverageTab } from "./coverage.js";
import { GapsTab } from "./gaps.js";
import { ItemDrawer } from "./item_drawer.js";
import { useWasOpen } from "../../ui/drawer.js";
import { LineupTab } from "./lineup.js";
import { RelationsTab } from "./relations.js";
import { SetupTab } from "./setup.js";
import { VariationDock } from "./variation_bar.js";
import { CouldNotLoad, Loading } from "../../ui/empty.js";
import type { CatalogContext, CatalogDrawer, CatalogState, OpenBoard, OpenSet, OpenSoundTab, UseProject, VariationAsk } from "./state.js";
import { t } from "../../lib/i18n.js";

// Set where an asset or a background was just made, so the catalog opens on its drawer.
let wanted: CatalogDrawer | null = null;
export const showItem = (drawer: CatalogDrawer): void => { wanted = drawer; };

type CatalogViewProps = { catalog: CatalogState; onOpenSet?: OpenSet; onUseProject?: UseProject; onOpenBoard?: OpenBoard; onSoundTab?: OpenSoundTab };

export function CatalogView({ catalog, onOpenSet, onUseProject, onOpenBoard, onSoundTab }: CatalogViewProps): JSX.Element {
  const [drawer, setDrawer] = useState<CatalogDrawer | null>(() => { const first = wanted; wanted = null; return first; });
  const [asking, setAsking] = useState<VariationAsk | null>(null);
  const { data, matrix, tab, setTab, act, reload } = catalog;
  if (catalog.failed && (data === null || matrix === null)) return <CouldNotLoad title={t("the catalog could not be read")} error={catalog.failed} onRetry={reload} />;
  if (data === null || matrix === null) return <Loading>{t("reading the catalog…")}</Loading>;

  const go = (name: string) => { setTab(name); setDrawer(null); setAsking(null); };
  const ctx: CatalogContext = { data, matrix, act, open: setDrawer, reload, onOpenSet, onUseProject, onOpenBoard, onSoundTab, askVariation: setAsking };
  const close = () => setDrawer(null);
  const still = useWasOpen(!!drawer);

  return (
    <div class="cat-view">
      <div class="cat-body">
        {tab === "coverage" && <CoverageTab {...ctx} onGo={go} />}
        {tab === "characters" && <CharactersTab {...ctx} onGo={go} />}
        {tab === "lineup" && <LineupTab {...ctx} />}
        {tab === "relations" && <RelationsTab {...ctx} onGo={go} />}
        {tab === "backgrounds" && <BackgroundsTab {...ctx} />}
        {tab === "assets" && <AssetsTab {...ctx} />}
        {tab === "gaps" && <GapsTab {...ctx} />}
        {tab === "setup" && <SetupTab {...ctx} />}
      </div>
      {asking && tab === "characters" && <VariationDock ask={asking} act={act} onClose={() => setAsking(null)} />}
      {drawer && drawerView(drawer, ctx, close, still)}
    </div>
  );
}

type CellOpen = Extract<CatalogDrawer, { ownerId: string }>;
const isCell = (drawer: CatalogDrawer): drawer is CellOpen => drawer.kind === "cell" || drawer.kind === "assetAnim";

// The drawer open over the page: a cell's (a character's or an asset's animation), or an item's.
// One taking over from a drawer already open (another tile picked) is drawn in place, `still`.
function drawerView(drawer: CatalogDrawer, ctx: CatalogContext, close: () => void, still: boolean): JSX.Element {
  if (isCell(drawer)) {
    return <CellDrawer key={drawer.kind + drawer.ownerId + drawer.typeId} {...ctx} drawer={drawer} still={still} onClose={close} />;
  }
  return <ItemDrawer key={drawer.kind + (drawer.id || "new")} {...ctx} drawer={drawer} still={still} onClose={close} />;
}
