// The catalog's relations tab (TODO canvas 2026-11-17, R1): every character on one map, the ties
// between them drawn by kind (relation_graph.tsx), chips that hide a kind, *tidy* and *relate
// two…*. A picked tie is edited at the side (relation_forms.tsx); a click on a card opens the
// character. A card dragged keeps its place for the game (a pref); *tidy* forgets the places.

import type { JSX } from "preact";
import { useMemo, useState } from "../../vendor/hooks.module.js";
import { toggledIn } from "../../lib/collections.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { usePref } from "../../lib/prefs.js";
import { Chip } from "../../ui/chip.js";
import { EmptyState } from "../../ui/empty.js";
import { IconChecklist } from "../../ui/icons.js";
import { PageHead } from "../../ui/page_head.js";
import type { Place } from "../../shared/plane.js";
import { RelateForm, TieEditor } from "./relation_forms.js";
import { RelationGraph } from "./relation_graph.js";
import { GROUPS, byName, layoutAll, shownTies, takeWanted } from "./relation_model.js";
import { showCharacter } from "./characters.js";
import type { CatalogContext } from "./state.js";

const PLACES = "catalog.relations.places";

type RelationsTabProps = CatalogContext & { onGo: (tab: string) => void };

function useRelationsMap(data: CatalogContext["data"]) {
  const [kept, setKept] = usePref<Record<string, Place>>(PLACES, {}, { valid: (v) => !!v && typeof v === "object" });
  const [hidden, setHidden] = useState<string[]>([]);
  const [picked, setPicked] = useState<string | null>(takeWanted);
  const [isRelating, setRelating] = useState(false);
  const [tidied, setTidied] = useState(0);
  const characters = byName(data.characters);
  const places = useMemo(() => layoutAll(characters.map((c) => c.id), kept), [data.characters, kept]);
  const relations = shownTies(data.character_relations, hidden);
  const toggle = (id: string) => setHidden(toggledIn(hidden, id));
  const move = (id: string, x: number, y: number) => setKept({ ...kept, [id]: { x, y } });
  const tidy = () => { setKept({}); setTidied(tidied + 1); };
  return { characters, places, relations, hidden, toggle, picked, setPicked, isRelating, setRelating, move, tidy, tidied, hasKept: Object.keys(kept).length > 0 };
}

export function RelationsTab({ data, act, onGo }: RelationsTabProps): JSX.Element {
  const map = useRelationsMap(data);
  const chosen = data.character_relations.find((r) => r.id === map.picked);
  if (data.characters.length < 2) {
    return <div class="cat-page"><EmptyState icon={IconChecklist} title={t("not two characters yet")}>{t("Make two characters, then tie them here or in a character's relations view.")}</EmptyState></div>;
  }
  return (
    <div class="cat-page rel-page">
      <RelationsHead map={map} count={data.character_relations.length} />
      <div class="rel-split">
        <RelationGraph characters={map.characters} places={map.places} relations={map.relations} picked={map.picked} label={t("the relations map")}
          fitKey={String(map.tidied)} onPickEdge={(id) => { map.setPicked(id); map.setRelating(false); }} onMoved={map.move}
          onPickNode={(id) => { showCharacter(id); onGo("characters"); }} onClear={() => map.setPicked(null)} />
        {map.isRelating && <RelateForm data={data} act={act} onDone={() => map.setRelating(false)} />}
        {!map.isRelating && chosen && <TieEditor key={chosen.id + chosen.updated} data={data} act={act} relation={chosen} onGone={() => map.setPicked(null)} />}
        {!map.isRelating && !chosen && <aside class="panel rel-editor hint">{t("Pick a tie's chip to change it, or a card to open the character.")}</aside>}
      </div>
    </div>
  );
}

type HeadProps = { map: ReturnType<typeof useRelationsMap>; count: number };

function RelationsHead({ map, count }: HeadProps): JSX.Element {
  return (
    <PageHead title={t("relations")} count={tn(map.characters.length, "{n} character", "{n} characters") + " · " + tn(count, "{n} tie", "{n} ties")}>
      {GROUPS.map((group) => <Chip key={group.id} on={!map.hidden.includes(group.id)} onClick={() => map.toggle(group.id)}>{tw(group.name)}</Chip>)}
      <span class="grow"></span>
      <button type="button" class="btn text small" disabled={!map.hasKept} title={t("forget where the cards were dragged and lay them out again")} onClick={map.tidy}>{t("tidy")}</button>
      <button type="button" class="btn tonal small" aria-pressed={map.isRelating} onClick={() => map.setRelating(!map.isRelating)}>{t("relate two…")}</button>
    </PageHead>
  );
}
