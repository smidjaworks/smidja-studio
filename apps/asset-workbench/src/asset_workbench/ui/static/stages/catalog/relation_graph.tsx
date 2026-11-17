// A map of characters and the ties between them (TODO canvas 2026-11-17, R1 and R2): each
// character a card (portrait, name, role) on the shared pan-and-zoom plane (shared/plane.ts), each
// tie a curve drawn by its kind (family solid, friend dotted, rival and enemy dashed, mentor and
// serves with an arrow; both ways no arrow and ⇄ on its chip). The catalog's relations tab draws
// every character, a character's relations view only her and her ties: both are this component.
// Where the nodes stand is the caller's (`places`); a drag tells `onMoved`.

import type { JSX } from "preact";
import { useEffect } from "../../vendor/hooks.module.js";
import { t } from "../../lib/i18n.js";
import { Avatar } from "../../shared/catalog_status.js";
import { curve, usePlane } from "../../shared/plane.js";
import type { Place } from "../../shared/plane.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { GAP, NODE_H, NODE_W } from "./relation_model.js";
import { hasArrow, tieChip } from "../../shared/relation_kinds.js";
import type { CharacterRelation } from "../../shared/relation_kinds.js";
import type { Character } from "./state.js";

export type RelationGraphProps = {
  characters: Character[];
  places: Map<string, Place>;
  relations: CharacterRelation[];
  picked?: string | null;
  centre?: string | null;
  fitKey?: string;
  label: string;
  className?: string;
  onPickEdge: (id: string) => void;
  onPickNode?: (id: string) => void;
  onMoved?: (id: string, x: number, y: number) => unknown;
  onClear?: () => void;
};

export function RelationGraph(props: RelationGraphProps): JSX.Element {
  const { characters, places, relations, fitKey = "", label, className = "" } = props;
  const plane = usePlane({
    nodes: characters.map((c) => c.id),
    placeOf: (id) => places.get(id) ?? { x: 0, y: 0 },
    node: { w: NODE_W, h: NODE_H },
    pad: { x: GAP, y: GAP },
    onMoved: (id, x, y) => props.onMoved?.(id, x, y),
    onPick: (id) => props.onPickNode?.(id),
    onClear: () => props.onClear?.(),
  });
  useEffect(() => { plane.fit(); }, [fitKey, characters.length]);
  const { view, at } = plane;
  return (
    <div class={"story-plane rel-plane" + (className ? " " + className : "")} ref={plane.planeRef} {...plane.planeProps} role="group" aria-label={label}>
      <div class="story-plane-in" style={`transform:translate(${view.x}px, ${view.y}px) scale(${view.zoom})`}>
        <RelationEdges relations={relations} at={at} picked={props.picked ?? null} onPick={props.onPickEdge} />
        {characters.map((c) => <CharacterNode key={c.id} character={c} place={at(c.id)} isCentre={c.id === props.centre}
          isMoving={plane.moving?.id === c.id} onDown={(e) => plane.nodeDown(e, c.id)} onOpen={() => props.onPickNode?.(c.id)} />)}
      </div>
    </div>
  );
}

type EdgesProps = { relations: CharacterRelation[]; at: (id: string) => Place; picked: string | null; onPick: (id: string) => void };

// The curves, an invisible wider one under each to click, then the chips over them.
function RelationEdges({ relations, at, picked, onPick }: EdgesProps): JSX.Element {
  const drawn = relations.map((relation) => ({ relation, line: curve(at(relation.from_id), at(relation.to_id), NODE_W, NODE_H) }));
  const pick = (id: string) => (event: Event) => { event.stopPropagation(); onPick(id); };
  return (
    <>
      <svg class="rel-edges" width="1" height="1" aria-hidden="true">
        <defs><marker id="rel-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" /></marker></defs>
        {drawn.map(({ relation, line }) => <g key={relation.id} class={"rel-edge " + relation.kind + (relation.id === picked ? " on" : "")}>
          <path class="rel-hit" d={line.d} onPointerDown={(e) => e.stopPropagation()} onClick={pick(relation.id)} />
          <path class="rel-line" d={line.d} marker-end={hasArrow(relation) ? "url(#rel-arrow)" : undefined} /></g>)}
      </svg>
      {drawn.map(({ relation, line }) => <button type="button" key={"c" + relation.id} class={"rel-chip" + (relation.id === picked ? " on" : "")}
        style={`left:${line.mx}px;top:${line.my}px`} aria-pressed={relation.id === picked} title={t("open the tie")}
        onPointerDown={(e) => e.stopPropagation()} onClick={pick(relation.id)}>{tieChip(relation)}</button>)}
    </>
  );
}

type NodeProps = { character: Character; place: Place; isCentre: boolean; isMoving: boolean; onDown: (event: PointerEvent) => void; onOpen: () => void };

function CharacterNode({ character, place, isCentre, isMoving, onDown, onOpen }: NodeProps): JSX.Element {
  const { byId } = useLibrary();
  return (
    <div class={"story-node rel-node" + (isCentre ? " on" : "") + (isMoving ? " moving" : "")} role="button" tabIndex={0}
      style={`left:${place.x}px;top:${place.y}px;width:${NODE_W}px;height:${NODE_H}px`} onPointerDown={onDown}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onOpen(); } }}>
      <Avatar name={character.name} size="s" src={linkThumb(character.portrait, byId, 96)} />
      <span class="rel-node-name"><b>{character.name}</b><span class="hint">{character.variant_of ? t("variant") : character.role}</span></span>
    </div>
  );
}
