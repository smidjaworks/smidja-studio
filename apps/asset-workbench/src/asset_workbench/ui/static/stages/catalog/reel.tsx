// A character's reel (canvas AGq8XE5ZR9MD7tpmjruUWp, R2): every animation of one direction as a tile
// on the left, the chosen one big on the stage beside them, standing on the floor by its lowest
// opaque pixel with the idle faint behind it, so a run that grew a head taller shows at once. A
// dashed line marks the set standing height. All play on one clock; paused, a step moves every
// sprite a frame. The zoom is the stage's, which scrolls inside its own box when a figure is
// bigger. A direction with no file can show the opposite one mirrored; a required one not made is a
// dashed tile to assign. The ways on are slot_menu.tsx's; what shows is worked out in reel_model.ts.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useElementSize } from "../../lib/hooks.js";
import { t, tn } from "../../lib/i18n.js";
import { EmptySlot, EmptyState } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { PlayBar, Sprite, behindClass, useAnims, usePlayback, CHARACTER_ZOOMS } from "../../shared/anim_play.js";
import type { AnimState, Clock } from "../../shared/anim_play.js";
import { underButton, directionsOf } from "../../shared/assign_dialog.js";
import type { Point } from "../../shared/assign_dialog.js";
import { directionText } from "../../shared/catalog_status.js";
import { SlotButtons, useSlotMenu } from "./slot_menu.js";
import type { SlotAt, SlotWays } from "./slot_menu.js";
import { extentOf, facingsOf, groundOf, isOff, offOf, onStageOf, playedOf, stageReadout, stageZoomOf, tileZoomOf } from "./reel_model.js";
import type { Played, Shown } from "./reel_model.js";
import type { Act, CatalogData, CatalogDrawer, Character, CoverageMatrix, OpenSet } from "./state.js";
import { rowOf } from "./variation_model.js";

// What the character shows in every direction, its animations decoded, and what is on the stage.
function useReel(data: CatalogData, matrix: CoverageMatrix, character: Character) {
  const playback = usePlayback("catalog.reel");
  const [isMirroring, setMirroring] = useState(true);
  const [direction, setDirection] = useState<string | null>(null);
  const [typeId, setTypeId] = useState<string | null>(null);
  const row = rowOf(matrix, character.id);
  const types = matrix.anim_types.filter((a) => row && row.cells[a.id] && !row.cells[a.id].not_needed);
  const names = directionsOf(character.directions);
  const standing = character.standing_height || null;
  const facings = row ? facingsOf(data, character, row, types, names, isMirroring) : [];
  const anims = useAnims([...new Set(playedOf(facings).map((x) => x.url))]);
  const { facing, chosen, idle } = onStageOf(facings, direction, typeId);
  const facingAnims = facing ? playedOf([facing]).map((x) => anims[x.url]) : [];
  const off = offOf(facings, types, anims, standing);
  return { character, playback, isMirroring, setMirroring, setDirection, setTypeId, types, names, standing, anims, facing, chosen, idle, facingAnims, off };
}

type Reel = ReturnType<typeof useReel>;

// A shown animation as the slot menu names it: the slot whose file plays, mirrored or not.
const slotAtOf = (character: Character, shown: Played): SlotAt => ({
  typeId: shown.type.id, direction: shown.from, slot: shown.slot,
  label: `${character.name} ${shown.type.name}${shown.from ? " " + directionText(shown.from) : ""}`,
});

// A right-click on what shows a slot opens its menu there.
const menuOn = (ways: SlotWays, at: SlotAt) => (event: MouseEvent): void => {
  event.preventDefault();
  ways.openMenu(at, { x: event.clientX, y: event.clientY });
};

type ReelViewProps = {
  data: CatalogData;
  matrix: CoverageMatrix;
  character: Character;
  act: Act;
  open: (drawer: CatalogDrawer) => void;
  onOpenSet?: OpenSet;
};

