// The map view of the story place (story canvas 2026-10-29, 1E): a lane per act, a node per quest,
// and how the quests hang together. A solid edge is read from the data, never drawn: a quest that
// gives a flag points at every quest that needs it, the flag's name on the edge. A dashed edge is a
// tie drawn by hand ("relates"), for what the flags do not say. A quest that needs a flag nobody
// gives is outlined in red.
//
// Nodes are laid out along their lane in the outline's order; a node dragged somewhere keeps that
// place (saved on the quest), *tidy* lays the lanes out again. The plane itself (pan, zoom, drag,
// fit) is the shared `usePlane` (shared/plane.js), the same one a dialog's flow stands on. A click
// on a node opens its card: what it needs and from whom, what it gives and to whom, *open the
// quest*, *relate to…* (then click the other quest), and its hand ties with a way to take one off.
// The lanes, edges, nodes and card are map_parts.tsx.

import type { JSX } from "preact";
import { useEffect, useMemo, useRef, useState } from "../../vendor/hooks.module.js";
import { t, w } from "../../lib/i18n.js";
import { defineKeys, useKeymap } from "../../lib/keymap.js";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { CouldNotLoad, EmptyState, Loading } from "../../ui/empty.js";
import { IconStory } from "../../ui/icons.js";
import { usePlane } from "../../shared/plane.js";
import type { Place } from "../../shared/plane.js";
import { indexById } from "../../lib/collections.js";
import { Edges, GAP_X, LANE_H, LANE_PAD, Lanes, MapCard, MapNode, NODE_H, NODE_W, layout, lonelyFlags } from "./map_parts.js";
import type { QuestCardData, StoryMapData } from "./model.js";

// The map's keys (settings › keys).
defineKeys("story.map", {
  close: { keys: ["escape"], label: w("close the card"), fixed: true },
});

type StoryMapProps = { version: number; current: string | null; onOpen: (id: string) => void; onChanged: () => void };

// The map read from the server, the node picked (its card open), whether the next click ties it
// to another quest, and the plane the nodes sit on.
function useStoryMap({ version, current, onChanged }: StoryMapProps) {
  const showBanner = useBanner();
  const asked = useAnswer(() => api.story.map(), [version], { onErrorShown: showBanner.error });
  const map = asked.answer;
  const [picked, setPicked] = useState<string | null>(current);
  const [isRelating, setRelating] = useState(false);
  const latest = useRef({ picked, isRelating });
  latest.current = { picked, isRelating };
  const places = useMemo(() => (map ? layout(map) : new Map<string, Place>()), [map]);
  const nodes = map ? map.lanes.flatMap((lane) => lane.quests) : [];
  const relate = (fromId: string, toId: string): void => {
    api.story.relations.save({ from_id: fromId, to_id: toId, label: t("relates") })
      .then(() => { setRelating(false); onChanged(); }).catch((e) => showBanner.error(e));
  };
  const plane = usePlane({
    nodes: nodes.map((quest) => quest.id),
    // A node's place is the layout's, which holds every quest on the map.
    placeOf: (id) => places.get(id) as Place,
    node: { w: NODE_W, h: NODE_H },
    pad: { x: GAP_X, y: LANE_PAD },
    ready: map !== null,
    onMoved: (id, x, y) => api.story.quests.save({ id, map_x: x, map_y: y }).then(() => onChanged()).catch((e) => showBanner.error(e)),
    onPick: (id) => {
      const { picked: was, isRelating: isTying } = latest.current;
      if (isTying && was && was !== id) { relate(was, id); return; }
      setRelating(false);
      setPicked(id);
    },
    onClear: () => { setPicked(null); setRelating(false); },
  });
  useKeymap("story.map", { close: () => { setRelating(false); setPicked(null); } }, { active: !!(isRelating || picked) });
  return { map, failed: asked.error, reread: asked.reload, nodes, picked, setPicked, isRelating, setRelating, plane };
}

