// The catalog's relations tab (TODO canvas 2026-11-17, R1): the characters on one map, the ties
// between them drawn by kind (relation_graph.tsx), chips that hide a kind, *tidy* and *relate
// two…*. A picked tie is edited at the side (relation_forms.tsx); a click on a card opens the
// character. A card dragged keeps its place for the game (a pref); *tidy* forgets the places.
//
// Worked like a board (TODO canvas 2026-11-20, R1-R3): a card's dot dragged onto another card asks
// the kind and saves the tie; shift-drag selects cards to move together; a tie's and a card's
// right-click menus (relation_menus.tsx); the board's minimap; and beside the map, while no tie is
// picked, the cast (relation_cast.tsx) to choose who is on it. State: relation_map.ts.

import type { JSX } from "preact";
import { t, tn, tw } from "../../lib/i18n.js";
import { Chip } from "../../ui/chip.js";
import { EmptyState } from "../../ui/empty.js";
import { IconChecklist } from "../../ui/icons.js";
import { PageHead } from "../../ui/page_head.js";
import { RelateForm, TieEditor } from "./relation_forms.js";
import { RelationGraph } from "./relation_graph.js";
import { GROUPS } from "./relation_model.js";
import { useRelationsMap } from "./relation_map.js";
import type { RelationsMap } from "./relation_map.js";
import { RelationsMenuView, RemovingTie } from "./relation_menus.js";
import { CastList } from "./relation_cast.js";
import { showCharacter } from "./characters.js";
import type { CatalogContext } from "./state.js";

type RelationsTabProps = CatalogContext & { onGo: (tab: string) => void };

export function RelationsTab({ data, act, onGo }: RelationsTabProps): JSX.Element {
  const map = useRelationsMap(data);
  const open = (id: string) => { showCharacter(id); onGo("characters"); };
  if (data.characters.length < 2) {
    return <div class="cat-page"><EmptyState icon={IconChecklist} title={t("not two characters yet")}>{t("Make two characters, then tie them here or in a character's relations view.")}</EmptyState></div>;
  }
  return (
    <div class="cat-page rel-page">
      <RelationsHead map={map} count={data.character_relations.length} />
      <div class="rel-split">
        <RelationsPlane map={map} onOpen={open} />
        <RelationsSide data={data} act={act} map={map} />
      </div>
      {map.menu && <RelationsMenuView data={data} act={act} map={map} menu={map.menu} onOpen={open} />}
      <RemovingTie data={data} act={act} map={map} />
    </div>
  );
}

function RelationsPlane({ map, onOpen }: { map: RelationsMap; onOpen: (id: string) => void }): JSX.Element {
  return (
    <RelationGraph characters={map.characters} places={map.places} relations={map.relations} picked={map.picked} label={t("the relations map")}
      fitKey={String(map.tidied)} hasMinimap hint={t("shift-drag to select · drag a card's dot onto another to relate them")}
      selection={map.selection} onSelect={map.setSelection} onPickEdge={map.pick} onMoved={map.move} onPickNode={onOpen}
      onClear={() => { map.pick(null); map.setSelection(new Set()); }}
      onRelate={(from, to, at) => map.setMenu({ kind: "drop", from, to, at })}
      onEdgeMenu={(id, at) => map.setMenu({ kind: "tie", id, at })}
      onNodeMenu={(id, at) => map.setMenu({ kind: "card", id, at })}
      onDropCharacter={(id, place, onto, at) => { map.placeAt(id, place); if (onto) map.setMenu({ kind: "drop", from: id, to: onto, at }); }} />
  );
}

type SideProps = { data: CatalogContext["data"]; act: CatalogContext["act"]; map: RelationsMap };

// Beside the map: *relate two…*'s form, the picked tie's editor, or the cast.
function RelationsSide({ data, act, map }: SideProps): JSX.Element {
  const chosen = data.character_relations.find((r) => r.id === map.picked);
  if (map.relating) {
    const { from = "", to = "" } = map.relating;
    return <RelateForm key={`${from}-${to}`} data={data} act={act} initial={map.relating} onDone={() => map.setRelating(null)} onSaved={map.pick} />;
  }
  if (chosen) return <TieEditor key={chosen.id + chosen.updated} data={data} act={act} relation={chosen} onGone={() => map.pick(null)} />;
  return <CastList map={map} />;
}

type HeadProps = { map: RelationsMap; count: number };

function RelationsHead({ map, count }: HeadProps): JSX.Element {
  return (
    <PageHead title={t("relations")} count={tn(map.characters.length, "{n} character", "{n} characters") + " · " + tn(count, "{n} tie", "{n} ties")}>
      {GROUPS.map((group) => <Chip key={group.id} on={!map.hidden.includes(group.id)} onClick={() => map.toggle(group.id)}>{tw(group.name)}</Chip>)}
      <span class="grow"></span>
      <button type="button" class="btn text small" disabled={!map.hasKept} title={t("forget where the cards were dragged and lay them out again")} onClick={map.tidy}>{t("tidy")}</button>
      <button type="button" class="btn tonal small" aria-pressed={!!map.relating} onClick={() => map.setRelating(map.relating ? null : {})}>{t("relate two…")}</button>
    </PageHead>
  );
}
