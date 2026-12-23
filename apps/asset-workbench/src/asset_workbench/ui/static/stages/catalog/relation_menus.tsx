// The relations map's right-click menus and the kind picker at a drop (TODO canvas 2026-11-20,
// R1 + R2), each the page's ContextMenu: at a drop the kinds, each with its line, then *with a
// label and a note…*; a tie's *kind ›*, *reverse*, *both ways*, *label and note…*, *remove…*; a
// card's *open*, *relate to…* and *take off the map* (the selection's, when it is in one). A kind
// picked at the drop saves the tie one way and opens it in the editor beside the map.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { ContextMenu } from "../../ui/menus.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { RELATION_KINDS, kindWord, tieClass } from "../../shared/relation_kinds.js";
import type { CharacterRelation, RelationKind } from "../../shared/relation_kinds.js";
import { nameOf, reversed, tieTitle, tieWhat } from "./relation_model.js";
import type { RelationsMap, RelationsMenu } from "./relation_map.js";
import type { Act, CatalogData } from "./state.js";

// A kind's line, as the map draws it, small: a menu row's icon.
const KindLine = ({ kind }: { kind: RelationKind }): JSX.Element =>
  <svg class="rel-kind-line" width="22" height="8" aria-hidden="true"><line class={tieClass({ kind })} x1="1" y1="4" x2="21" y2="4" /></svg>;

const kindItems = (on: RelationKind | null): MenuItem[] =>
  RELATION_KINDS.map((kind) => ({ id: "kind:" + kind, label: kindWord(kind), icon: <KindLine kind={kind} />, on: kind === on }));

const tieItems = (tie: CharacterRelation): MenuItem[] => [
  { id: "kind", label: t("kind · {kind}", { kind: kindWord(tie.kind) }), items: kindItems(tie.kind) },
  { id: "reverse", label: t("reverse") },
  { id: "mutual", label: t("both ways"), on: tie.mutual },
  { id: "edit", label: t("label and note…") },
  "divider",
  { id: "remove", label: t("remove…"), danger: true },
];

// The cards a card's menu acts on: the selection when the card is in it, else the card.
const cardsOf = (map: RelationsMap, id: string): string[] => (map.selection.has(id) && map.selection.size > 1 ? [...map.selection] : [id]);

const cardItems = (map: RelationsMap, id: string): MenuItem[] => {
  const n = cardsOf(map, id).length;
  return [
    ...(n === 1 ? [{ id: "open", label: t("open the character") }, { id: "relate", label: t("relate to…") }, "divider" as const] : []),
    { id: "off", label: n === 1 ? t("take off the map") : t("take {n} off the map", { n }) },
  ];
};

type MenuProps = { data: CatalogData; act: Act; map: RelationsMap; menu: RelationsMenu; onOpen: (id: string) => void };

// A new tie saved, and said; the tie, or undefined when it was refused.
type NewTie = { from_id: string; to_id: string; kind: RelationKind; label: string; mutual: boolean };
export const saveTie = (act: Act, data: CatalogData, tie: NewTie) =>
  act(api.catalog.relations.save(tie), t("tied {from} and {to}", { from: nameOf(data, tie.from_id), to: nameOf(data, tie.to_id) }));

// A kind picked at a drop: the tie saved one way, then picked so the editor opens on it.
function relateAs(props: MenuProps, from: string, to: string, kind: RelationKind): void {
  const { data, act, map } = props;
  saveTie(act, data, { from_id: from, to_id: to, kind, label: "", mutual: false }).then((saved) => { if (saved) map.pick(saved.id); });
}

function tieAction(props: MenuProps, tie: CharacterRelation, id: string): void {
  const { act, map } = props;
  const save = (change: Omit<BodyOf<"saveCharacterRelation">, "id">) => act(api.catalog.relations.save({ id: tie.id, ...change }));
  if (id.startsWith("kind:")) save({ kind: id.slice(5) as RelationKind });
  if (id === "reverse") save(reversed(tie));
  if (id === "mutual") save({ mutual: !tie.mutual });
  if (id === "edit") map.pick(tie.id);
  if (id === "remove") map.setRemoving(tie.id);
}

function cardAction(props: MenuProps, card: string, id: string): void {
  const { map, onOpen } = props;
  if (id === "open") onOpen(card);
  if (id === "relate") map.setRelating({ from: card });
  if (id === "off") map.takeOff(cardsOf(map, card));
}

export function RelationsMenuView(props: MenuProps): JSX.Element | null {
  const { data, map, menu } = props;
  const close = () => map.setMenu(null);
  if (menu.kind === "drop") {
    return <ContextMenu at={menu.at} label={t("the kind of tie")} head={`${nameOf(data, menu.from)} → ${nameOf(data, menu.to)}`}
      items={[...kindItems(null), "divider", { id: "more", label: t("with a label and a note…") }]} onClose={close}
      onPick={(id) => (id === "more" ? map.setRelating({ from: menu.from, to: menu.to }) : relateAs(props, menu.from, menu.to, id.slice(5) as RelationKind))} />;
  }
  if (menu.kind === "card") {
    return <ContextMenu at={menu.at} label={t("{name}'s menu", { name: nameOf(data, menu.id) })} items={cardItems(map, menu.id)}
      onClose={close} onPick={(id) => cardAction(props, menu.id, id)} />;
  }
  const tie = data.character_relations.find((r) => r.id === menu.id);
  if (!tie) return null;
  return <ContextMenu at={menu.at} label={t("the tie's menu")} head={tieTitle(data, tie)}
    items={tieItems(tie)} onClose={close} onPick={(id) => tieAction(props, tie, id)} />;
}

type RemoveTieProps = { data: CatalogData; act: Act; tie: CharacterRelation; onGone?: () => void; onClose: () => void };

// *remove…* on a tie, wherever it is listed or drawn.
export function RemoveTie({ data, act, tie, onGone, onClose }: RemoveTieProps): JSX.Element {
  return <RemoveDialog what={tieWhat(data, tie)} kind={t("tie")}
    onConfirm={() => act(api.catalog.relations.remove(tie.id), t("removed the tie")).then(onGone)} onClose={onClose} />;
}

type RemovingProps = { data: CatalogData; act: Act; map: RelationsMap };

// The tie a menu's *remove…* asked about, until it is answered.
export function RemovingTie({ data, act, map }: RemovingProps): JSX.Element | null {
  const tie = data.character_relations.find((r) => r.id === map.removing);
  if (!tie) return null;
  const done = () => { if (map.picked === tie.id) map.pick(null); };
  return <RemoveTie data={data} act={act} tie={tie} onGone={done} onClose={() => map.setRemoving(null)} />;
}
