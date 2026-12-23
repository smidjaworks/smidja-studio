// The relations map's cast (TODO canvas 2026-11-20, R3): every character of the game beside the
// map, found by name, each a ListRow with her portrait, dragged onto the map (onto a card: the two
// are related at once) or put on and taken off it with its button. Those on the map are greyed.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tw } from "../../lib/i18n.js";
import { TextField } from "../../ui/fields.js";
import { ListRow, ListRows } from "../../ui/list_row.js";
import { Avatar } from "../../shared/catalog_status.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { CAST_DRAG } from "./relation_graph.js";
import type { RelationsMap } from "./relation_map.js";
import type { Character } from "./state.js";

type RowProps = { character: Character; isOn: boolean; onPut: (isOn: boolean) => void };

function CastRow({ character, isOn, onPut }: RowProps): JSX.Element {
  const { byId } = useLibrary();
  const role = character.variant_of ? t("variation") : tw(character.role);
  const drag = (e: DragEvent) => { e.dataTransfer?.setData(CAST_DRAG, character.id); if (e.dataTransfer) e.dataTransfer.effectAllowed = "copy"; };
  return (
    <ListRow lead={<Avatar name={character.name} size="s" src={linkThumb(character.portrait, byId, 96)} />} name={character.name}
      line={isOn ? t("{role} · on the map", { role }) : role} className={isOn ? "on-map" : ""} onDragStart={drag}
      title={t("drag onto the map, or onto a card to relate the two")}>
      <button type="button" class="btn text small" onClick={() => onPut(!isOn)}>{isOn ? t("take off the map") : t("put on the map")}</button>
    </ListRow>
  );
}

export function CastList({ map }: { map: RelationsMap }): JSX.Element {
  const [query, setQuery] = useState("");
  const isOn = new Set(map.characters.map((c) => c.id));
  const words = query.trim().toLowerCase();
  const found = map.everyone.filter((c) => !words || c.name.toLowerCase().includes(words));
  return (
    <aside class="panel rel-editor rel-cast" aria-label={t("the cast")}>
      <span class="rel-group-head">{t("cast")}</span>
      <TextField bare type="search" className="fbar-search" label={t("find a character")} placeholder={t("find a character")}
        value={query} onInput={(e) => setQuery(e.currentTarget.value)} />
      <ListRows label={t("the cast")}>
        {found.map((c) => <CastRow key={c.id} character={c} isOn={isOn.has(c.id)} onPut={(on) => map.put([c.id], on)} />)}
      </ListRows>
      <p class="hint">{t("Drag a character onto the map, or onto a card to relate the two. Pick a tie's chip to change it, or a card to open the character.")}</p>
    </aside>
  );
}
