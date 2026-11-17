// The characters tab's list (variations canvas 2026-11-17, S2): each base, its variations under it
// (indented, each with its own portrait, what it owns and its own ring) and "+ a variation…" under
// a family, then any variation whose base is gone; + character on the head. A row carries a dot
// while its form holds something unsaved.

import type { JSX } from "preact";
import { Fragment } from "preact";
import { IconChecklist, IconPlus } from "../../ui/icons.js";
import { EmptyState } from "../../ui/empty.js";
import { Avatar, Ring } from "../../shared/catalog_status.js";
import { linkThumb, useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { castOrder, hasUnsaved } from "./character_model.js";
import { ownText, rowOf, variationRowOf } from "./variation_model.js";
import type { CatalogData, Character, CoverageMatrix } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type CharacterListProps = {
  data: CatalogData;
  matrix: CoverageMatrix;
  chosen: string;
  onChoose: (id: string) => void;
  onNewVariation: (base: Character) => void;
};

export function CharacterList({ data, matrix, chosen, onChoose, onNewVariation }: CharacterListProps): JSX.Element {
  const { byId } = useLibrary();
  const order = castOrder(data.characters);
  const isLastOfFamily = (at: number) => {
    const base = order[at].variant_of || order[at].id;
    return order[at].variant_of !== null && (order[at + 1]?.variant_of ?? null) !== base && data.characters.some((c) => c.id === base);
  };
  return (
    <div class="cat-list">
      <div class="cat-row"><h2>{t("characters")}</h2><span class="grow"></span>
        <button type="button" class="btn tonal" onClick={() => onChoose("new")}><IconPlus size="md" /> {t("character")}</button></div>
      {order.length === 0 ? <EmptyState inline icon={IconChecklist} title={t("no characters yet")}>{t("Fill in the form and add the first.")}</EmptyState> : <div class="panel">
        {order.map((c, at) => <Fragment key={c.id}>
          <CharacterItem data={data} matrix={matrix} character={c} byId={byId} isOn={c.id === chosen} onChoose={() => onChoose(c.id)} />
          {isLastOfFamily(at) && <NewVariationRow data={data} baseId={c.variant_of as string} onNewVariation={onNewVariation} />}
        </Fragment>)}</div>}
    </div>
  );
}

type NewVariationRowProps = { data: CatalogData; baseId: string; onNewVariation: (base: Character) => void };

// "+ a variation…" under a family's last variation.
function NewVariationRow({ data, baseId, onNewVariation }: NewVariationRowProps): JSX.Element | null {
  const base = data.characters.find((c) => c.id === baseId);
  if (!base) return null;
  return <div class="cat-item-more"><button type="button" class="btn text small" onClick={() => onNewVariation(base)}><IconPlus size="sm" /> {t("a variation…")}</button></div>;
}

type CharacterItemProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; byId: LibraryById; isOn: boolean; onChoose: () => void };

// The line under a name: a variation's own and followed types; a base's role, its variations or
// directions, and its template.
function itemHint(data: CatalogData, matrix: CoverageMatrix, c: Character): string {
  if (c.variant_of) return ownText(variationRowOf(matrix, c.id));
  const variations = data.characters.filter((v) => v.variant_of === c.id).length;
  const template = c.template_id ? data.templates.find((one) => one.id === c.template_id)?.name : "";
  const facts = [c.role, variations ? tn(variations, "{n} variation", "{n} variations") : tn(c.directions, "{n} direction", "{n} directions")];
  return [...facts, ...(template ? [template] : [])].join(" · ");
}

function CharacterItem({ data, matrix, character: c, byId, isOn, onChoose }: CharacterItemProps): JSX.Element {
  const isStarred = !!(c.portrait && c.portrait.kind === "library" && byId.get(c.portrait.ref)?.starred);
  const isUnsaved = hasUnsaved(c.id);
  return (
    <button type="button" class={"cat-item" + (isOn ? " on" : "") + (c.variant_of ? " variant" : "")}
      aria-pressed={isOn} onClick={onChoose}>
      <Avatar name={c.name} size={c.variant_of ? "s" : "m"} src={linkThumb(c.portrait, byId, 96)} starred={isStarred} />
      <span class="grow"><b>{c.name}{isUnsaved && <span class="tabstrip-dot" title={t("unsaved changes")} aria-label={t("unsaved changes")}></span>}</b>
        <span class="hint">{itemHint(data, matrix, c)}</span></span>
      <Ring percent={rowOf(matrix, c.id)?.percent ?? 0} />
    </button>
  );
}
