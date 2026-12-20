// The story map's parts (map.tsx): the lanes, the edges between the quests and their labels, a
// quest's node, and the card a picked node opens.

import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";
import { Chip } from "../../ui/chip.js";
import { IconX } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import { StepPips } from "../../shared/catalog_status.js";
import { OwedChip } from "../../shared/owed.js";
import { curve } from "../../shared/plane.js";
import type { Place } from "../../shared/plane.js";
import { kindWords } from "./model.js";
import type { QuestCardData, StoryMapData } from "./model.js";

export const NODE_W = 230;
export const NODE_H = 88;
export const LANE_H = 180;
export const LANE_PAD = 48;
export const GAP_X = 60;

// Where each node sits: its saved place, or its slot along its lane.
export function layout(map: StoryMapData): Map<string, Place> {
  const places = new Map<string, Place>();
  map.lanes.forEach((lane, row) => {
    lane.quests.forEach((quest, index) => {
      places.set(quest.id, {
        x: quest.map_x ?? GAP_X + index * (NODE_W + GAP_X),
        y: quest.map_y ?? row * LANE_H + LANE_PAD,
      });
    });
  });
  return places;
}

// Which flags each quest needs that no quest gives.
export function lonelyFlags(map: StoryMapData | null): Map<string, string[]> {
  const lonely = new Map<string, string[]>();
  (map ? map.lonely : []).forEach((entry) => lonely.set(entry.quest_id, [...(lonely.get(entry.quest_id) || []), entry.flag]));
  return lonely;
}

type PlaceAt = (id: string) => Place;

export function Lanes({ map, width }: { map: StoryMapData; width: number }): JSX.Element {
  return (
    <>
      {map.lanes.map((lane, index) => <div key={lane.act.id} class="story-lane" style={`top:${index * LANE_H}px;height:${LANE_H}px;width:${width}px`}>
        <span class="story-lane-title"><span class="micro">{t("act {n}", { n: index + 1 })}</span><b>{lane.act.name}</b>
          <OwedChip count={lane.quests.reduce((count, quest) => count + quest.owed, 0)} /></span>
      </div>)}
    </>
  );
}

type EdgesProps = { map: StoryMapData; at: PlaceAt; width: number; height: number };

// The drawn edges (a tie by hand dashed, a flag's arrow solid), then their labels over them.
export function Edges({ map, at, width, height }: EdgesProps): JSX.Element {
  const edgeOf = (fromId: string, toId: string) => { const a = at(fromId); const b = at(toId); return a && b ? curve(a, b, NODE_W, NODE_H) : null; };
  return (
    <>
      <svg class="story-edges" width={width} height={height} aria-hidden="true">
        <defs>
          <marker id="story-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" /></marker>
        </defs>
        {map.relations.map((relation) => { const drawn = edgeOf(relation.from_id, relation.to_id); return drawn && <path key={relation.id} class="story-edge hand" d={drawn.d} />; })}
        {map.edges.map((edge) => { const drawn = edgeOf(edge.from, edge.to); return drawn && <path key={edge.from + edge.to + edge.flag} class="story-edge" d={drawn.d} marker-end="url(#story-arrow)" />; })}
      </svg>
      {map.edges.map((edge) => { const drawn = edgeOf(edge.from, edge.to); return drawn && <span key={"l" + edge.from + edge.to + edge.flag} class="story-edge-label" style={`left:${drawn.mx}px;top:${drawn.my}px`}>{edge.flag}</span>; })}
      {map.relations.map((relation) => { const drawn = edgeOf(relation.from_id, relation.to_id); return drawn && <span key={"r" + relation.id} class="story-edge-label hand" style={`left:${drawn.mx}px;top:${drawn.my}px`}>{relation.label || t("relates")}</span>; })}
    </>
  );
}

type MapNodeProps = {
  quest: QuestCardData;
  place: Place;
  isPicked: boolean;
  isMoving: boolean;
  missing: string[] | undefined;
  onDown: (event: PointerEvent) => void;
  onToggle: () => void;
};