// The map's own bar: what the edges mean, *tidy* and *fit*.
function MapBar({ nodes, onTidy, onFit }: { nodes: QuestCardData[]; onTidy: () => void; onFit: () => void }): JSX.Element {
  return (
    <div class="cat-row story-map-bar">
      <span class="hint">{t("an arrow is a flag one quest gives and another needs; a dashed line is a tie drawn by hand")}</span>
      <span class="grow"></span>
      <span class="story-legend"><i class="data"></i>{t("gives → needs")}</span>
      <span class="story-legend"><i class="hand"></i>{t("relates (by hand)")}</span>
      <button type="button" class="btn tonal small" onClick={onTidy} disabled={!nodes.some((quest) => quest.map_x != null || quest.map_y != null)}>{t("tidy")}</button>
      <button type="button" class="btn tonal small" onClick={onFit}>{t("fit")}</button>
    </div>
  );
}

type MapState = ReturnType<typeof useStoryMap>;

// The plane's contents: lanes, edges, the nodes, and the picked one's card.
function MapContent({ state, map, onOpen, onUnrelate }: { state: MapState; map: StoryMapData; onOpen: (id: string) => void; onUnrelate: (id: string) => void }): JSX.Element {
  const { nodes, picked, setPicked, isRelating, setRelating, plane } = state;
  const { at, view, moving, nodeDown } = plane;
  const byId = indexById(nodes);
  const lonely = lonelyFlags(map);
  const chosen = picked ? byId.get(picked) : null;
  const width = Math.max(...nodes.map((quest) => at(quest.id).x + NODE_W)) + GAP_X * 2;
  const height = Math.max(map.lanes.length * LANE_H, ...nodes.map((quest) => at(quest.id).y + NODE_H + LANE_PAD));
  return (
    <div class="story-plane-in" style={`transform:translate(${view.x}px, ${view.y}px) scale(${view.zoom});width:${width}px;height:${height}px`}>
      <Lanes map={map} width={width} />
      <Edges map={map} at={at} width={width} height={height} />
      {nodes.map((quest) => <MapNode key={quest.id} quest={quest} place={at(quest.id)} isPicked={quest.id === picked}
        isMoving={!!moving && moving.id === quest.id} missing={lonely.get(quest.id)} onDown={(e) => nodeDown(e, quest.id)}
        onToggle={() => setPicked(picked === quest.id ? null : quest.id)} />)}
      {chosen && <MapCard map={map} chosen={chosen} place={at(chosen.id)} byId={byId} isRelating={isRelating}
        onClose={() => { setPicked(null); setRelating(false); }} onOpen={onOpen} onRelating={setRelating} onUnrelate={onUnrelate} />}
    </div>
  );
}

export function StoryMap(props: StoryMapProps): JSX.Element {
  const showBanner = useBanner();
  const state = useStoryMap(props);
  const { map, nodes, isRelating, plane } = state;
  // Opened, the map shows everything once; after that the view is the person's.
  const isFitted = useRef(false);
  useEffect(() => { if (map && !isFitted.current) { isFitted.current = true; plane.fit(); } }, [map]);
  const tidy = () => Promise.all(nodes.filter((quest) => quest.map_x != null || quest.map_y != null)
    .map((quest) => api.story.quests.save({ id: quest.id, map_x: null, map_y: null })))
    .then(() => { props.onChanged(); showBanner.done(t("laid the lanes out again")); }).catch((e) => showBanner.error(e));
  const unrelate = (id: string) => api.story.relations.remove(id).then(() => props.onChanged()).catch((e) => showBanner.error(e));
  if (map === null && state.failed) return <CouldNotLoad title={t("the map could not be read")} error={state.failed} onRetry={state.reread} />;
  if (map === null) return <Loading>{t("reading the map…")}</Loading>;
  if (nodes.length === 0) {
    return <EmptyState icon={IconStory} title={t("nothing to map yet")}>{t("Make a quest in the outline; once its steps need and give flags, the map draws the edges between the quests.")}</EmptyState>;
  }
  return (
    <div class="story-map" aria-label={t("the map")}>
      <MapBar nodes={nodes} onTidy={tidy} onFit={plane.fit} />
      <div class={"story-plane" + (isRelating ? " relating" : "")} ref={plane.planeRef} {...plane.planeProps}>
        <MapContent state={state} map={map} onOpen={props.onOpen} onUnrelate={unrelate} />
        <span class="story-plane-hint hint">{t("drag a node to place it (kept) · drag the plane to pan · the wheel zooms · click a node for its card")}</span>
      </div>
    </div>
  );
}
