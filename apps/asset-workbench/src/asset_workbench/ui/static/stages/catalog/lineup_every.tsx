// The line-up's "every animation" view: one floor per anim type the cast requires or has, a column
// per character, all at one zoom, so a short walk or a fast imp stands out down a column or across
// a row. A click on a sprite opens the player; on an empty cell, the slot.

import type { JSX } from "preact";
import { t, tw } from "../../lib/i18n.js";
import { EmptySlot, EmptyState } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { PlayBar, Sprite, behindClass, CHARACTER_ZOOMS } from "../../shared/anim_play.js";
import type { AnimState, Playback } from "../../shared/anim_play.js";
import { HEAD, ROW_FLOOR, everyRowsOf } from "./lineup_model.js";
import type { EveryCell, EveryRow, GridRow, Member } from "./lineup_model.js";
import { LineupHead } from "./lineup_head.js";
import type { CatalogDrawer, Character } from "./state.js";

type Columns = { gridTemplateColumns: string };

export type EveryAnimationProps = {
  grid: GridRow[];
  members: Character[];
  animOf: (member: Member) => AnimState;
  zoom: number;
  scaleOf: (anim: AnimState) => number;
  playback: Playback;
  onPlay: (character: Character, typeId: string, direction: string) => void;
  open: (drawer: CatalogDrawer) => void;
  tools: Children;
  extra: Children;
};

// Every animation: a floor per anim type down, a character per column across.
export function EveryAnimation({ grid, members, animOf, scaleOf, playback, onPlay, open, tools, extra }: EveryAnimationProps): JSX.Element {
  const rows = everyRowsOf(grid, members, animOf);
  const off = rows.reduce((n, row) => n + row.cells.filter((cell) => cell.isOff).length, 0);
  const wide = Math.max(110, ...rows.flatMap((row) => row.cells.map((cell) => (cell.anim ? cell.anim.width * scaleOf(cell.anim) + 20 : 0))));
  const columns: Columns = { gridTemplateColumns: `${HEAD}px repeat(${Math.max(1, members.length)}, minmax(${Math.ceil(wide)}px, 1fr))` };

  return (
    <>
      <LineupHead hint={t("every animation, every character, one floor per animation")} tools={tools} off={off} />
      <PlayBar playback={playback} zooms={CHARACTER_ZOOMS} extra={extra} />
      {rows.length === 0
        ? <EmptyState className="cat-empty" icon={IconFilm} title={t("no animation required yet")}>{t("The cast requires no animation yet: give its characters a template.")}</EmptyState>
        : <div class="anim-scroll"><div class="lineup-grid" role="table" aria-label={t("every animation")}>
          <div class="lineup-grid-head" role="row" style={columns}>
            <span role="columnheader"></span>
            {members.map((character) => <div key={character.id} role="columnheader" class="lineup-name">
              <b>{character.name}</b>
              <span class="hint">{character.standing_height ? t("{role} · set {n} px", { role: tw(character.role), n: character.standing_height }) : tw(character.role)}</span>
            </div>)}
          </div>
          {rows.map((row) => <EveryFloor key={row.type.id} row={row} columns={columns} scaleOf={scaleOf} playback={playback}
            onPlay={onPlay} open={open} />)}
        </div></div>}
      {rows.length > 0 && <p class="hint">{t("One floor per animation type in the cast's templates, at one zoom: a walk shorter than its own idle, or an imp that runs twice as fast as the rest, stands out down a column or across a row. A dashed cell is not made; a click opens the slot.")}</p>}
    </>
  );
}

type EveryFloorProps = {
  row: EveryRow;
  columns: Columns;
  scaleOf: (anim: AnimState) => number;
  playback: Playback;
  onPlay: (character: Character, typeId: string, direction: string) => void;
  open: (drawer: CatalogDrawer) => void;
};

// One anim type's floor: its name and how many are made, then a cell per character.
function EveryFloor({ row, columns, scaleOf, playback, onPlay, open }: EveryFloorProps): JSX.Element {
  const needed = row.cells.filter((cell) => cell.cell);
  const made = needed.filter((cell) => cell.shows).length;
  const high = Math.max(84, ...row.cells.map((cell) => (cell.anim && cell.anim.box ? (cell.anim.box.bottom + 1) * scaleOf(cell.anim) : 0))) + 12;
  return (
    <div class={"lineup-row " + behindClass(playback.behind)} role="row" aria-label={row.type.name} style={columns}>
      <span class="anim-floor" style={{ bottom: `${ROW_FLOOR}px`, left: `${HEAD}px` }}></span>
      <div class="lineup-row-head" role="rowheader">
        <b>{row.type.name}</b>
        <span class={"mono " + (made === 0 && needed.length ? "lineup-none" : "hint")}>{t("{k} of {n}", { k: made, n: needed.length })}</span>
      </div>
      {row.cells.map((cell) => <EveryCellView key={cell.character.id} cell={cell} typeName={row.type.name} high={high}
        scale={scaleOf(cell.anim)} playback={playback}
        onPlay={(direction) => onPlay(cell.character, row.type.id, direction)}
        onOpen={() => open({ kind: "cell", ownerId: cell.character.id, typeId: row.type.id })} />)}
    </div>
  );
}

type EveryCellViewProps = {
  cell: EveryCell;
  typeName: string;
  high: number;
  scale: number;
  playback: Playback;
  onPlay: (direction: string) => void;
  onOpen: () => void;
};

// A character's cell on a floor: its sprite and readout, or a dashed slot that opens the slot.
function EveryCellView({ cell, typeName, high, scale: z, playback, onPlay, onOpen }: EveryCellViewProps): JSX.Element {
  const label = `${cell.character.name} ${typeName}`;
  const { shows, anim } = cell;
  if (!shows) {
    return (
      <div role="cell" class="lineup-cell" style={{ height: `${high + ROW_FLOOR}px` }}>
        <button type="button" class="lineup-ghost" aria-label={t("{what}: open the slot", { what: label })}
          onClick={onOpen}>
          <EmptySlot icon={null} className="lineup-ghost-slot">{cell.cell && cell.cell.required ? t("required") : t("not in template")}</EmptySlot>
        </button>
      </div>
    );
  }
  const under = anim && anim.box ? (anim.height - 1 - anim.box.bottom) * z : 0;
  return (
    <div role="cell" class="lineup-cell" style={{ height: `${high + ROW_FLOOR}px` }}>
      <button type="button" class="anim-actor" aria-label={label} title={t("{what}: open the player", { what: label })}
        onClick={() => onPlay(shows.direction)}>
        <span style={{ marginBottom: `${ROW_FLOOR - under}px` }}>
          <Sprite url={shows.ref} anim={anim} clock={playback.clock} zoom={z} mirror={shows.mirrored} alt={label} />
        </span>
      </button>
      {anim && <span class={"lineup-say mono" + (cell.isOff ? " off" : "")}>{cell.stands ? `${cell.stands} px · ` : ""}{anim.fps}</span>}
    </div>
  );
}
