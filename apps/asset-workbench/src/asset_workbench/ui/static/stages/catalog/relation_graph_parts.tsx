// The parts of a relations map (relation_graph.tsx): the ties as curves with their chips (and the
// board's ghost line while a tie is drawn), and a character's card with the board's relate dot.

import type { JSX } from "preact";
import { t, tw } from "../../lib/i18n.js";
import { Avatar } from "../../shared/catalog_status.js";
import { curve } from "../../shared/plane.js";
import type { Frame, Place } from "../../shared/plane.js";
import { GhostLine, RelateDot } from "../../shared/plane_parts.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { NODE_H, NODE_W } from "./relation_model.js";
import { pointOf } from "../../lib/pointer.js";
import { hasArrow, tieChip } from "../../shared/relation_kinds.js";
import type { CharacterRelation } from "../../shared/relation_kinds.js";
import type { Character } from "./state.js";

// A right-click's handler, when the map has that menu: it is told what and where on screen.
type MenuFor = ((id: string, at: Place) => void) | undefined;

const menuOn = (onMenu: MenuFor, id: string) => (onMenu ? (event: MouseEvent) => {
  event.preventDefault();
  event.stopPropagation();
  onMenu(id, pointOf(event));
} : undefined);

type EdgesProps = {
  relations: CharacterRelation[];
  at: (id: string) => Place;
  picked: string | null;
  ghost: { from: Frame; to: Place } | null;
  onPick: (id: string) => void;
  onMenu?: MenuFor;
};

// The curves, an invisible wider one under each to click, then the chips over them.
export function RelationEdges({ relations, at, picked, ghost, onPick, onMenu }: EdgesProps): JSX.Element {
  const drawn = relations.map((relation) => ({ relation, line: curve(at(relation.from_id), at(relation.to_id), NODE_W, NODE_H) }));
  const pick = (id: string) => (event: Event) => { event.stopPropagation(); onPick(id); };
  return (
    <>
      <svg class="rel-edges" width="1" height="1" aria-hidden="true">
        <defs><marker id="rel-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" /></marker></defs>
        {drawn.map(({ relation, line }) => <g key={relation.id} class={"rel-edge " + relation.kind + (relation.id === picked ? " on" : "")}>
          <path class="rel-hit" d={line.d} onPointerDown={(e) => e.stopPropagation()} onClick={pick(relation.id)} onContextMenu={menuOn(onMenu, relation.id)} />
          <path class="rel-line" d={line.d} marker-end={hasArrow(relation) ? "url(#rel-arrow)" : undefined} /></g>)}
        {ghost && <GhostLine from={ghost.from} to={ghost.to} />}
      </svg>
      {drawn.map(({ relation, line }) => <button type="button" key={"c" + relation.id} class={"rel-chip" + (relation.id === picked ? " on" : "")}
        style={`left:${line.mx}px;top:${line.my}px`} aria-pressed={relation.id === picked} title={t("open the tie")}
        onPointerDown={(e) => e.stopPropagation()} onClick={pick(relation.id)} onContextMenu={menuOn(onMenu, relation.id)}>{tieChip(relation)}</button>)}
    </>
  );
}

type NodeProps = {
  character: Character;
  place: Place;
  isOn: boolean;
  isMoving: boolean;
  zoom: number;
  onDown: (event: PointerEvent) => void;
  onOpen: () => void;
  onRelate?: ((event: PointerEvent) => void) | null;
  onMenu?: MenuFor;
};

export function CharacterNode({ character, place, isOn, isMoving, zoom, onDown, onOpen, onRelate, onMenu }: NodeProps): JSX.Element {
  const { byId } = useLibrary();
  return (
    <div class={"story-node rel-node" + (isOn ? " on" : "") + (isMoving ? " moving" : "")} role="button" tabIndex={0} data-id={character.id}
      style={`left:${place.x}px;top:${place.y}px;width:${NODE_W}px;height:${NODE_H}px`} onPointerDown={onDown}
      onContextMenu={menuOn(onMenu, character.id)}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onOpen(); } }}>
      <Avatar name={character.name} size="s" src={linkThumb(character.portrait, byId, 96)} />
      <span class="rel-node-name"><b>{character.name}</b><span class="hint">{character.variant_of ? t("variation") : tw(character.role)}</span></span>
      {onRelate && <RelateDot at={{ x: NODE_W, y: NODE_H / 2 }} zoom={zoom} title={t("drag to another character to relate them")} onDown={onRelate} />}
    </div>
  );
}
