// A character's sheets: one card per anim type it requires (or has rows for), one line per
// direction, each showing the animation playing and what it points at: a sheet and which of its
// animations (`fox-run.png › idle`). Saving that animation on the sheet page links it by itself, or
// it is assigned by hand; a line with none offers "assign animation…", which opens the same dialog
// as a library tile. A slot from before sheets named animations shows its animation file.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Segmented } from "../../ui/toggles.js";
import { StatusTag, directionLabel, statusMeta } from "../../shared/catalog_status.js";
import { useAssign } from "../../shared/assign_dialog.js";
import { useLibrary } from "./portrait.js";
import type { LibraryById, LibraryEntry } from "./portrait.js";
import * as api from "../../lib/api.js";
import { folderName } from "../../lib/format.js";
import type { Act, AnimType, CatalogAnimation, CatalogData, Character, CoverageMatrix } from "./state.js";
import { t } from "../../lib/i18n.js";

type Slot = Schema<"Slot">;
type Cell = Schema<"Cell">;
// "play" shows each line's animation first, "sheet" its sheet.
type Show = "play" | "sheet";

type FileLineProps = {
  slot: Slot;
  row: CatalogAnimation | undefined;
  byId: LibraryById;
  show: Show;
  onAssign: (direction: string) => void;
};

function FileLine({ slot, row, byId, show, onAssign }: FileLineProps): JSX.Element {
  const direction = directionLabel(slot.direction) || t("single direction");
  const anim = row?.anim_ref && row.anim_ok !== false ? byId.get(row.anim_ref) : undefined;
  const sheet = row?.sheet_ref && row.sheet_ok !== false ? byId.get(row.sheet_ref) : undefined;
  const pic = show === "sheet" ? sheet || anim : anim || sheet;
  if (!row || !pic) {
    const isBroken = (row?.anim_ref && row.anim_ok === false) || (row?.sheet_ref && row.sheet_ok === false);
    return (
      <EmptySlot small className="cat-sheet-line" icon={IconFilm}
        action={<button type="button" class="btn tonal small" onClick={() => onAssign(slot.direction)}>{t("assign animation…")}</button>}>{direction}
        · {isBroken ? t("its file is gone") : t("no sheet yet")}</EmptySlot>
    );
  }
  const facts = [direction, row.frames && `${row.frames} frames`, row.fps && `${row.fps} fps`].filter(Boolean).join(" · ");
  return (
    <div class="cat-sheet-line">
      <span class="cat-sheet-pic checker"><img class="px" src={api.library.imageUrl(pic.id)} alt={`${direction}, ${pic.kind}`} /></span>
      <SheetFacts facts={facts} row={row} sheet={sheet} anim={anim} />
      <button type="button" class="btn text small" onClick={() => onAssign(slot.direction)}
        title={t("assign another animation to this direction")}>{t("change")}</button>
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
  onAssign: (direction: string) => void;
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

type SheetsViewProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; act: Act };

export function SheetsView({ data, matrix, character, act }: SheetsViewProps): JSX.Element {
  const { byId } = useLibrary();
  const [show, setShow] = useState<Show>("play");
  const { dialog, assign } = useAssign(act);
  const row = matrix.rows.find((r) => r.character_id === character.id);
  const rows = new Map(data.animations.map((a) => [a.id, a]));
  const columns = matrix.anim_types.filter((a) => row && row.cells[a.id]);
  return (
    <div class="cat-section cat-sheets">
      <div class="cat-row">
        <span class="hint grow">{t("Each slot points at one animation of a sheet. Saving that animation on the sheet page links it by itself; or assign one by hand.")}</span>
        <Segmented label={t("show")} value={show} onChange={setShow} options={[["play", "play"], ["sheet", "sheet"]]} />
      </div>
      {!row || columns.length === 0
        ? <p class="hint">{t("It requires no animation yet: give it a template under details, or assign one below.")}</p>
        : <div class="cat-sheet-grid">{columns.map((a) => <SheetCard key={a.id} type={a} cell={row.cells[a.id]} rows={rows} byId={byId} show={show}
            onAssign={(direction) => assign({ character, animTypeId: a.id, directions: [direction] })} />)}</div>}
      <button type="button" class="cat-sheet-more" onClick={() => assign({ character, animTypeId: "", directions: null })}>
        {t("+ assign to any anim type, one the template lacks too (it is added as an extra)")}</button>
      {dialog}
    </div>
  );
}
