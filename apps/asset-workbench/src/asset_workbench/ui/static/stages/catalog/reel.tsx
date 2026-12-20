// A character's reel (canvas C, all on one floor): a floor strip per direction it has, every one of
// its animations side by side on it at one zoom, a file's pixel a game pixel, each standing by its
// lowest opaque pixel, so a run that grew a head taller than the idle shows at once. A dashed line
// marks the set standing height; an animation more than a tenth off it says so. All play on one
// clock; paused, a step moves every sprite a frame. A direction with no file can show the opposite
// one mirrored (left for right); a required one not made is an empty slot to assign. A click opens
// the player; *open in the scene →* takes the animation to compose's scene step as its base. The layout
// is worked out in reel_model.ts.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconArrowRight, IconFilm, IconFolder, IconLayers, IconPlay } from "../../ui/icons.js";
import { ContextMenu } from "../../ui/menus.js";
import { Switch } from "../../ui/toggles.js";
import { PlayBar, Sprite, behindClass, standsOff, useAnims, usePlayback } from "../../shared/anim_play.js";
import type { AnimState, Clock } from "../../shared/anim_play.js";
import { DIRECTIONS, underButton, useAssign } from "../../shared/assign_dialog.js";
import { directionText } from "../../shared/catalog_status.js";
import { SlotPlayer, sceneOf } from "./slot_player.js";
import type { SceneWay } from "./slot_player.js";
import { useLibrary } from "./portrait.js";
import { EMPTY, FLOOR, layoutOf, offOf, playedOf, stripsOf } from "./reel_model.js";
import type { Played, ReelLayout, Shown, Strip } from "./reel_model.js";
import type { Act, CatalogAnimation, CatalogData, CatalogDrawer, Character, CoverageMatrix, OpenSet } from "./state.js";
import { rowOf } from "./variation_model.js";
import { animReadout } from "./sides_model.js";

type Point = { x: number; y: number };
type Playing = { typeId: string; direction: string };
type Menu = Playing & { at: Point; slot: CatalogAnimation | undefined; label: string };

// The strips, their animations decoded, their layout, and what stands off.
function useReel(data: CatalogData, matrix: CoverageMatrix, character: Character, isMirroring: boolean) {
  const playback = usePlayback("catalog.reel");
  const row = rowOf(matrix, character.id);
  const types = matrix.anim_types.filter((a) => row && row.cells[a.id] && !row.cells[a.id].not_needed);
  const names = DIRECTIONS[character.directions] || [""];
  const standing = character.standing_height || null;
  const strips = row ? stripsOf(data, character, row, types, names, isMirroring) : [];
  const urls = [...new Set(playedOf(strips).map((x) => x.url))];
  const anims = useAnims(urls);
  const layout = layoutOf(strips, types, anims, playback.zoom, standing);
  const off = offOf(strips, types, anims, standing);
  return { playback, types, standing, strips, anims, layout, off };
}

type Reel = ReturnType<typeof useReel>;

// The right-click menu on a sprite: what it offers and what a pick does.
function useReelMenu(character: Character, act: Act, open: (drawer: CatalogDrawer) => void, onOpenSet?: OpenSet) {
  const [menu, setMenu] = useState<Menu | null>(null);
  const [playing, setPlaying] = useState<Playing | null>(null);
  const { dialog, assign } = useAssign(act);
  const { byId } = useLibrary();
  const toScene = (scene: SceneWay) => { if (scene.lineage && onOpenSet) onOpenSet(scene.lineage, "compose"); };
  const itemsOf = (shown: Menu): MenuItem[] => {
    const scene = sceneOf(shown.slot, byId);
    return [
      { id: "play", label: t("open the player"), icon: <IconPlay size="md" /> },
      ...(onOpenSet ? [{ id: "scene", label: t("open in the scene →"), icon: <IconLayers size="md" />, disabled: !scene.lineage, desc: scene.why || "" }] : []),
      "divider",
      { id: "slot", label: t("open the slot"), icon: <IconArrowRight size="md" /> },
      { id: "assign", label: t("assign another file…"), icon: <IconFolder size="md" /> },
    ];
  };
  const pick = (shown: Menu, id: string) => {
    if (id === "play") setPlaying({ typeId: shown.typeId, direction: shown.direction });
    else if (id === "scene") toScene(sceneOf(shown.slot, byId));
    else if (id === "slot") open({ kind: "cell", ownerId: character.id, typeId: shown.typeId });
    else if (id === "assign") assign({ character, animTypeId: shown.typeId, directions: [shown.direction] });
  };
  return { menu, setMenu, playing, setPlaying, dialog, assign, byId, toScene, itemsOf, pick };
}

