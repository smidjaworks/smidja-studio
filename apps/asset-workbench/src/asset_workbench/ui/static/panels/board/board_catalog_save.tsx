// *save to the catalog as ▾* on a board relation between two character cards (TODO canvas
// 2026-11-17, R3): the relation becomes a tie between the two characters in the catalog, of the
// kind picked, with the relation's name as its label, read "<from> is <to>'s <label>"; *just this
// label, as written* keeps it as a tie of kind `other`. The board relation stays as it is; the
// catalog's tie then shows beside it (catalog_ties.tsx). A pair already tied is refused by the
// catalog (`relation.exists`) and said.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { useBanner } from "../../ui/banner.js";
import { MenuButton } from "../../ui/menus.js";
import { RELATION_KINDS, kindWord, mutualAtFirst } from "../../shared/relation_kinds.js";
import type { RelationKind } from "../../shared/relation_kinds.js";
import { useCast } from "./character.js";
import { characterOf } from "./cast.js";
import type { Cast } from "./cast.js";
import { RELATION_MAX } from "./model.js";
import type { BoardDoc, BoardEdge, CharacterItem } from "./model.js";

const AS_WRITTEN = "as-written";

// The two characters a relation joins, when both its ends are cards of characters the catalog has.
function charactersOf(doc: BoardDoc, edge: BoardEdge, cast: Cast | null) {
  const card = (id: string) => doc.items.find((it): it is CharacterItem => it.id === id && it.kind === "character");
  const from = card(edge.from);
  const to = card(edge.to);
  const a = from && characterOf(cast, from.ref);
  const b = to && characterOf(cast, to.ref);
  return a && b && a.id !== b.id ? { from: a, to: b } : null;
}

// The menu: the kinds under "<from> is <to>'s…", then the label alone.
function itemsOf(fromName: string, toName: string, label: string) {
  const group = t("{from} is {to}'s…", { from: fromName, to: toName });
  return [
    ...RELATION_KINDS.map((kind) => ({ id: kind, label: kindWord(kind), group })),
    "divider" as const,
    { id: AS_WRITTEN, label: t("just this label, as written"), disabled: !label.trim() },
  ];
}

type CatalogSaveProps = { doc: BoardDoc; edge: BoardEdge };

export function CatalogSave({ doc, edge }: CatalogSaveProps): JSX.Element | null {
  const cast = useCast();
  const banner = useBanner();
  const ends = charactersOf(doc, edge, cast);
  if (!ends || !cast) return null;
  const save = async (picked: string) => {
    const kind: RelationKind = picked === AS_WRITTEN ? "other" : (picked as RelationKind);
    const body = { from_id: ends.from.id, to_id: ends.to.id, kind, label: (edge.label || "").slice(0, RELATION_MAX), mutual: mutualAtFirst(kind) };
    try {
      await api.catalog.relations.save(body);
      banner.done(t("kept in the catalog: {from} and {to}", { from: ends.from.name, to: ends.to.name }));
      await cast.reload();
    } catch (e) {
      banner.error(e as Error);
    }
  };
  return <MenuButton label={t("save to the catalog as")} caret title={t("keep this relation as a tie between the two characters in the catalog")}
    items={itemsOf(ends.from.name, ends.to.name, edge.label || "")} onPick={save} />;
}
