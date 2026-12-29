// Sheets › the family (variations canvas 2026-11-17, C2): every one of a family against every slot.
// A row per base and variation (its portrait and name; a click opens it), a column for its picture,
// its gallery, each animation the base requires, its sounds and its scenes. A cell is its own (with
// its status or count), the base's (a FollowsMark; on an animation, a menu: make its own, not
// needed), not needed, or missing.

import type { JSX } from "preact";
import { MenuButton } from "../../ui/menus.js";
import { Avatar, statusMeta } from "../../shared/catalog_status.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { FollowsMark } from "../../shared/variation_parts.js";
import { useVariationTypes } from "./sheets_variation.js";
import { cellKind, familyOf, rowOf } from "./variation_model.js";
import type { Cell } from "./variation_model.js";
import type { Act, AnimType, CatalogData, Character, CoverageMatrix } from "./state.js";
import { t } from "../../lib/i18n.js";

type FamilyGridProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; act: Act; onChoose?: (id: string) => void };

export function FamilyGrid({ data, matrix, character, act, onChoose }: FamilyGridProps): JSX.Element {
  const { base, variations } = familyOf(data, character);
  const baseRow = rowOf(matrix, base.id);
  const types = matrix.anim_types.filter((a) => baseRow?.cells[a.id]);
  const grid = `grid-template-columns: 200px repeat(${types.length + 4}, minmax(96px, 1fr))`;
  return (
    <div class="fam-grid" role="table" aria-label={t("the family")}>
      <div class="fam-row head" role="row" style={grid}>
        <span role="columnheader"></span><span role="columnheader">{t("picture")}</span><span role="columnheader">{t("gallery")}</span>
        {types.map((a) => <span key={a.id} role="columnheader">{a.name}</span>)}
        <span role="columnheader">{t("sounds")}</span><span role="columnheader">{t("scenes")}</span>
      </div>
      {[base, ...variations].map((member) => <FamilyRow key={member.id} data={data} matrix={matrix} member={member} types={types} grid={grid}
        isOn={member.id === character.id} act={act} onChoose={onChoose} />)}
    </div>
  );
}

type FamilyRowProps = { data: CatalogData; matrix: CoverageMatrix; member: Character; types: AnimType[]; grid: string; isOn: boolean; act: Act; onChoose?: (id: string) => void };

function FamilyRow({ data, matrix, member, types, grid, isOn, act, onChoose }: FamilyRowProps): JSX.Element {
  const { byId } = useLibrary();
  const row = rowOf(matrix, member.id);
  const isVariation = !!member.variant_of;
  const scenes = data.scenes.filter((s) => s.character_id === member.id).length;
  const counted = (n: number) => (n ? <Own>{t("own · {n}", { n })}</Own> : isVariation ? <FollowsMark label={t("base")} /> : <Missing />);
  return (
    <div class={"fam-row" + (isOn ? " on" : "")} role="row" style={grid}>
      <span role="rowheader"><button type="button" class="fam-who" onClick={() => onChoose?.(member.id)}>
        <Avatar name={member.name} size="s" src={linkThumb(member.portrait, byId, 96)} /><b>{member.name}</b></button></span>
      <span role="cell">{member.portrait ? <Own>{t("own · set")}</Own> : isVariation ? <FollowsMark label={t("base")} /> : <Missing />}</span>
      <span role="cell">{counted(member.references.length)}</span>
      {types.map((a) => <span key={a.id} role="cell"><TypeCell member={member} type={a} cell={row?.cells[a.id]} act={act} /></span>)}
      <span role="cell">{counted(member.sounds.length)}</span>
      <span role="cell">{counted(scenes)}</span>
    </div>
  );
}

const Own = ({ children }: { children: Children }): JSX.Element => <span class="fam-own">{children}</span>;
const Missing = (): JSX.Element => <span class="st missing">{t("missing")}</span>;

type TypeCellProps = { member: Character; type: AnimType; cell: Cell | undefined; act: Act };

// One animation of one of the family: own with its status, the base's (and what it offers), not needed.
function TypeCell({ member, type, cell, act }: TypeCellProps): JSX.Element {
  const ways = useVariationTypes(member, act);
  if (!cell) return <span class="hint">-</span>;
  const kind = cellKind(cell);
  if (kind === "not_needed") return <span class="hint">{t("not needed")}</span>;
  if (kind === "own") return cell.status === "missing" ? <Missing /> : <Own>{t("own · {status}", { status: statusMeta(cell.status).label })}</Own>;
  const label = cell.status === "missing" ? t("base: missing") : t("base");
  return <MenuButton className="fam-follows" label={<FollowsMark label={label} />} title={t("{type} plays the base's", { type: type.name })}
    items={[{ id: "own", label: t("make its own") }, { id: "skip", label: t("not needed") }]}
    onPick={(id) => (id === "own" ? ways.makeOwn(type, cell) : ways.notNeeded(type))} />;
}
