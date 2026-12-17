// A character's sheets: one card per anim type it requires (or has rows for), one line per
// direction, each showing the animation playing and what it points at: a sheet and which of its
// animations (`fox-run.png › idle`). Saving that animation on the sheet page links it by itself, or
// it is assigned by hand: "assign animation…" on a line with none, "change" on the others, each a
// menu of the newest sheets' animations (shared/assign_menu.tsx). A slot from before sheets named animations shows its animation file.
// A variation's view (variations canvas 2026-11-17) shows its own cards as these, a type it follows
// as the base's card, faded, and one it does not need as a slim row (sheets_variation.tsx); *the
// family*, the third way to show, is every one of the family against every slot (family_grid.tsx).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Segmented } from "../../ui/toggles.js";
import { StatusTag, directionText, statusMeta } from "../../shared/catalog_status.js";
import { underButton, useAssign } from "../../shared/assign_dialog.js";
import type { Point } from "../../shared/assign_dialog.js";
import { useLibrary } from "./portrait.js";
import { FamilyGrid } from "./family_grid.js";
import { FollowedCard, NotNeededRow, useVariationTypes } from "./sheets_variation.js";
import type { VariationTypes } from "./sheets_variation.js";
import { cellKind, familyOf, rowOf } from "./variation_model.js";
import type { LibraryById, LibraryEntry } from "./portrait.js";
import * as api from "../../lib/api.js";
import { folderName } from "../../lib/format.js";
import type { Act, AnimType, CatalogAnimation, CatalogData, Character, CoverageMatrix } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type Slot = Schema<"Slot">;
type Cell = Schema<"Cell">;
// "play" shows each line's animation first, "sheet" its sheet, "family" the family's grid.
type Show = "play" | "sheet" | "family";

type FileLineProps = {
  slot: Slot;
  row: CatalogAnimation | undefined;
  byId: LibraryById;
  show: Show;
  onAssign?: (direction: string, at: Point) => void;
};

// One direction's line; without `onAssign` (the base's line on a followed card) it only shows.
function FileLine({ slot, row, byId, show, onAssign }: FileLineProps): JSX.Element {
  const direction = directionText(slot.direction) || t("single direction");
  const anim = row?.anim_ref && row.anim_ok !== false ? byId.get(row.anim_ref) : undefined;
  const sheet = row?.sheet_ref && row.sheet_ok !== false ? byId.get(row.sheet_ref) : undefined;
  const pic = show === "sheet" ? sheet || anim : anim || sheet;
  if (!row || !pic) {
    const isBroken = (row?.anim_ref && row.anim_ok === false) || (row?.sheet_ref && row.sheet_ok === false);
    return (
      <EmptySlot small className="cat-sheet-line" icon={IconFilm}
        action={onAssign && <button type="button" class="btn tonal small" aria-haspopup="menu" onClick={(event) => onAssign(slot.direction, underButton(event))}>{t("assign animation…")}</button>}>{direction}
        · {isBroken ? t("its file is gone") : t("no sheet yet")}</EmptySlot>
    );
  }
  const facts = [direction, row.frames && tn(row.frames, "{n} frame", "{n} frames"), row.fps && `${row.fps} fps`].filter(Boolean).join(" · ");
  return (
    <div class="cat-sheet-line">
      <span class="cat-sheet-pic checker"><img class="px" src={api.library.imageUrl(pic.id)} alt={`${direction}, ${pic.kind}`} /></span>
      <SheetFacts facts={facts} row={row} sheet={sheet} anim={anim} />
      {onAssign && <button type="button" class="btn text small" aria-haspopup="menu" onClick={(event) => onAssign(slot.direction, underButton(event))}
        title={t("assign another animation to this direction")}>{t("change")}</button>}
    </div>
  );
}

type SheetFactsProps = { facts: string; row: CatalogAnimation; sheet: LibraryEntry | undefined; anim: LibraryEntry | undefined };

// What a line points at: the sheet and its animation's name, or the files, and what is wrong.
function SheetFacts({ facts, row, sheet, anim }: SheetFactsProps): JSX.Element {
  const isNamed = !!(sheet && row.anim_name);
  const isGone = isNamed && row.anim_name_ok === false;
  return (
    <span class="cat-sheet-facts">
      <span class="hint">{facts}</span>
      <span class="cat-sheet-files">{isNamed && sheet
        ? <><span class="cat-sheet-name">{folderName(sheet.file)}</span> <span class="cat-sheet-anim">› {row.anim_name}</span></>
        : [sheet, anim].filter((entry): entry is LibraryEntry => !!entry).map((entry) => folderName(entry.file)).join(" · ")}</span>
      {isGone && <span class="badge warn">{t("{name} is gone from the sheet", { name: row.anim_name })}</span>}
      {!isNamed && !anim && <span class="badge warn">{t("no animation")}</span>}{!sheet && <span class="badge">{t("no sheet")}</span>}
    </span>
  );
}

