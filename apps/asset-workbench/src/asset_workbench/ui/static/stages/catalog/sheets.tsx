// A character's sheets: a card per anim type it requires (or has rows for), with its status and,
// per direction, the animation playing large, its frames and fps, *edit* and the slot's menu
// (sheet_slot.tsx, slot_menu.tsx; canvas AGq8XE5ZR9MD7tpmjruUWp, S2). Saving an animation on the
// sheet page links it by itself, or it is assigned by hand: "assign a sheet…" on a slot with none,
// "assign another file…" in the menu of the others.
// A variation's view (variations canvas 2026-11-17) shows its own cards as these, a type it follows
// as the base's card, faded, and one it does not need as a slim row (sheets_variation.tsx); *the
// family*, the third way to show, is every one of the family against every slot (family_grid.tsx).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { StatusTag, directionText, statusMeta } from "../../shared/catalog_status.js";
import { usePlayback } from "../../shared/anim_play.js";
import type { Clock } from "../../shared/anim_play.js";
import { useLibrary } from "./portrait.js";
import { FamilyGrid } from "./family_grid.js";
import { FollowedCard, NotNeededRow, useVariationTypes } from "./sheets_variation.js";
import type { VariationTypes } from "./sheets_variation.js";
import { cellKind, familyOf, rowOf } from "./variation_model.js";
import { SheetSlot } from "./sheet_slot.js";
import type { SheetShow } from "./sheet_slot.js";
import { useSlotMenu } from "./slot_menu.js";
import type { SlotAt, SlotWays } from "./slot_menu.js";
import type { LibraryById } from "./portrait.js";
import type { Act, AnimType, CatalogAnimation, CatalogData, CatalogDrawer, Character, CoverageMatrix, OpenSet } from "./state.js";
import { t, tx } from "../../lib/i18n.js";

type Slot = Schema<"Slot">;
type Cell = Schema<"Cell">;
// The cards playing or showing their sheets, or the family's grid.
type Show = SheetShow | "family";

type SheetCardProps = {
  character: Character;
  type: AnimType;
  cell: Cell;
  rows: Map<string, CatalogAnimation>;
  byId: LibraryById;
  show: SheetShow;
  clock: Clock;
  ways: SlotWays;
};

// The slots of a card, one under its name or, with several directions, side by side. Without
// `ways` they only show.
function CardSlots({ character, type, cell, rows, byId, show, clock, ways }: Omit<SheetCardProps, "ways"> & { ways?: SlotWays }): JSX.Element {
  const shownOf = ({ direction, animation_id: id }: Slot): SlotAt => ({
    typeId: type.id, direction, slot: id ? rows.get(id) : undefined,
    label: [character.name, type.name, directionText(direction)].filter(Boolean).join(" "),
  });
  return (
    <div class="cat-sheet-slots">
      {cell.slots.map((slot) => <SheetSlot key={slot.direction} shown={shownOf(slot)} byId={byId} show={show} clock={clock} ways={ways}
        onAssign={ways && ((at) => ways.assign({ character, animTypeId: type.id, directions: [slot.direction], at }))} />)}
    </div>
  );
}

function SheetCard(props: SheetCardProps): JSX.Element {
  const { type, cell } = props;
  return (
    <div class={"cat-sheet-card " + statusMeta(cell.status).cls}>
      <div class="cat-row"><b class="grow">{type.name}</b><StatusTag status={cell.status} /></div>
      <CardSlots {...props} />
    </div>
  );
}

type SheetsViewProps = {
  data: CatalogData;
  matrix: CoverageMatrix;
  character: Character;
  act: Act;
  open: (drawer: CatalogDrawer) => void;
  onOpenSet?: OpenSet;
  onChoose?: (id: string) => void;
};

// What the line over the cards says.
function sheetsHint(character: Character, show: Show): Children {
  if (show === "family") return t("Every one of the family against every slot: what it owns, what it plays of the base's, what nobody has yet.");
  if (character.variant_of) return t("{name}'s own sheets; where it has none, the base's plays (shown faded).", { name: character.name });
  return tx("A click plays an animation. {edit} opens its frames; a right-click, or the menu beside it, has the rest.", { edit: <b>{t("edit")}</b> }) as Children;
}

export function SheetsView({ data, matrix, character, act, open, onOpenSet, onChoose }: SheetsViewProps): JSX.Element {
  const [chosen, setShow] = useState<Show>("play");
  const ways = useSlotMenu({ data, character, act, open, onOpenSet });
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
        : <SheetCards data={data} matrix={matrix} character={character} act={act} show={show} ways={ways} />}
      {show !== "family" && <button type="button" class="cat-sheet-more" onClick={() => ways.assign({ character, animTypeId: "", directions: null })}>
        {t("+ assign to any anim type, one the template lacks too (it is added as an extra)")}</button>}
      {ways.over}
    </div>
  );
}

type SheetCardsProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; act: Act; show: SheetShow; ways: SlotWays };

// A card per type: its own, the base's it follows, and a slim row per type it does not need. Every
// picture plays on one clock.
function SheetCards({ data, matrix, character, act, show, ways }: SheetCardsProps): JSX.Element {
  const { byId } = useLibrary();
  const { clock } = usePlayback("catalog.sheets");
  const typeWays = useVariationTypes(character, act);
  const row = rowOf(matrix, character.id);
  const rows = new Map(data.animations.map((a) => [a.id, a]));
  const columns = matrix.anim_types.filter((a) => row && row.cells[a.id]);
  if (!row || columns.length === 0) return <p class="hint">{t("It requires no animation yet: give it a template under details, or assign one below.")}</p>;
  const skipped = columns.filter((a) => cellKind(row.cells[a.id]) === "not_needed");
  return (
    <>
      <div class="cat-sheet-grid">{columns.filter((a) => !skipped.includes(a)).map((a) => <TypeCard key={a.id} character={character} type={a}
        cell={row.cells[a.id]} rows={rows} byId={byId} show={show} clock={clock} ways={ways} typeWays={typeWays} />)}</div>
      {skipped.map((a) => <NotNeededRow key={a.id} type={a} ways={typeWays} />)}
    </>
  );
}

// An own type's card, or a followed one's: the base's slots, shown only.
function TypeCard({ typeWays, ...card }: SheetCardProps & { typeWays: VariationTypes }): JSX.Element {
  if (cellKind(card.cell) === "own") return <SheetCard {...card} />;
  return (
    <FollowedCard type={card.type} cell={card.cell} ways={typeWays}>
      <CardSlots {...card} ways={undefined} />
    </FollowedCard>
  );
}