type ReelMenu = ReturnType<typeof useReelMenu>;

type ReelViewProps = {
  data: CatalogData;
  matrix: CoverageMatrix;
  character: Character;
  act: Act;
  open: (drawer: CatalogDrawer) => void;
  onOpenSet?: OpenSet;
};

export function ReelView({ data, matrix, character, act, open, onOpenSet }: ReelViewProps): JSX.Element {
  const [isMirroring, setMirroring] = useState(true);
  const reel = useReel(data, matrix, character, isMirroring);
  const menus = useReelMenu(character, act, open, onOpenSet);
  const { menu, playing } = menus;
  const { off } = reel;
  return (
    <div class="cat-section cat-reel stack">
      <PlayBar playback={reel.playback} zooms={["fit", 1, 2, 3, 4]}
        extra={<><Switch label={t("mirror a missing side")} checked={isMirroring} onChange={() => setMirroring(!isMirroring)} />
          <span class="grow"></span>
          {off.length > 0 && <span class="reel-off">{tn(off.length, "{n} off: {list}", "{n} off: {list}", { list: off.join(", ") })}</span>}</>} />
      {reel.types.length === 0
        ? <p class="hint">{t("It requires no animation yet: give it a template under details.")}</p>
        : <div class="anim-scroll"><div class="reel-floors">
            {reel.strips.map((strip) => <ReelStrip key={"d" + strip.direction} strip={strip} reel={reel} character={character}
              menus={menus} onOpenSet={onOpenSet} />)}
          </div></div>}
      <p class="hint">{t("Every animation of the character on one floor at one zoom, standing by its lowest opaque pixel, on one clock. A click opens the player.")}</p>
      {menus.dialog}
      {menu && <ContextMenu at={menu.at} label={menu.label} items={menus.itemsOf(menu)} onPick={(id) => menus.pick(menu, id)}
        onClose={() => menus.setMenu(null)} />}
      {playing && <SlotPlayer data={data} character={character} typeId={playing.typeId} direction={playing.direction}
        act={act} open={open} onOpenSet={onOpenSet} onClose={() => menus.setPlaying(null)} />}
    </div>
  );
}

type ReelStripProps = { strip: Strip; reel: Reel; character: Character; menus: ReelMenu; onOpenSet?: OpenSet };

// One direction's floor: the standing line and a column per anim type.
function ReelStrip({ strip, reel, character, menus, onOpenSet }: ReelStripProps): JSX.Element {
  const { layout, standing } = reel;
  const side = directionText(strip.direction) || t("one direction");
  const labelOf = (shown: Shown) => `${character.name} ${shown.type.name}${strip.direction ? " " + directionText(strip.direction) : ""}`;
  return (
    <div class="reel-strip" role="group" aria-label={side}>
      <span class="reel-side" style={{ paddingBottom: `${FLOOR}px` }}>{side}</span>
      <div class={"reel-floor " + behindClass(reel.playback.behind)} style={{ height: `${layout.high + FLOOR}px` }}>
        <span class="anim-floor" style={{ bottom: `${FLOOR}px` }}></span>
        {standing && <span class="reel-standing" style={{ bottom: `${FLOOR + standing * layout.zoom}px` }}>
          <span class="mono">{standing} px</span></span>}
        {strip.shows.map((shown) => (shown.isEmpty
          ? <ReelEmpty key={shown.type.id} shown={shown} width={layout.wide[shown.type.id]} high={layout.high}
              onAssign={(at) => menus.assign({ character, animTypeId: shown.type.id, directions: [strip.direction], at })} />
          : <ReelSprite key={shown.type.id} shown={shown} label={labelOf(shown)} anim={reel.anims[shown.url]} layout={layout}
              clock={reel.playback.clock} standing={standing} scene={shown.isMirrored ? null : sceneOf(shown.slot, menus.byId)}
              onPlay={() => menus.setPlaying({ typeId: shown.type.id, direction: shown.from })}
              onMenu={(at) => menus.setMenu({ at, typeId: shown.type.id, direction: shown.from, slot: shown.slot, label: labelOf(shown) })}
              onScene={onOpenSet ? menus.toScene : null} />))}
      </div>
    </div>
  );
}