type SheetCardProps = {
  type: AnimType;
  cell: Cell;
  rows: Map<string, CatalogAnimation>;
  byId: LibraryById;
  show: Show;
  onAssign: (direction: string, at: Point) => void;
};

function SheetCard({ type, cell, rows, byId, show, onAssign }: SheetCardProps): JSX.Element {
  const meta = statusMeta(cell.status);
  return (
    <div class={"cat-sheet-card " + meta.cls}>
      <div class="cat-row"><b class="grow">{type.name}</b><StatusTag status={cell.status} /></div>
      {cell.slots.map((slot) => <FileLine key={slot.direction} slot={slot} row={slot.animation_id ? rows.get(slot.animation_id) : undefined}
        byId={byId} show={show} onAssign={onAssign} />)}
    </div>
  );
}

type SheetsViewProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; act: Act; onChoose?: (id: string) => void };

// What the line over the cards says.
function sheetsHint(character: Character, show: Show): string {
  if (show === "family") return t("Every one of the family against every slot: what it owns, what it plays of the base's, what nobody has yet.");
  if (character.variant_of) return t("{name}'s own sheets; where it has none, the base's plays (shown faded).", { name: character.name });
  return t("Each slot points at one animation of a sheet. Saving that animation on the sheet page links it by itself; or assign one by hand.");
}

export function SheetsView({ data, matrix, character, act, onChoose }: SheetsViewProps): JSX.Element {
  const [chosen, setShow] = useState<Show>("play");
  const { dialog, assign } = useAssign(act);
  const hasFamily = !!character.variant_of || familyOf(data, character).variations.length > 0;
  const show = chosen === "family" && !hasFamily ? "play" : chosen;
  const options: Segment[] = [["play", t("play")], ["sheet", t("sheet")], ...(hasFamily ? [["family", t("the family")] as Segment] : [])];
  return (
    <div class="cat-section cat-sheets">
      <div class="cat-row">
        <span class="hint grow">{sheetsHint(character, show)}</span>
        <Segmented label={t("show")} value={show} onChange={setShow} options={options} />
      </div>
      {show === "family"
        ? <FamilyGrid data={data} matrix={matrix} character={character} act={act} onChoose={onChoose} />
        : <SheetCards data={data} matrix={matrix} character={character} act={act} show={show} assign={assign} />}
      {show !== "family" && <button type="button" class="cat-sheet-more" onClick={() => assign({ character, animTypeId: "", directions: null })}>
        {t("+ assign to any anim type, one the template lacks too (it is added as an extra)")}</button>}
      {dialog}
    </div>
  );
}

type Assign = ReturnType<typeof useAssign>["assign"];
type SheetCardsProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; act: Act; show: Show; assign: Assign };

// A card per type: its own, the base's it follows, and a slim row per type it does not need.
function SheetCards({ data, matrix, character, act, show, assign }: SheetCardsProps): JSX.Element {
  const { byId } = useLibrary();
  const ways = useVariationTypes(character, act);
  const row = rowOf(matrix, character.id);
  const rows = new Map(data.animations.map((a) => [a.id, a]));
  const columns = matrix.anim_types.filter((a) => row && row.cells[a.id]);
  if (!row || columns.length === 0) return <p class="hint">{t("It requires no animation yet: give it a template under details, or assign one below.")}</p>;
  const skipped = columns.filter((a) => cellKind(row.cells[a.id]) === "not_needed");
  return (
    <>
      <div class="cat-sheet-grid">{columns.filter((a) => !skipped.includes(a)).map((a) => <TypeCard key={a.id} type={a} cell={row.cells[a.id]} rows={rows}
        byId={byId} show={show} ways={ways} onAssign={(direction, at) => assign({ character, animTypeId: a.id, directions: [direction], at })} />)}</div>
      {skipped.map((a) => <NotNeededRow key={a.id} type={a} ways={ways} />)}
    </>
  );
}

type TypeCardProps = Omit<SheetCardProps, "onAssign"> & { ways: VariationTypes; onAssign: (direction: string, at: Point) => void };

// An own type's card, or a followed one's: the base's lines, shown only.
function TypeCard({ type, cell, rows, byId, show, ways, onAssign }: TypeCardProps): JSX.Element {
  if (cellKind(cell) === "own") return <SheetCard type={type} cell={cell} rows={rows} byId={byId} show={show} onAssign={onAssign} />;
  return (
    <FollowedCard type={type} cell={cell} ways={ways}>
      {cell.slots.map((slot) => <FileLine key={slot.direction} slot={slot} row={slot.animation_id ? rows.get(slot.animation_id) : undefined} byId={byId} show={show} />)}
    </FollowedCard>
  );
}
