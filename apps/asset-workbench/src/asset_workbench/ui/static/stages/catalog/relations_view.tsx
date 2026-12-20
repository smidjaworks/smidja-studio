// A character's relations view (TODO canvas 2026-11-17, R2): her ties grouped by kind, each a row
// (its other end, the label, the tie said in words, *open →* and a menu), *relate to…* as a form
// in place (relation_forms.tsx), and beside them a small map of her ties, the relations tab's
// graph (relation_graph.tsx) with her in the middle.

import type { JSX } from "preact";
import { useMemo, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t, tw } from "../../lib/i18n.js";
import { EmptyState } from "../../ui/empty.js";
import { IconChecklist, IconMore } from "../../ui/icons.js";
import { ListRow, ListRows } from "../../ui/list_row.js";
import { MenuButton } from "../../ui/menus.js";
import { Avatar } from "../../shared/catalog_status.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { RelateForm } from "./relation_forms.js";
import { RelationGraph } from "./relation_graph.js";
import { GROUPS, groupOf, layoutAround, nameOf, otherEnd, showRelation, tieSentence, tiesOf } from "./relation_model.js";
import { tieChip } from "../../shared/relation_kinds.js";
import type { CharacterRelation } from "../../shared/relation_kinds.js";
import type { Act, CatalogData, Character } from "./state.js";

type RelationsViewProps = { data: CatalogData; character: Character; act: Act; onChoose: (id: string) => void; onGo: (tab: string) => void };

export function RelationsView({ data, character, act, onChoose, onGo }: RelationsViewProps): JSX.Element {
  const [isRelating, setRelating] = useState(false);
  const ties = tiesOf(data.character_relations, character.id);
  const openMap = (id?: string) => { if (id) showRelation(id); onGo("relations"); };
  return (
    <div class="rel-view">
      <div class="rel-ties">
        <div class="cat-row"><h3 class="grow">{t("{name}'s ties", { name: character.name })}</h3>
          <button type="button" class="btn tonal small" aria-pressed={isRelating} onClick={() => setRelating(!isRelating)}>{t("relate to…")}</button></div>
        {isRelating && <RelateForm data={data} act={act} fromId={character.id} onDone={() => setRelating(false)} />}
        {ties.length === 0 && !isRelating && <EmptyState inline icon={IconChecklist} title={t("no ties yet")}>{t("Relate {name} to another character: family, a friend, a rival, a mentor.", { name: character.name })}</EmptyState>}
        {GROUPS.map((group) => {
          const mine = ties.filter((tie) => groupOf(tie.kind) === group.id);
          return mine.length > 0 && <section key={group.id} class="rel-group stack gap-6"><span class="rel-group-head">{tw(group.name)}</span>
            <ListRows label={tw(group.name)}>{mine.map((tie) => <TieRow key={tie.id} data={data} tie={tie} seenFrom={character.id} act={act}
              onChoose={onChoose} onMap={() => openMap(tie.id)} />)}</ListRows></section>;
        })}
      </div>
      <EgoMap data={data} character={character} ties={ties} onChoose={onChoose} onMap={openMap} />
    </div>
  );
}

type TieRowProps = { data: CatalogData; tie: CharacterRelation; seenFrom: string; act: Act; onChoose: (id: string) => void; onMap: () => void };

// One tie: the other end's portrait and name, the label, the tie in words, open → and its menu.
function TieRow({ data, tie, seenFrom, act, onChoose, onMap }: TieRowProps): JSX.Element {
  const { byId } = useLibrary();
  const [isRemoving, setRemoving] = useState(false);
  const other = data.characters.find((c) => c.id === otherEnd(tie, seenFrom));
  const pick = (id: string) => {
    if (id === "map") onMap();
    if (id === "reverse") act(api.catalog.relations.save({ id: tie.id, from_id: tie.to_id, to_id: tie.from_id }));
    if (id === "remove") setRemoving(true);
  };
  return (
    <ListRow lead={<Avatar name={other?.name ?? "?"} size="s" src={linkThumb(other?.portrait, byId, 96)} />} name={other?.name ?? "?"} kind={tieChip(tie)} line={tieSentence(data, tie)}>
      <button type="button" class="btn text small" onClick={() => other && onChoose(other.id)}>{t("open →")}</button>
      <MenuButton label={t("the tie's menu")} icon={<IconMore size="md" />} onPick={pick}
        items={[{ id: "map", label: t("edit in the relations map") }, { id: "reverse", label: t("reverse") }, { id: "remove", label: t("remove…"), danger: true }]} />
      {isRemoving && <RemoveDialog what={t("the tie between {from} and {to}", { from: nameOf(data, tie.from_id), to: nameOf(data, tie.to_id) })} kind={t("tie")}
        onConfirm={() => act(api.catalog.relations.remove(tie.id), t("removed the tie"))} onClose={() => setRemoving(false)} />}
    </ListRow>
  );
}

type EgoMapProps = { data: CatalogData; character: Character; ties: CharacterRelation[]; onChoose: (id: string) => void; onMap: (id?: string) => void };

// Her ties drawn: her in the middle, the others round her; a chip opens the tie on the whole map.
function EgoMap({ data, character, ties, onChoose, onMap }: EgoMapProps): JSX.Element {
  const others = [...new Set(ties.map((tie) => otherEnd(tie, character.id)))];
  const shown = data.characters.filter((c) => c.id === character.id || others.includes(c.id));
  const places = useMemo(() => layoutAround(character.id, others), [character.id, others.join()]);
  return (
    <div class="rel-ego">
      <div class="cat-row"><span class="hint grow">{t("the ties, drawn")}</span>
        <button type="button" class="btn text small" onClick={() => onMap()}>{t("open the whole map in catalog › relations →")}</button></div>
      <RelationGraph characters={shown} places={places} relations={ties} centre={character.id} label={t("{name}'s ties", { name: character.name })}
        className="small" fitKey={others.join()} onPickEdge={(id) => onMap(id)} onPickNode={(id) => { if (id !== character.id) onChoose(id); }} />
    </div>
  );
}