type ReelSpriteProps = {
  shown: Played;
  label: string;
  anim: AnimState;
  layout: ReelLayout;
  clock: Clock;
  standing: number | null;
  scene: SceneWay | null;
  onPlay: () => void;
  onMenu: (at: Point) => void;
  onScene: ((scene: SceneWay) => void) | null;
};

// An animation on the floor, standing by its lowest opaque pixel, with its name and readout below.
function ReelSprite({ shown, label, anim, layout, clock, standing, scene, onPlay, onMenu, onScene }: ReelSpriteProps): JSX.Element {
  const { zoom } = layout;
  // Stands on the floor by its lowest opaque pixel: the clear rows under it go below the line.
  const under = anim && anim.box ? (anim.height - 1 - anim.box.bottom) * zoom : 0;
  const isWarn = !shown.isMirrored && !!shown.type.loops && standsOff(anim, standing);
  const handleMenu = (event: MouseEvent) => { event.preventDefault(); onMenu({ x: event.clientX, y: event.clientY }); };
  return (
    <div class={"reel-col" + (shown.isMirrored ? " mirrored" : "")} style={{ width: `${layout.wide[shown.type.id]}px` }}>
      <button type="button" class="reel-sprite" aria-label={label} title={t("{name}: open the player", { name: label })}
        style={{ marginBottom: `${-under}px` }} onClick={onPlay} onContextMenu={handleMenu}>
        <Sprite url={shown.url} anim={anim} clock={clock} zoom={zoom} mirror={!!shown.isMirrored} alt={label} />
      </button>
      <div class="reel-say" style={{ height: `${FLOOR}px` }}>
        <b>{shown.type.name}</b>
        {shown.isMirrored
          ? <span class="mono reel-read">{t("{side}, mirrored", { side: directionText(shown.from) })}</span>
          : <span class={"mono reel-read" + (isWarn ? " warn" : "")}
              title={isWarn ? t("set to stand {n} px", { n: standing }) : undefined}>{animReadout(anim)}</span>}
        {scene && onScene && <button type="button" class="btn text small reel-scene" disabled={!scene.lineage}
          title={scene.lineage ? t("open its sheet's set in the scene step, with this animation as the base") : scene.why}
          onClick={() => onScene(scene)}>{t("open in the scene →")}</button>}
      </div>
    </div>
  );
}

type ReelEmptyProps = { shown: Extract<Shown, { isEmpty: true }>; width: number; high: number; onAssign: (at: Point) => void };

// A slot with no file in this direction: required and not made, or linked to nothing.
function ReelEmpty({ shown, width, high, onAssign }: ReelEmptyProps): JSX.Element {
  return (
    <div class="reel-col" style={{ width: `${width}px` }}>
      <EmptySlot className="reel-empty" icon={IconFilm} style={{ height: `${Math.min(EMPTY, high - 12)}px` }}
        action={<button type="button" class="btn tonal small" aria-haspopup="menu" onClick={(event) => onAssign(underButton(event))}>{t("assign a sheet…")}</button>}>
        {shown.isRequired ? t("not made") : t("nothing linked")}</EmptySlot>
      <div class="reel-say" style={{ height: `${FLOOR}px` }}>
        <b>{shown.type.name}</b>
        <span class={"mono reel-read" + (shown.isRequired ? " danger" : "")}>{shown.isRequired ? t("required") : t("no file")}</span>
      </div>
    </div>
  );
}
