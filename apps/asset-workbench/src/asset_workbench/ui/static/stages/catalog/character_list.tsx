// The characters tab's list (variations canvas 2026-11-17, S2): each base, its variations under it
// (indented, each with its own portrait, what it owns and its own ring) and "+ a variation…" under
// a family, then any variation whose base is gone. A row carries a dot while its form holds
// something unsaved. It stands in the catalog's frame (frame.tsx): + character is the toolbar's, and
// what the toolbar's search and role leave out is not listed; a new character is a row of its own
// at the top, chosen, while its form is open (TODO canvas 2026-12-19, ok-a1).

import type { JSX } from "preact";
import { Fragment } from "preact";
import { IconChecklist, IconPlus } from "../../ui/icons.js";
import { EmptyState, NoMatch } from "../../ui/empty.js";
import { Avatar, Ring } from "../../shared/catalog_status.js";
import { linkThumb, useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { castOrder, characterDrafts } from "./character_model.js";
import { ownText, rowOf, variationRowOf } from "./variation_model.js";
import type { CatalogData, Character, CoverageMatrix } from "./state.js";
import { t, tn, tw } from "../../lib/i18n.js";

type CharacterListProps = {
  data: CatalogData;
  matrix: CoverageMatrix;
  chosen: string;
  onChoose: (id: string) => void;
  onNewVariation: (base: Character) => void;
  isShown: (character: Character) => boolean;
  newName: string;
  onClear: () => void;
};

export function CharacterList({ data, matrix, chosen, onChoose, onNewVariation, isShown, newName, onClear }: CharacterListProps): JSX.Element {
  const { byId } = useLibrary();
  const order = castOrder(data.characters).filter(isShown);
  const isLastOfFamily = (at: number) => {
    const base = order[at].variant_of || order[at].id;
    return order[at].variant_of !== null && (order[at + 1]?.variant_of ?? null) !== base && data.characters.some((c) => c.id === base);
  };
  return (
    <div class="cat-list">
      {chosen === "new" && <div class="panel"><NewItem name={newName} /></div>}
      {order.length === 0 ? <NoneListed isAny={data.characters.length > 0} onClear={onClear} /> : <div class="panel">
        {order.map((c, at) => <Fragment key={c.id}>
          <CharacterItem data={data} matrix={matrix} character={c} byId={byId} isOn={c.id === chosen} onChoose={() => onChoose(c.id)} />
          {isLastOfFamily(at) && <NewVariationRow data={data} baseId={c.variant_of as string} onNewVariation={onNewVariation} />}
        </Fragment>)}</div>}
    </div>
  );
}

// No character at all, or none the search and role leave.
function NoneListed({ isAny, onClear }: { isAny: boolean; onClear: () => void }): JSX.Element {
  if (isAny) return <NoMatch inline title={t("no character matches")} onClear={onClear} clear={t("show all")}>{t("Change the search or the role.")}</NoMatch>;
  return <EmptyState inline icon={IconChecklist} title={t("no characters yet")}>{t("Fill in the form and add the first.")}</EmptyState>;
}

// The row a new thing stands in while its form is open, chosen: "+", its name, *not added yet*.
export function NewItem({ name }: { name: string }): JSX.Element {
  return (
    <button type="button" class="cat-item on" aria-pressed="true">
      <span class="av m" aria-hidden="true">+</span>
      <span class="grow"><b>{name}</b><span class="hint">{t("not added yet")}</span></span>
    </button>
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
  const facts = [tw(c.role), variations ? tn(variations, "{n} variation", "{n} variations") : tn(c.directions, "{n} direction", "{n} directions")];
  return [...facts, ...(template ? [template] : [])].join(" · ");
}

function CharacterItem({ data, matrix, character: c, byId, isOn, onChoose }: CharacterItemProps): JSX.Element {
  const isStarred = !!(c.portrait && c.portrait.kind === "library" && byId.get(c.portrait.ref)?.starred);
  characterDrafts.useChanges();
  const isUnsaved = characterDrafts.has(c.id);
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
