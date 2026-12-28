// The catalog's data and its tab, held above both the row that shows the tabs and the page that shows
// the tab, so the two cannot disagree. Every change goes to the server and the whole catalog is read
// again, so the matrix, the gap list and the counts on the tabs always show the same numbers.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useLatest } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { pref, setPref } from "../../lib/prefs.js";
import { w } from "../../lib/i18n.js";

// What the catalog holds (GET /catalog.json) and its matrix (GET /catalog/coverage.json).
export type CatalogData = Answer<"getCatalog">;
export type CoverageMatrix = Answer<"getCatalogCoverage">;
export type Character = Schema<"Character">;
export type AnimType = Schema<"AnimType">;
export type CatalogAnimation = Schema<"Animation">;
// A cell's slots by direction ("" for a single direction).
export type SlotRows = Record<string, CatalogAnimation | undefined>;
export type CatalogLink = Schema<"Link">;
export type ItemSlot = Schema<"ItemSlot">;
export type CharacterItem = Schema<"CharacterItem">;
export type CatalogAsset = Schema<"Asset">;

// Run a change, then read everything again; a refusal is shown and resolves to undefined.
export type Act = <T>(promise: Promise<T>, message?: string | null) => Promise<T | undefined>;

// Where a frame set is opened from the catalog: its project, its name and, for the scene step,
// the sheet animation the scene rides.
export type Lineage = { project_path: string | null; set: string; base?: string | null };
export type OpenSet = (lineage: Lineage, step?: string) => void;
export type UseProject = (path: string | null) => Promise<unknown>;
export type OpenBoard = (boardId: string, itemIds: string[]) => void;
// generate… on a character's sounds: the tabs, a new one active holding the sound's prompt.
export type OpenSoundTab = (tabs: Answer<"openCharacterSoundTab">) => void;

// The drawer open over the page: a cell of the matrix (a character's or an asset's animation),
// or one background or asset (`id` null for a new one).
export type CatalogDrawer =
  | { kind: "cell" | "assetAnim"; ownerId: string; typeId: string }
  | { kind: "background"; id: string | null; areaId?: string; name?: string }
  | { kind: "asset"; id: string | null; typeId?: string };

// What a cell's drawer keeps its draft by.
export const cellKeyOf = (ownerId: string, typeId: string): string => `${ownerId}/${typeId}`;

// What every tab and drawer is given.
export type CatalogContext = {
  data: CatalogData;
  matrix: CoverageMatrix;
  act: Act;
  open: (drawer: CatalogDrawer) => void;
  onOpenSet?: OpenSet;
  onUseProject?: UseProject;
  onOpenBoard?: OpenBoard;
  onSoundTab?: OpenSoundTab;
  // make ▾ › describe it…: the variation bar, docked at the foot of the catalog (catalog.tsx).
  askVariation: (ask: VariationAsk | null) => void;
};

// A variation asked of a base in the docked bar, and who hears the one made.
export type VariationAsk = { base: Character; onMade: (id: string) => void };

// A number for a form field ("" for none), and back (null for an empty field).
export const text = (value: number | string | null | undefined): string => (value == null ? "" : String(value));
export const whole = (value: number | string | null | undefined): number | null =>
  (String(value ?? "").trim() === "" ? null : Number(value));

// A size or a count for a body: null clears it. The server takes null (catalog/models.py), where the
// schema says only number.
export const wholeField = (value: number | string | null | undefined): number => whole(value) as number;

// A shared preference: the tab shown is the same in every game.
const TAB_PREF = "catalog.tab";

// The tabs in three groups (TODO canvas 2026-12-19, approved 13): the things the game needs, the
// views over them, and the setup they draw from.
export const TAB_GROUPS: ReadonlyArray<ReadonlyArray<readonly [id: string, name: string]>> = [
  [["characters", w("characters")], ["backgrounds", w("backgrounds")], ["assets", w("assets")]],
  [["coverage", w("coverage")], ["gaps", w("gaps")], ["lineup", w("line-up")], ["relations", w("relations")]],
  [["setup", w("setup")]],
];

export const TABS: ReadonlyArray<readonly [id: string, name: string]> = TAB_GROUPS.flat();

const stored = (): string => pref(TAB_PREF, "coverage", (value) => TABS.some(([id]) => id === value));

export type CatalogState = {
  data: CatalogData | null;
  matrix: CoverageMatrix | null;
  tab: string;
  setTab: (name: string) => void;
  reload: () => Promise<void>;
  // Why the catalog could not be read when the place opened; null once it is.
  failed: unknown;
  act: Act;
};

// One read of the catalog, and the game (its folder) it is of.
type CatalogRead = Pick<CatalogState, "data" | "matrix" | "failed"> & { game: string | null };
const NOT_READ: CatalogRead = { game: null, data: null, matrix: null, failed: null };

// `enabled` is whether the catalog is the place on show; nothing is fetched while it is not. Each game
// (`game`, its folder) has its own catalog: opening another one shows nothing of the last, on the
// page or in a dialog that reads it, and reads it again.
export function useCatalog(enabled: boolean, game: string | null): CatalogState {
  const showBanner = useBanner();
  const [read, setRead] = useState<CatalogRead>(NOT_READ);
  const [tab, setTabState] = useState(stored);
  const latestGame = useLatest(game);
  // Opened again, the last read is not drawn for the moment before it is dropped: what the catalog was
  // asked to open on (a character, one of its views) would go with it.
  const wasEnabled = useRef(false);
  const isReopened = enabled && !wasEnabled.current;
  const { data, matrix, failed } = read.game === game && !isReopened ? read : NOT_READ;
  // What was read (or why not) of `asked`, dropped when another game was opened meanwhile.
  const take = (asked: string | null, next: Partial<CatalogRead>): void => {
    if (asked === latestGame.current) setRead({ ...NOT_READ, ...next, game: asked });
  };

  // A read that fails with the catalog shown is a toast; with nothing shown yet, the place says it.
  const reload = (): Promise<void> =>
    api.catalog.withCoverage()
      .then((answer) => take(game, answer))
      .catch((error) => { if (data === null) take(game, { failed: error }); else showBanner.error(error); });

  useEffect(() => {
    wasEnabled.current = enabled;
    if (!enabled) return;
    setRead(NOT_READ);
    api.catalog.withCoverage()
      .then((answer) => take(game, answer))
      .catch((error) => take(game, { failed: error }));
  }, [enabled, game]);

  const act: Act = (promise, message) =>
    promise
      .then((result) => { if (message) showBanner(message); return reload().then(() => result); })
      .catch((error) => { showBanner.error(error); return undefined; });

  const setTab = (name: string) => {
    setTabState(name);
    setPref(TAB_PREF, name, { scope: "global" });
  };

  return { data, matrix, tab, setTab, reload, failed, act };
}
