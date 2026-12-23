// A map of characters and the ties between them (TODO canvas 2026-11-17, R1 and R2): each
// character a card (portrait, name, role) on the shared pan-and-zoom plane (shared/plane.ts), each
// tie a curve drawn by its kind (family solid, friend dotted, rival and enemy dashed, mentor and
// serves with an arrow; both ways no arrow and ⇄ on its chip). The catalog's relations tab draws
// every character on its map, a character's relations view only her and her ties: both are this
// component. Where the nodes stand is the caller's (`places`); a drag tells `onMoved`.
//
// The relations tab works it like a board (TODO canvas 2026-11-20, R1-R3): with `onRelate` each
// card has the board's relate dot, dragged onto another card; with `onSelect` a shift-drag draws
// the board's box and the cards selected move together; `onEdgeMenu` and `onNodeMenu` are the
// right-clicks; `onDropCharacter` takes a character dragged in from the cast list
// (`CAST_DRAG`); `hasMinimap` draws the board's minimap in the corner.

import type { JSX } from "preact";
import { useEffect } from "../../vendor/hooks.module.js";
import { inside, usePlane } from "../../shared/plane.js";
import type { Place } from "../../shared/plane.js";
import { DragBox } from "../../shared/plane_parts.js";
import { Minimap } from "../../shared/minimap.js";
import { classes } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { GAP, NODE_H, NODE_W } from "./relation_model.js";
import { CharacterNode, RelationEdges } from "./relation_graph_parts.js";
import type { CharacterRelation } from "../../shared/relation_kinds.js";
import type { Character } from "./state.js";

// The kind of a cast row's drag (relation_cast.tsx): a character's id.
export const CAST_DRAG = "application/x-smidja-character";

export type RelationGraphProps = {
  characters: Character[];
  places: Map<string, Place>;
  relations: CharacterRelation[];
  picked?: string | null;
  centre?: string | null;
  fitKey?: string;
  label: string;
  className?: string;
  hint?: string;
  hasMinimap?: boolean;
  selection?: ReadonlySet<string>;
  onSelect?: (ids: ReadonlySet<string>) => void;
  onRelate?: (from: string, to: string, at: Place) => void;
  onEdgeMenu?: (id: string, at: Place) => void;
  onNodeMenu?: (id: string, at: Place) => void;
  onDropCharacter?: (id: string, place: Place, onto: string | null, at: Place) => void;
  onPickEdge: (id: string) => void;
  onPickNode?: (id: string) => void;
  onMoved?: (id: string, x: number, y: number) => unknown;
  onClear?: () => void;
};

function useRelationPlane(props: RelationGraphProps) {
  return usePlane({
    nodes: props.characters.map((c) => c.id),
    placeOf: (id) => props.places.get(id) ?? { x: 0, y: 0 },
    node: { w: NODE_W, h: NODE_H },
    pad: { x: GAP, y: GAP },
    selection: props.selection,
    onSelect: props.onSelect,
    onRelate: props.onRelate,
    onMoved: (id, x, y) => props.onMoved?.(id, x, y),
    onPick: (id) => props.onPickNode?.(id),
    onClear: () => props.onClear?.(),
  });
}

type Plane = ReturnType<typeof useRelationPlane>;

// A character dragged in from the cast: let go on the plane it stands there; on a card, beside it.
function castDrop(props: RelationGraphProps, plane: Plane) {
  if (!props.onDropCharacter) return {};
  const onDragOver = (e: DragEvent) => { if (e.dataTransfer?.types.includes(CAST_DRAG)) e.preventDefault(); };
  const onDrop = (e: DragEvent) => {
    const id = e.dataTransfer?.getData(CAST_DRAG);
    if (!id) return;
    e.preventDefault();
    const p = plane.toPlane(e);
    const onto = props.characters.find((c) => c.id !== id && inside(p, { ...plane.at(c.id), w: NODE_W, h: NODE_H }));
    const place = onto ? { x: plane.at(onto.id).x + NODE_W + GAP, y: plane.at(onto.id).y } : { x: p.x - NODE_W / 2, y: p.y - NODE_H / 2 };
    props.onDropCharacter?.(id, place, onto?.id ?? null, { x: e.clientX, y: e.clientY });
  };
  return { onDragOver, onDrop };
}

export function RelationGraph(props: RelationGraphProps): JSX.Element {
  const { characters, fitKey = "", label, className = "", selection } = props;
  const plane = useRelationPlane(props);
  useEffect(() => { plane.fit(); }, [fitKey, characters.length]);
  const { view, at, ghost } = plane;
  const ghostLine = ghost ? { from: { ...at(ghost.from), w: NODE_W, h: NODE_H }, to: ghost.to } : null;
  const isOn = (id: string) => id === props.centre || !!selection?.has(id) || ghost?.over === id;
  return (
    <div class={classes("story-plane rel-plane", className)} ref={plane.planeRef} {...plane.planeProps} {...castDrop(props, plane)} role="group" aria-label={label}>
      <div class="story-plane-in" style={`transform:translate(${view.x}px, ${view.y}px) scale(${view.zoom})`}>
        <RelationEdges relations={props.relations} at={at} picked={props.picked ?? null} ghost={ghostLine} onPick={props.onPickEdge} onMenu={props.onEdgeMenu} />
        {characters.map((c) => <CharacterNode key={c.id} character={c} place={at(c.id)} isOn={isOn(c.id)} zoom={view.zoom}
          isMoving={!!plane.moving?.ids.includes(c.id)} onDown={(e) => plane.nodeDown(e, c.id)} onOpen={() => props.onPickNode?.(c.id)}
          onRelate={props.onRelate ? (e) => plane.relateDown(e, c.id) : null} onMenu={props.onNodeMenu} />)}
        {plane.box && <DragBox frame={plane.box} />}
      </div>
      {props.hint && <span class="story-plane-hint">{props.hint}</span>}
      {props.hasMinimap && <Minimap frames={characters.map((c) => ({ id: c.id, kind: "card", ...at(c.id), w: NODE_W, h: NODE_H }))}
        view={view} size={plane.size} label={t("the whole map")} onView={plane.setView} />}
    </div>
  );
}