export function ReelView({ data, matrix, character, act, open, onOpenSet }: ReelViewProps): JSX.Element {
  const reel = useReel(data, matrix, character);
  const ways = useSlotMenu({ data, character, act, open, onOpenSet });
  const { off, isMirroring, setMirroring } = reel;
  return (
    <div class="cat-section cat-reel">
      <PlayBar playback={reel.playback} zooms={CHARACTER_ZOOMS}
        extra={<>{reel.names.length > 1 && <Switch label={t("mirror a missing side")} checked={isMirroring} onChange={() => setMirroring(!isMirroring)} />}
          <span class="grow"></span>
          {off.length > 0 && <span class="reel-off">{tn(off.length, "{n} off: {list}", "{n} off: {list}", { list: off.join(", ") })}</span>}</>} />
      {reel.types.length === 0
        ? <p class="hint">{t("It requires no animation yet: give it a template under details.")}</p>
        : <div class="reel-view"><div class="reel-body">
            <ReelTiles reel={reel} ways={ways} />
            <ReelStage reel={reel} ways={ways} />
          </div></div>}
      {ways.over}
    </div>
  );
}

type ReelPartProps = { reel: Reel; ways: SlotWays };

// Every animation of the direction, three across; a click puts one on the stage.
function ReelTiles({ reel, ways }: ReelPartProps): JSX.Element {
  const { character, facing, chosen, anims, playback, standing } = reel;
  const zoom = tileZoomOf(extentOf(reel.facingAnims));
  return (
    <div class="reel-tiles" role="group" aria-label={t("animations")}>
      {facing?.shows.map((shown) => (shown.isEmpty
        ? <EmptyTile key={shown.type.id} shown={shown}
            onAssign={(at) => ways.assign({ character, animTypeId: shown.type.id, directions: [facing.direction], at })} />
        : <PlayedTile key={shown.type.id} shown={shown} anim={anims[shown.url]} zoom={zoom} clock={playback.clock} behind={behindClass(playback.behind)}
            standing={standing} isChosen={shown === chosen} onChoose={() => reel.setTypeId(shown.type.id)}
            onMenu={menuOn(ways, slotAtOf(character, shown))} />))}
    </div>
  );
}

type PlayedTileProps = {
  shown: Played;
  anim: AnimState;
  zoom: number;
  clock: Clock;
  behind: string;
  standing: number | null;
  isChosen: boolean;
  onChoose: () => void;
  onMenu: (event: MouseEvent) => void;
};

function PlayedTile({ shown, anim, zoom, clock, behind, standing, isChosen, onChoose, onMenu }: PlayedTileProps): JSX.Element {
  const isWarn = !shown.isMirrored && isOff(shown, anim, standing);
  const title = shown.isMirrored ? t("{side}, mirrored", { side: directionText(shown.from) })
    : isWarn ? t("set to stand {n} px", { n: standing }) : undefined;
  return (
    <button type="button" class={`reel-tile ${behind}${isChosen ? " on" : ""}${shown.isMirrored ? " mirrored" : ""}`}
      aria-pressed={isChosen} aria-label={shown.type.name} title={title} onClick={onChoose} onContextMenu={onMenu}>
      <span class="reel-pic"><Figure shown={shown} anim={anim} zoom={zoom} clock={clock} /></span>
      <span class={"reel-name" + (isWarn ? " warn" : "")}>{shown.type.name}</span>
    </button>
  );
}

type EmptyTileProps = { shown: Extract<Shown, { isEmpty: true }>; onAssign: (at: Point) => void };

// A slot with no file in this direction: required and not made, or linked to nothing.
function EmptyTile({ shown, onAssign }: EmptyTileProps): JSX.Element {
  return (
    <EmptySlot className="reel-empty" icon={IconFilm}
      action={<button type="button" class="btn tonal small" aria-haspopup="menu" onClick={(event) => onAssign(underButton(event))}>{t("assign a sheet…")}</button>}>
      {shown.type.name}<span class={"reel-lack" + (shown.isRequired ? " danger" : "")}>{shown.isRequired ? t("not made") : t("nothing linked")}</span>
    </EmptySlot>
  );
}

type FigureProps = { shown: Played; anim: AnimState; zoom: number; clock: Clock; alt?: string; className?: string };

