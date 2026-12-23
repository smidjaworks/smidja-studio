// A character's sides (canvas 2026-10-29, sides A): one animation, every direction the character
// faces, each placed where it faces and all on one clock, laid out as the game is seen (game ›
// about): one floor with left and right for a side view, a square seen from above for top-down, a
// diamond for isometric (with no view set, two directions read as a side view). A side with no file
// can show the opposite one mirrored and dimmed; a missing one is an empty slot to assign, and
// *make the missing sides…* opens the cell, whose drawer makes them from a side it has. Beside it, a
// line per side says what it shows. A click opens the player. The layout is sides_model.ts's.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { PlayBar, Sprite, behindClass, useAnims, usePlayback, CHARACTER_ZOOMS } from "../../shared/anim_play.js";
import type { Anim, AnimState, Clock } from "../../shared/anim_play.js";
import { underButton, useAssign, directionsOf } from "../../shared/assign_dialog.js";
import type { Point } from "../../shared/assign_dialog.js";
import { directionText } from "../../shared/catalog_status.js";
import { layoutOf } from "../../shared/game_view.js";
import type { Layout, View } from "../../shared/game_view.js";
import { SlotPlayer } from "./slot_player.js";
import { SAY, listedOf, placeOf, readoutOf, sideName, sidesOf, sizeOf } from "./sides_model.js";
import type { Side, SidesSize } from "./sides_model.js";
import type { Act, AnimType, CatalogData, CatalogDrawer, Character, CoverageMatrix, OpenSet } from "./state.js";
import { rowOf } from "./variation_model.js";

// The animation shown, its sides decoded, and how big they stand.
function useSides(data: CatalogData, matrix: CoverageMatrix, character: Character, isMirroring: boolean) {
  const playback = usePlayback("catalog.sides");
  const row = rowOf(matrix, character.id);
  const types = matrix.anim_types.filter((a) => row && row.cells[a.id] && !row.cells[a.id].not_needed);
  const [picked, setPicked] = useState<string | null>(null);
  const type = types.find((a) => a.id === picked) || types.find((a) => a.loops) || types[0] || null;
  const names = directionsOf(character.directions);
  const view: View | null = data.game ? data.game.view : null;
  const layout = layoutOf(view, names.length);
  const sides = type && row ? sidesOf(data, character, row, type, names, isMirroring) : [];
  const urls = [...new Set(sides.flatMap((side) => (side.isEmpty ? [] : [side.url])))];
  const anims = useAnims(urls);
  const known = urls.map((url) => anims[url]).filter((anim): anim is Anim => !!anim);
  const size = sizeOf(known, playback.zoom);
  return { playback, types, type, setPicked, names, view, layout, sides, anims, size };
}

type Sides = ReturnType<typeof useSides>;

type SidesViewProps = {
  data: CatalogData;
  matrix: CoverageMatrix;
  character: Character;
  act: Act;
  open: (drawer: CatalogDrawer) => void;
  onOpenSet?: OpenSet;
};

export function SidesView({ data, matrix, character, act, open, onOpenSet }: SidesViewProps): JSX.Element {
  const [isMirroring, setMirroring] = useState(true);
  const { dialog, assign } = useAssign(act);
  const [playing, setPlaying] = useState<{ direction: string } | null>(null);
  const sides = useSides(data, matrix, character, isMirroring);
  const { types, type, layout } = sides;
  const missing = sides.sides.filter((side) => side.isEmpty).length;
  const extra = <SidesExtra isMirroring={isMirroring} missing={missing} onMirror={() => setMirroring(!isMirroring)}
    onMake={() => { if (type) open({ kind: "cell", ownerId: character.id, typeId: type.id }); }} />;
  return (
    <div class="cat-section cat-sides">
      {types.length > 1 && <Segmented label={t("animation")} value={type && type.id} onChange={sides.setPicked}
        options={types.map((a): Segment => [a.id, a.name])} />}
      <PlayBar playback={sides.playback} zooms={CHARACTER_ZOOMS} extra={extra} />
      {!type
        ? <p class="hint">{t("It requires no animation yet: give it a template under details.")}</p>
        : <div class="sides-body">
            <div class="anim-scroll sides-stage"><SidesStage sides={sides} type={type} character={character}
              onPlay={(direction) => setPlaying({ direction })}
              onAssign={(direction, at) => assign({ character, animTypeId: type.id, directions: [direction], at })} /></div>
            <SidesList sides={sides.sides} />
          </div>}
      <p class="hint">{layout === "floor"
        ? t("A side view: the character faces left and right on one floor, on one clock. Set how the game is seen under game › about. A click opens the player.")
        : t("Every side the character faces, placed where it faces, on one clock. Set how the game is seen under game › about. A click opens the player.")}</p>
      {dialog}
      {playing && type && <SlotPlayer data={data} character={character} typeId={type.id} direction={playing.direction}
        act={act} open={open} onOpenSet={onOpenSet} onClose={() => setPlaying(null)} />}
    </div>
  );
}

type SidesExtraProps = { isMirroring: boolean; missing: number; onMirror: () => void; onMake: () => void };