export function MapNode({ quest, place, isPicked, isMoving, missing, onDown, onToggle }: MapNodeProps): JSX.Element {
  return (
    <div class={"story-node" + (isPicked ? " on" : "") + (quest.kind === "barks" ? " barks" : "") + (missing ? " lonely" : "") + (isMoving ? " moving" : "")}
      style={`left:${place.x}px;top:${place.y}px;width:${NODE_W}px;min-height:${NODE_H}px`} role="button" tabIndex={0} aria-pressed={isPicked}
      onPointerDown={onDown} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onToggle(); } }}>
      <span class="story-node-title"><b>{quest.name}</b><span class="chip">{kindWords(quest.kind)}</span></span>
      <span class="story-node-line"><StepPips states={quest.states} label={tn(quest.steps, "{n} step", "{n} steps")} /><span class="hint">{tn(quest.steps, "{n} step", "{n} steps")}</span><span class="grow"></span><OwedChip count={quest.owed} /></span>
      {(quest.gives.length > 0 || missing) && <span class="story-node-line wrap">
        {quest.gives.map((flag) => <span key={flag} class="chip info">{t("gives {flag}", { flag })}</span>)}
        {missing && <span class="chip danger">{t("needs a flag nobody gives: {flags}", { flags: missing.join(", ") })}</span>}
      </span>}
    </div>
  );
}

type MapCardProps = {
  map: StoryMapData;
  chosen: QuestCardData;
  place: Place;
  byId: Map<string, QuestCardData>;
  isRelating: boolean;
  onClose: () => void;
  onOpen: (id: string) => void;
  onRelating: (isRelating: boolean) => void;
  onUnrelate: (id: string) => void;
};

// What the quest needs and from whom, and what it gives and to whom.
function FlagsLines({ map, chosen, byId }: Pick<MapCardProps, "map" | "chosen" | "byId">): JSX.Element {
  const namesOf = (ids: string[]): string[] => ids.map((id) => byId.get(id)?.name).filter((name): name is string => !!name);
  return (
    <>
      {chosen.needs.length > 0 && <div class="story-pop-line stack gap-4"><span class="micro">{t("needs")}</span>{chosen.needs.map((flag) => {
        const from = namesOf(map.edges.filter((edge) => edge.to === chosen.id && edge.flag === flag).map((edge) => edge.from));
        const isOwn = chosen.gives.includes(flag);
        return <span key={flag} class="hint">{flag}{from.length ? ` ← ${from.join(", ")}` : ` · ${isOwn ? t("given earlier in this quest") : t("nobody gives it")}`}</span>;
      })}</div>}
      {chosen.gives.length > 0 && <div class="story-pop-line stack gap-4"><span class="micro">{t("gives")}</span>{chosen.gives.map((flag) => {
        const to = namesOf(map.edges.filter((edge) => edge.from === chosen.id && edge.flag === flag).map((edge) => edge.to));
        return <span key={flag} class="hint">{flag}{to.length ? ` → ${to.join(", ")}` : ""}</span>;
      })}</div>}
    </>
  );
}

// The card of the picked quest: its flags, its hand ties, *open the quest* and *relate to…*.
export function MapCard({ map, chosen, place, byId, isRelating, onClose, onOpen, onRelating, onUnrelate }: MapCardProps): JSX.Element {
  const ties = map.relations.filter((relation) => relation.from_id === chosen.id || relation.to_id === chosen.id);
  return (
    <div class="story-pop" style={`left:${place.x + NODE_W + 12}px;top:${place.y}px`} role="dialog" aria-label={chosen.name} onPointerDown={(e) => e.stopPropagation()}>
      <div class="story-pop-head"><b>{chosen.name}</b><span class="grow"></span>
        <IconButton icon={IconX} size="sm" label={t("close")} onClick={onClose} /></div>
      <FlagsLines map={map} chosen={chosen} byId={byId} />
      {ties.length > 0 && <div class="story-pop-line stack gap-4"><span class="micro">{t("ties")}</span>{ties.map((relation) => {
        const other = byId.get(relation.from_id === chosen.id ? relation.to_id : relation.from_id);
        return <Chip key={relation.id} label={other ? other.name : relation.id} removeLabel={t("take the tie to {name} off", { name: other ? other.name : "" })} onRemove={() => onUnrelate(relation.id)}>{other ? other.name : "?"}</Chip>;
      })}</div>}
      <div class="cat-row">
        <button type="button" class="btn filled small" onClick={() => onOpen(chosen.id)}>{t("open the quest")}</button>
        <button type="button" class={isRelating ? "btn filled small" : "btn tonal small"} aria-pressed={isRelating} onClick={() => onRelating(!isRelating)}>{isRelating ? t("click the other quest…") : t("relate to…")}</button>
      </div>
    </div>
  );
}