// An animation standing by its lowest opaque pixel: the clear rows under it go below its box.
function Figure({ shown, anim, zoom, clock, alt = "", className = "" }: FigureProps): JSX.Element {
  const under = anim && anim.box ? (anim.height - 1 - anim.box.bottom) * zoom : 0;
  return (
    <span class={"reel-figure " + className} style={{ bottom: `${-under}px` }}>
      <Sprite url={shown.url} anim={anim} clock={clock} zoom={zoom} mirror={!!shown.isMirrored} alt={alt} />
    </span>
  );
}

// The chosen animation, big: the direction and the ways on over it, its name and readout under it.
function ReelStage({ reel, ways }: ReelPartProps): JSX.Element {
  const { character, playback, names, facing, chosen, idle, anims, standing } = reel;
  const isWarn = !!chosen && !chosen.isMirrored && isOff(chosen, anims[chosen.url], standing);
  return (
    <div class={"reel-stage " + behindClass(playback.behind)}>
      <div class="reel-head">
        {names.length > 1 && <Segmented label={t("direction")} value={facing?.direction} onChange={reel.setDirection}
          options={names.map((name) => [name, directionText(name)])} />}
        <span class="grow"></span>
        {chosen && <SlotButtons shown={slotAtOf(character, chosen)} ways={ways} label={t("edit its frames")} />}
      </div>
      {chosen
        ? <><ReelGround reel={reel} chosen={chosen} ways={ways} />
            <div class="reel-say">
              <b>{chosen.type.name}</b>
              <span class={"mono reel-read" + (isWarn ? " warn" : "")}
                title={isWarn ? t("set to stand {n} px", { n: standing }) : undefined}>{stageReadout(chosen, anims, idle, standing)}</span>
            </div></>
        : <EmptyState icon={IconFilm} title={t("nothing plays here yet")}>{t("Assign a sheet to one of the animations.")}</EmptyState>}
    </div>
  );
}

// The ground scrolls inside the stage when it is bigger: it starts at the middle of the floor.
function useGround(reel: Reel, chosen: Played) {
  const { playback, idle, anims, standing } = reel;
  const scroller = useRef<HTMLDivElement | null>(null);
  const { width, height } = useElementSize(scroller);
  const zoom = stageZoomOf(playback.zoom, extentOf(reel.facingAnims, standing), width, height);
  const ground = groundOf(extentOf([anims[chosen.url], idle && anims[idle.url]], standing), zoom);
  useEffect(() => {
    const element = scroller.current;
    if (!element) return;
    element.scrollLeft = (element.scrollWidth - element.clientWidth) / 2;
    element.scrollTop = element.scrollHeight;
  }, [zoom, ground.width, ground.height]);
  return { scroller, zoom, ground, isMeasured: height > 0 };
}

// The floor, the standing height's dashed line, the idle faint behind and the chosen animation on it.
function ReelGround({ reel, chosen, ways }: ReelPartProps & { chosen: Played }): JSX.Element {
  const { character, playback, idle, anims, standing } = reel;
  const { scroller, zoom, ground, isMeasured } = useGround(reel, chosen);
  const at = slotAtOf(character, chosen);
  return (
    <div class="reel-scroll" ref={scroller}>
      <button type="button" class="reel-ground" aria-label={at.label} title={t("{name}: open the player", { name: at.label })}
        style={{ width: `max(100%, ${ground.width}px)`, height: `max(100%, ${ground.height}px)` }}
        onClick={() => ways.play(at)} onContextMenu={menuOn(ways, at)}>
        <span class="anim-floor"></span>
        {isMeasured && <>
          {standing && <span class="reel-standing" style={{ bottom: `${standing * zoom}px` }}><span class="mono">{standing} px</span></span>}
          {idle && idle !== chosen && <Figure shown={idle} anim={anims[idle.url]} zoom={zoom} clock={playback.clock} className="behind" />}
          <Figure shown={chosen} anim={anims[chosen.url]} zoom={zoom} clock={playback.clock} alt={at.label} />
        </>}
      </button>
    </div>
  );
}
