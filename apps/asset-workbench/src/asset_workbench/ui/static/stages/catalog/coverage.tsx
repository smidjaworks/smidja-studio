// The matrix: characters down the side, animations across the top. Every row is the same height and
// every cell the same size, with its direction squares always drawn, so a one-direction boss and an
// eight-direction player line up. A cell is the lowest status among that animation's directions; a row
// ends in a ring and how much of what it requires is approved. A click opens the cell's editor.
// A base's variations fold out under its row (variations canvas 2026-11-17, C3; "variations: folded
// / shown", remembered in every game, and a base's chevron for one family): a type a variation
// follows is the base's cell, dashed and faded with a FollowsMark and counted nowhere; one it does
// not need says so; its own are its cells, counted in its own ring.

import type { JSX } from "preact";
import { AreaMatrix, showArea } from "./backgrounds.js";
import { RoleFilter, matrixGrid } from "./frame.js";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { MenuButton } from "../../ui/menus.js";
import { Avatar, DirectionSquares, Ring, StagePips, stagesOf, STATUSES, statusMeta, StatusTag } from "../../shared/catalog_status.js";
import { IconChevronDown, IconChevronRight, IconPlus } from "../../ui/icons.js";
import { ExportCatalog } from "./gaps_export.js";
import { GameExport } from "../../shared/game_export/dialog.js";
import { soundSides } from "../../lib/sound_sides.js";
import { linkThumb, useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { Chip } from "../../ui/chip.js";
import { EmptyState, GoTo, NoMatch } from "../../ui/empty.js";
import type { AnimType, CatalogAnimation, CatalogContext, CatalogDrawer, Character, CoverageMatrix } from "./state.js";
import { toggled } from "../../lib/collections.js";
import { usePref } from "../../lib/prefs.js";
import { FollowsMark } from "../../shared/variation_parts.js";
import { ownText } from "./variation_model.js";
import type { CoverageRow, VariationRow } from "./variation_model.js";
import { t, tn, tw } from "../../lib/i18n.js";

// Whether a base's variations are shown under it: the same in every game.
const VARIATIONS_PREF = "catalog.coverage.variations";
type Fold = "folded" | "shown";
type Filters = { role: string; isMustOnly: boolean; isHidingDone: boolean };

const isShown = (row: CoverageRow, character: Character | undefined, { role, isMustOnly, isHidingDone }: Filters): boolean => {
  if (role !== "all" && character?.role !== role) return false;
  if (isHidingDone && row.total > 0 && row.done === row.total) return false;
  if (isMustOnly && !Object.values(row.cells).some((cell) => cell.slots.some((s) => s.priority === "must" && s.status !== "approved"))) return false;
  return true;
};

const directionsText = (character: Character): string => tn(character.directions, "{n} direction", "{n} directions");

type CoverageTabProps = Pick<CatalogContext, "data" | "matrix" | "open"> & { onGo: (tab: string) => void };

export function CoverageTab({ data, matrix, open, onGo }: CoverageTabProps): JSX.Element {
  const { byId } = useLibrary();
  const [role, setRole] = useState("all");
  const [isMustOnly, setMustOnly] = useState(false);
  const [isHidingDone, setHidingDone] = useState(false);
  const [fold, setFold] = usePref<Fold>(VARIATIONS_PREF, "folded", { valid: (value) => value === "folded" || value === "shown", scope: "global" });
  // "hand-off" (a list for an artist) or "game" (sheets for the engine) while its dialog is open.
  const [exporting, setExporting] = useState<string | null>(null);
  // Characters or backgrounds: the backgrounds' matrix is coverage's too (ok-k7).
  const [of, setOf] = useState("characters");
  const characters = new Map(data.characters.map((c) => [c.id, c]));
  const rows = matrix.rows.filter((row) => isShown(row, characters.get(row.character_id), { role, isMustOnly, isHidingDone }));
  if (data.characters.length === 0 && data.areas.length === 0) {
    return (
      <div class="cat-page"><EmptyState icon={IconPlus} title={t("no characters yet")}
        action={<button type="button" class="btn filled" onClick={() => onGo("characters")}>{t("add a character")}</button>}>{t("Add the characters the game needs, say what each should have, and see which animations an artist still owes you.")}</EmptyState></div>
    );
  }
  return (
    <div class="cat-page cat-frame">
      <div class="cat-tools">
        <Segmented label={t("coverage of")} value={of} onChange={setOf} options={[["characters", t("characters")], ["backgrounds", t("backgrounds")]]} />
        {of === "characters" && <>
        <RoleFilter value={role} onChange={setRole} />
        <Chip on={isMustOnly} onClick={() => setMustOnly(!isMustOnly)}>{t("must only")}</Chip>
        <Chip on={isHidingDone} onClick={() => setHidingDone(!isHidingDone)}>{t("hide complete")}</Chip>
        {matrix.rows.some((row) => row.variations.length) && <Segmented label={t("variations")} className="cat-fold" value={fold} onChange={setFold}
          options={[["folded", t("variations: folded")], ["shown", t("shown")]]} />}</>}
        <span class="grow"></span>
        <MenuButton className="cat-export-menu" label={<>{t("export")} <IconChevronDown size="sm" /></>}
          title={t("hand the catalog on: a list for an artist, or the sheets for the game")}
          items={[
            { id: "hand-off", label: t("hand-off…"), desc: t("what is still to do, for an artist") },
            { id: "game", label: t("game assets…"), desc: soundSides().length ? t("approved sheets and the sounds in use, into the game's folder") : t("approved sheets, into the game's folder") },
          ]}
          onPick={setExporting} />
      </div>
      {of === "backgrounds"
        ? <AreaMatrix data={data} open={open} onEdit={(areaId) => { showArea(areaId); onGo("backgrounds"); }} />
        : matrix.anim_types.length === 0
        ? <EmptyState inline needs title={t("needs a template")} action={<GoTo href="#/catalog/characters">{t("characters")}</GoTo>}>{t("Give a character a template, or any animation, in characters.")}</EmptyState>
        : <Matrix matrix={matrix} rows={rows} characters={characters} slotRows={new Map(data.animations.map((a) => [a.id, a]))} byId={byId} open={open} isShowingVariations={fold === "shown"}
            onClear={() => { setRole("all"); setMustOnly(false); setHidingDone(false); }} />}
      {exporting === "hand-off" && <ExportCatalog data={data} onClose={() => setExporting(null)} />}
      {exporting === "game" && <GameExport onClose={() => setExporting(null)} />}
    </div>
  );
}

type MatrixProps = {
  matrix: CoverageMatrix;
  rows: CoverageRow[];
  characters: Map<string, Character>;
  slotRows: Map<string, CatalogAnimation>;
  byId: LibraryById;
  open: (drawer: CatalogDrawer) => void;
  onClear: () => void;
  isShowingVariations: boolean;
};

// The families folded the other way from the switch, by their chevron (not remembered).
function useFamilyFolds(isShowingVariations: boolean) {
  const [flipped, setFlipped] = useState<ReadonlySet<string>>(new Set());
  const flip = (id: string) => setFlipped((now) => toggled(now, id));
  return (row: CoverageRow): FamilyFold | null =>
    (row.variations.length ? { isOpen: isShowingVariations !== flipped.has(row.character_id), onFlip: () => flip(row.character_id) } : null);
}

type FamilyFold = { isOpen: boolean; onFlip: () => void };

// The table, what to do when the filters hide every row, and the legend.
function Matrix({ matrix, rows, characters, slotRows, byId, open, onClear, isShowingVariations }: MatrixProps): JSX.Element {
  const columns = matrix.anim_types;
  const foldOf = useFamilyFolds(isShowingVariations);
  const grid = matrixGrid(250, columns.length);
  return (
    <>
      <div class="cat-mx-wrap"><div class="cat-mx" role="table" aria-label={t("coverage")}>
        <div class="cat-r head" role="row" style={grid}>
          <span role="columnheader">{t("character")}</span>
          {columns.map((a) => <span key={a.id} role="columnheader" title={tw(a.category)}>{a.name}</span>)}
          <span role="columnheader">{t("done")}</span>
        </div>
        {rows.map((row) => {
          const character = characters.get(row.character_id) as Character; // every row of the matrix is a character's
          const fold = foldOf(row);
          return [<MatrixRow key={row.character_id} row={row} character={character} columns={columns} grid={grid} slotRows={slotRows} byId={byId} open={open} fold={fold} />,
            ...(fold?.isOpen ? row.variations : []).map((variation) => <VariationMatrixRow key={variation.character_id} variation={variation}
              columns={columns} grid={grid} slotRows={slotRows} byId={byId} open={open} />)];
        })}
      </div></div>
      {rows.length === 0 && <NoMatch inline title={t("no character matches these filters")}
        clear={t("clear filters, show all {n}", { n: matrix.rows.length })}
        onClear={onClear}>{t("The role and the switches above hide every row.")}</NoMatch>}
      <div class="cat-legend">
        {STATUSES.map((s) => <StatusTag key={s.id} status={s.id} />)}
        <span class="grow"></span>
        <span class="hint">{t("a cell shows the lowest status among its directions; a square is one direction; the five marks are the stages of its linked frame set (frames, picked, cutout, sheet, animation)")}</span>
      </div>
    </>
  );
}

type MatrixRowProps = {
  row: CoverageRow;
  character: Character;
  columns: AnimType[];
  grid: string;
  slotRows: Map<string, CatalogAnimation>;
  byId: LibraryById;
  open: (drawer: CatalogDrawer) => void;
  fold: FamilyFold | null;
};

// A base's name, with the chevron that folds its variations out.
function RowName({ character, fold }: Pick<MatrixRowProps, "character" | "fold">): JSX.Element {
  if (!fold) return <b>{character.name}</b>;
  const Chevron = fold.isOpen ? IconChevronDown : IconChevronRight;
  return <button type="button" class="cat-fold-btn" aria-expanded={fold.isOpen} onClick={fold.onFlip}
    title={fold.isOpen ? t("fold its variations") : t("show its variations")}><Chevron size="xs" /> <b>{character.name}</b></button>;
}

function MatrixRow({ row, character, columns, grid, slotRows, byId, open, fold }: MatrixRowProps): JSX.Element {
  const facts = row.variations.length ? tn(row.variations.length, "{n} variation", "{n} variations") : directionsText(character);
  return (
    <div class="cat-r" role="row" style={grid}>
      <div class="cat-who" role="rowheader">
        <Avatar name={character.name} src={linkThumb(character.portrait, byId, 96)} />
        <div><RowName character={character} fold={fold} /><small>{tw(character.role)} · {facts}</small></div>
      </div>
      {columns.map((a) => (row.cells[a.id]
        ? <MatrixCell key={a.id} cell={row.cells[a.id]} type={a} name={character.name} slotRows={slotRows}
            onOpen={() => open({ kind: "cell", ownerId: character.id, typeId: a.id })} />
        : <div key={a.id} class="cat-na" role="cell">-</div>))}
      <div class="cat-pct" role="cell"><Ring percent={row.percent} /><span class="mono">{row.done} / {row.total}</span></div>
    </div>
  );
}

type VariationMatrixRowProps = Omit<MatrixRowProps, "row" | "character" | "fold"> & { variation: VariationRow };

// A variation under its base: its own cells, the base's where it follows, "not needed" where it needs none.
function VariationMatrixRow({ variation, columns, grid, slotRows, byId, open }: VariationMatrixRowProps): JSX.Element {
  return (
    <div class="cat-r variant" role="row" style={grid}>
      <div class="cat-who" role="rowheader">
        <Avatar name={variation.name} src={linkThumb(variation.portrait, byId, 96)} />
        <div><b>{variation.name}</b><small>{ownText(variation)}</small></div></div>
      {columns.map((a) => {
        const cell = variation.cells[a.id];
        if (!cell) return <div key={a.id} class="cat-na" role="cell">-</div>;
        if (cell.not_needed) return <div key={a.id} role="cell"><div class="cat-cell skipped"><span class="hint">{t("not needed")}</span></div></div>;
        if (cell.follows) return <FollowedCell key={a.id} cell={cell} name={`${variation.full_name} · ${a.name}`} />;
        return <MatrixCell key={a.id} cell={cell} type={a} name={variation.full_name} slotRows={slotRows}
          onOpen={() => open({ kind: "cell", ownerId: variation.character_id, typeId: a.id })} />;
      })}
      <div class="cat-pct" role="cell"><Ring percent={variation.percent} /><span class="mono">{variation.done} / {variation.total}</span></div>
    </div>
  );
}

// A cell a variation follows: the base's, faded and dashed; it opens nothing and counts nowhere.
function FollowedCell({ cell, name }: { cell: Schema<"Cell">; name: string }): JSX.Element {
  return (
    <div role="cell"><div class="cat-cell follows" title={t("{name}: the base's", { name })}>
      <FollowsMark />
      <span class="cat-cell-foot"><DirectionSquares slots={cell.slots} /></span>
    </div></div>
  );
}

type MatrixCellProps = {
  cell: Schema<"Cell">;
  type: AnimType;
  name: string;
  slotRows: Map<string, CatalogAnimation>;
  onOpen: () => void;
};

function MatrixCell({ cell, type, name, slotRows, onOpen }: MatrixCellProps): JSX.Element {
  // A slot as the matrix has it is the row without its stages: they come from the catalog read.
  const stages = stagesOf(cell.slots.map((slot) => (slot.animation_id && slotRows.get(slot.animation_id)) || slot));
  const isMust = cell.slots.some((s) => s.priority === "must" && s.status === "missing");
  const extra = cell.extra ? " " + t("(not required)") : "";
  return (
    <div role="cell"><button type="button"
      class={"cat-cell " + statusMeta(cell.status).cls + (isMust && cell.status === "missing" ? " must" : "") + (cell.extra ? " extra" : "")}
      title={`${name} · ${type.name}${extra}`}
      aria-label={`${name} ${type.name}: ${statusMeta(cell.status).label}, ` + t("{n} of {count} approved", { n: cell.done, count: cell.total }) + (cell.extra ? ", " + t("not required") : "")}
      onClick={onOpen}>
      <StatusTag status={cell.status} />
      <span class="cat-cell-foot"><DirectionSquares slots={cell.slots} />{cell.extra && <span class="hint">{t("extra")}</span>}
        <StagePips stages={stages} /></span>
    </button></div>
  );
}