// The play bar's extras: the mirror switch, and what is missing with the way to make it.
function SidesExtra({ isMirroring, missing, onMirror, onMake }: SidesExtraProps): JSX.Element {
  return (
    <>
      <Switch label={t("mirror a missing side")} checked={isMirroring} onChange={onMirror} />
      <span class="grow"></span>
      {missing > 0 && <><span class="sides-missing">{tn(missing, "{n} side missing", "{n} sides missing")}</span>
        <button type="button" class="btn tonal small" title={t("open the slot, whose drawer makes the missing sides from one it has")}
          onClick={onMake}>{t("make the missing sides…")}</button></>}
    </>
  );
}

type SidesStageProps = {
  sides: Sides;
  type: AnimType;
  character: Character;
  onPlay: (direction: string) => void;
  onAssign: (direction: string, at: Point) => void;
};

// The sides laid out as the game is seen: one floor, or a compass of cells around the animation's name.
function SidesStage({ sides, type, character, onPlay, onAssign }: SidesStageProps): JSX.Element {
  const { layout, size, names, playback } = sides;
  const cells = sides.sides.map((side) => <SideCell side={side} anim={side.isEmpty ? null : sides.anims[side.url]} size={size}
    clock={playback.clock} label={`${character.name} ${type.name}${side.direction ? " " + directionText(side.direction) : ""}`}
    place={placeOf(side.direction, layout, names.length)} onPlay={onPlay} onAssign={onAssign} />);
  if (layout === "floor") {
    return (
      <div class={"sides-floor " + behindClass(playback.behind)}>
        <span class="anim-floor" style={{ bottom: `${SAY}px` }}></span>
        {cells}
      </div>
    );
  }
  return <SidesCompass layout={layout} size={size} span={layout === "diamond" && names.length === 8 ? 5 : 3}
    behind={behindClass(playback.behind)} name={type.name} view={sides.view}>{cells}</SidesCompass>;
}

type SidesCompassProps = { layout: Layout; size: SidesSize; span: number; behind: string; name: string; view: View | null; children: Children };

// The sides on a grid seen from above, the animation's name in the middle.
function SidesCompass({ layout, size, span, behind, name, view, children }: SidesCompassProps): JSX.Element {
  const middle = String((span + 1) / 2);
  return (
    <div class={"sides-compass " + layout + " " + behind}
      style={{ gridTemplateColumns: `repeat(${span}, ${size.wide}px)`, gridTemplateRows: `repeat(${span}, ${size.high + SAY}px)` }}>
      <span class="sides-ground" aria-hidden="true"></span>
      <span class="sides-centre" style={{ gridColumn: middle, gridRow: middle }}>
        <b>{name}</b><span class="hint">{view === "isometric" ? t("isometric") : t("seen from above")}</span>
      </span>
      {children}
    </div>
  );
}

type SideCellProps = {
  side: Side;
  anim: AnimState;
  size: SidesSize;
  clock: Clock;
  label: string;
  place: { gridColumn?: string; gridRow?: string };
  onPlay: (direction: string) => void;
  onAssign: (direction: string, at: Point) => void;
};

// One side: its sprite standing by its lowest opaque pixel, or an empty slot, with its name and readout.
function SideCell({ side, anim, size, clock, label, place, onPlay, onAssign }: SideCellProps): JSX.Element {
  const { zoom, high, wide } = size;
  const under = anim && anim.box ? (anim.height - 1 - anim.box.bottom) * zoom : 0;
  const body = side.isEmpty
    ? <EmptySlot className="sides-empty" icon={IconFilm} style={{ height: `${Math.min(96, high - 8)}px` }}
        action={<button type="button" class="btn tonal small"
          aria-haspopup="menu" onClick={(event) => onAssign(side.direction, underButton(event))}>{t("assign a sheet…")}</button>}>
        {side.isRequired ? t("not made") : t("nothing linked")}</EmptySlot>
    : <button type="button" class="sides-sprite" aria-label={label}
        title={t("{name}: open the player", { name: label })} style={{ marginBottom: `${-under}px` }}
        onClick={() => onPlay(side.from)}>
        <Sprite url={side.url} anim={anim} clock={clock} zoom={zoom} mirror={!!side.isMirrored} alt={label} />
      </button>;
  return (
    <div class={"sides-cell" + (!side.isEmpty && side.isMirrored ? " mirrored" : "")} role="group" aria-label={sideName(side.direction)}
      style={{ width: `${wide}px`, ...place }}>
      <div class="sides-stand" style={{ height: `${high}px` }}>{body}</div>
      <div class="sides-say" style={{ height: `${SAY}px` }}>
        <b>{sideName(side.direction)}</b>
        <span class={"mono sides-read" + (side.isEmpty && side.isRequired ? " danger" : "")}>{readoutOf(side, anim)}</span>
      </div>
    </div>
  );
}

type SidesListProps = { sides: Side[] };

// A line per side, beside the stage: what it shows.
function SidesList({ sides }: SidesListProps): JSX.Element {
  return (
    <ul class="sides-list" aria-label={t("every side")}>
      {sides.map((side) => <li key={"d" + side.direction}>
        <span class="sides-list-name">{sideName(side.direction)}</span>
        <span class={"mono sides-read" + (side.isEmpty && side.isRequired ? " danger" : "")}>{listedOf(side)}</span>
      </li>)}
    </ul>
  );
}
