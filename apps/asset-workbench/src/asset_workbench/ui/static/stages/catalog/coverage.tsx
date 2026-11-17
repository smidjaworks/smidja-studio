// The matrix: characters down the side, animations across the top. Every row is the same height and
// every cell the same size, with its direction squares always drawn, so a one-direction boss and an
// eight-direction player line up. A cell is the lowest status among that animation's directions; a row
// ends in a ring and how much of what it requires is approved. A click opens the cell's editor.
// Her looks fold out under her (looks canvas, L4; "looks: folded / shown"): a look whose items are
// all attached follows the base in every cell; one with something drawn in has cells of its own.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { MenuButton } from "../../ui/menus.js";
import { Avatar, DirectionSquares, Ring, ROLES, StagePips, stagesOf, STATUSES, statusMeta, StatusTag } from "../../shared/catalog_status.js";
import { IconChevronDown, IconLink, IconPlus } from "../../ui/icons.js";
import { ExportCatalog } from "./gaps_export.js";
import { GameExport } from "./game_export.js";
import { linkThumb, useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { Chip } from "../../ui/chip.js";
import { EmptyState, GoTo, NoMatch } from "../../ui/empty.js";
import { PageHead } from "../../ui/page_head.js";
import type { AnimType, CatalogAnimation, CatalogContext, CatalogDrawer, Character, CoverageMatrix } from "./state.js";
import { countsText } from "./looks_model.js";
import { pref, setPref } from "../../lib/prefs.js";
import { t, tw } from "../../lib/i18n.js";

type CoverageRow = Schema<"CoverageRow">;
type LookRow = Schema<"LookRow">;
// Whether her looks are shown under her: the same in every game.
const LOOKS_PREF = "catalog.coverage.looks";
type Filters = { role: string; isMustOnly: boolean; isHidingDone: boolean };

const isShown = (row: CoverageRow, character: Character | undefined, { role, isMustOnly, isHidingDone }: Filters): boolean => {
  if (role !== "all" && character?.role !== role) return false;
  if (isHidingDone && row.total > 0 && row.done === row.total) return false;
  if (isMustOnly && !Object.values(row.cells).some((cell) => cell.slots.some((s) => s.priority === "must" && s.status !== "approved"))) return false;
  return true;
};

const directionsText = (character: Character): string =>
  (character.directions === 1 ? "1 direction" : character.directions + " directions");

type CoverageTabProps = Pick<CatalogContext, "data" | "matrix" | "open"> & { onGo: (tab: string) => void };

export function CoverageTab({ data, matrix, open, onGo }: CoverageTabProps): JSX.Element {
  const { byId } = useLibrary();
  const [role, setRole] = useState("all");
  const [isMustOnly, setMustOnly] = useState(false);
  const [isHidingDone, setHidingDone] = useState(false);
  const [looks, setLooks] = useState<string>(() => (pref<string>(LOOKS_PREF, "folded") === "shown" ? "shown" : "folded"));
  const showLooks = (value: string) => { setLooks(value); setPref(LOOKS_PREF, value); };
  // "hand-off" (a list for an artist) or "game" (sheets for the engine) while its dialog is open.
  const [exporting, setExporting] = useState<string | null>(null);
  const characters = new Map(data.characters.map((c) => [c.id, c]));
  const rows = matrix.rows.filter((row) => isShown(row, characters.get(row.character_id), { role, isMustOnly, isHidingDone }));
  if (data.characters.length === 0) {
    return (
      <div class="cat-page"><EmptyState icon={IconPlus} title={t("no characters yet")}
        action={<button type="button" class="btn filled" onClick={() => onGo("characters")}>{t("add a character")}</button>}>{t("Add the characters the game needs, say what each should have, and see which animations an artist still owes you.")}</EmptyState></div>
    );
  }
  return (
    <div class="cat-page">
      <PageHead title={t("coverage")} hint={t("which animations each character has, and which it lacks")}>
        <Segmented label={t("role")} value={role} onChange={setRole} options={[["all", t("all")], ...ROLES.map((name) => [name, tw(name)])] as [string, string][]} />
        <Chip on={isMustOnly} onClick={() => setMustOnly(!isMustOnly)}>{t("must only")}</Chip>
        <Chip on={isHidingDone} onClick={() => setHidingDone(!isHidingDone)}>{t("hide complete")}</Chip>
        {data.looks.length > 0 && <Segmented label={t("looks")} value={looks} onChange={showLooks}
          options={[["folded", t("looks: folded")], ["shown", t("shown")]]} />}
        <span class="grow"></span>
        <MenuButton className="cat-export-menu" label={<>{t("export")} <IconChevronDown size="sm" /></>}
          title={t("hand the catalog on: a list for an artist, or the sheets for the game")}
          items={[
            { id: "hand-off", label: t("hand-off markdown…"), desc: t("what is still to do, for an artist") },
            { id: "game", label: t("game assets…"), desc: t("approved sheets, into the game's folder") },
          ]}
          onPick={setExporting} />
      </PageHead>
      {matrix.anim_types.length === 0
        ? <EmptyState inline needs title={t("needs a template")} action={<GoTo href="#/catalog/characters">{t("characters")}</GoTo>}>{t("Give a character a template, or any animation, in characters.")}</EmptyState>
        : <Matrix matrix={matrix} rows={rows} characters={characters} slotRows={new Map(data.animations.map((a) => [a.id, a]))} byId={byId} open={open}
            isShowingLooks={looks === "shown"}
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
  isShowingLooks: boolean;
};

// The table, what to do when the filters hide every row, and the legend.
function Matrix({ matrix, rows, characters, slotRows, byId, open, onClear, isShowingLooks }: MatrixProps): JSX.Element {
  const columns = matrix.anim_types;
  const grid = `grid-template-columns: 250px repeat(${columns.length}, minmax(0, 1fr)) 150px; min-width: ${250 + columns.length * 112 + 190}px`;
  return (
    <>
      <div class="cat-mx-wrap"><div class="cat-mx" role="table" aria-label={t("coverage")}>
        <div class="cat-r head" role="row" style={grid}>
          <span role="columnheader">{t("character")}</span>
          {columns.map((a) => <span key={a.id} role="columnheader" title={a.category}>{a.name}</span>)}
          <span role="columnheader">{t("done")}</span>
        </div>
        {rows.map((row) => {
          const character = characters.get(row.character_id) as Character; // every row of the matrix is a character's
          return [<MatrixRow key={row.character_id} row={row} character={character} columns={columns} grid={grid} slotRows={slotRows} byId={byId} open={open} />,
            ...(isShowingLooks ? row.looks.map((look) => <LookMatrixRow key={look.look_id} look={look} character={character} columns={columns}
              grid={grid} slotRows={slotRows} open={open} />) : [])];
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
};

function MatrixRow({ row, character, columns, grid, slotRows, byId, open }: MatrixRowProps): JSX.Element {
  return (
    <div class={"cat-r" + (character.variant_of ? " variant" : "")} role="row" style={grid}>
      <div class="cat-who" role="rowheader">
        <Avatar name={character.name} src={linkThumb(character.portrait, byId, 96)} />
        <div><b>{character.name}</b>
          <small>{character.variant_of ? "variant" : character.role} · {directionsText(character)}</small></div>
      </div>
      {columns.map((a) => (row.cells[a.id]
        ? <MatrixCell key={a.id} cell={row.cells[a.id]} type={a} name={character.name} slotRows={slotRows}
            onOpen={() => open({ kind: "cell", ownerId: character.id, typeId: a.id })} />
        : <div key={a.id} class="cat-na" role="cell">-</div>))}
      <div class="cat-pct" role="cell"><Ring percent={row.percent} /><span class="mono">{row.done} / {row.total}</span></div>
    </div>
  );
}

type LookMatrixRowProps = Omit<MatrixRowProps, "row" | "byId"> & { look: LookRow };

// A look under her: an attached look's cells follow the base's; a drawn one's are its own slots.
function LookMatrixRow({ look, character, columns, grid, slotRows, open }: LookMatrixRowProps): JSX.Element {
  const name = `${character.name} · ${look.name}`;
  return (
    <div class="cat-r look" role="row" style={grid}>
      <div class="cat-who" role="rowheader"><div><b>{look.name}</b><small>{t("look")} · {countsText(look.attached, look.drawn_in)}</small></div></div>
      {columns.map((a) => {
        const cell = look.cells[a.id];
        if (!cell) return <div key={a.id} class="cat-na" role="cell">-</div>;
        if (cell.follows) return <FollowedCell key={a.id} cell={cell} />;
        return <MatrixCell key={a.id} cell={cell} type={a} name={name} slotRows={slotRows}
          onOpen={() => open({ kind: "lookAnim", ownerId: look.look_id, typeId: a.id })} />;
      })}
      <div class="cat-pct" role="cell">{look.drawn ? <><Ring percent={look.percent} /><span class="mono">{look.done} / {look.total}</span></>
        : <span class="hint">{t("follows the base")}</span>}</div>
    </div>
  );
}

// A cell an attached look follows: the base's status, nothing to draw.
function FollowedCell({ cell }: { cell: Schema<"Cell"> }): JSX.Element {
  return (
    <div role="cell"><div class="cat-cell follows" title={t("attached · follows the base")}>
      <span class="cat-follows"><IconLink size="sm" /> {t("attached · follows the base")}</span>
      <StatusTag status={cell.status} />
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
