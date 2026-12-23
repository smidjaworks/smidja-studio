// The line-up's "one animation" view, the height check: every character doing one anim type on
// one floor, each standing by its lowest opaque pixel, a dashed line at a set standing height and
// a bracket from the measured top with the difference; the one table beside says how tall each stands,
// how tall it is set, its fps and frames, what is off, and sets the standing height from the file.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { PlayBar, Sprite, behindClass, CHARACTER_ZOOMS } from "../../shared/anim_play.js";
import type { Anim, AnimState, Playback } from "../../shared/anim_play.js";
import { underButton, directionsOf } from "../../shared/assign_dialog.js";
import type { Point } from "../../shared/assign_dialog.js";
import { directionText } from "../../shared/catalog_status.js";
import * as api from "../../lib/api.js";
import { FLOOR, linesOf, median, signed } from "./lineup_model.js";
import type { Line, Member } from "./lineup_model.js";
import { LineupHead } from "./lineup_head.js";
import { DataTable, oneGroup } from "../../ui/data_table.js";
import type { Column } from "../../ui/data_table.js";
import type { Act, AnimType, CatalogData, Character } from "./state.js";

type Assign = (ask: { character: Character; animTypeId?: string; directions?: string[] | null; at?: Point }) => void;
type Columns = { gridTemplateColumns: string };

export type HeightCheckProps = {
  data: CatalogData;
  cast: Member[];
  typeId: string | undefined;
  facing: string;
  size: string;
  animOf: (member: Member) => AnimState;
  zoom: number;
  scaleOf: (anim: AnimState) => number;
  tallest: number;
  playback: Playback;
  onPlay: (character: Character, typeId: string, direction: string) => void;
  act: Act;
  assign: Assign;
  tools: Children;
  extra: Children;
};

// How high the floor stands, how wide each column is, and the ruler's marks.
function floorOf(lines: Line[], scaleOf: (anim: AnimState) => number, size: string, tallest: number) {
  const high = Math.max(160, ...lines.map((line) => {
    if (!line.anim || !line.anim.box) return 0;
    const z = scaleOf(line.anim);
    // The file's top over the floor, and the set height's line with room for it.
    return Math.max((line.anim.box.bottom + 1) * z, (line.set || 0) * z + 12);
  })) + 24;
  // Every column as wide as the widest sprite and its bracket, so the names line up under them.
  const wide = Math.max(130, ...lines.map((line) => (line.anim ? line.anim.width * scaleOf(line.anim) + 80 : 0)));
  const columns: Columns = { gridTemplateColumns: `repeat(${Math.max(1, lines.length)}, ${Math.ceil(wide)}px)` };
  const ruler = size === "true" ? Array.from({ length: Math.floor(tallest / 16) }, (_, i) => (i + 1) * 16) : [];
  return { high, columns, ruler };
}

// One animation: the floor on the left, the table on the right.
export function HeightCheck({ data, cast, typeId, facing, size, animOf, zoom, scaleOf, tallest, playback, onPlay, act, assign, tools, extra }: HeightCheckProps): JSX.Element {
  const type = data.anim_types.find((a) => a.id === typeId);
  const fpsMiddle = median(cast.map(animOf).filter((anim): anim is Anim => !!anim).map((a) => a.fps));
  const lines = linesOf(cast, type, animOf);
  const off = lines.filter((line) => line.isTall || line.isQuick).length;
  const { high, columns, ruler } = floorOf(lines, scaleOf, size, tallest);
  const setFromFile = (line: Line) =>
    act(api.catalog.characters.save({ id: line.character.id, standing_height: line.stands }),
      t("{name} stands {n} px now", { name: line.character.name, n: line.stands }));
  const assignTo = (character: Character, at: Point) => assign({ character, animTypeId: typeId, at,
    directions: directionsOf(character.directions).includes(facing) ? [facing] : null });

  return (
    <>
      <LineupHead hint={t("does every character stand as tall as it should, and move at the same pace")} tools={tools} off={off} />
      <PlayBar playback={playback} zooms={CHARACTER_ZOOMS} extra={extra} />
      <div class="lineup-check">
        <div class="anim-scroll lineup-floor"><div class="anim-lineup">
          <div class={"anim-stage-floor " + behindClass(playback.behind)} style={{ height: `${high + FLOOR}px` }}>
            {ruler.map((k) => <span key={k} class="anim-ruler" style={{ bottom: `${FLOOR + k * zoom}px` }}><span class="mono">{k} px</span></span>)}
            <span class="anim-floor" style={{ bottom: `${FLOOR}px` }}></span>
            <div class="anim-cast" style={columns}>
              {lines.map((line) => <Actor key={line.character.id} line={line} type={type} high={high} scale={scaleOf(line.anim)}
                playback={playback} onPlay={(direction) => { if (typeId) onPlay(line.character, typeId, direction); }}
                onAssign={(at) => assignTo(line.character, at)} />)}
            </div>
          </div>
          <div class="anim-cast anim-names" style={columns}>
            {lines.map((line) => <div key={line.character.id} class="lineup-name"><b>{line.character.name}</b></div>)}
          </div>
        </div></div>
        <div class="lineup-side">
          <CheckTable lines={lines} type={type} onSetFromFile={setFromFile} />
          <p class="hint">{[
            fpsMiddle ? t("Middle pace is {fps} fps; one 2 or more away is marked.", { fps: fpsMiddle }) : "",
            t("Stands is the opaque height of the file in its pixels; set is the character's standing height, marked when more than a tenth away. Set from file writes the measured height as the character's."),
          ].filter(Boolean).join(" ")}</p>
          <p class="hint">{t("A character stands on the floor by its lowest opaque pixel. A click opens the player.")}</p>
        </div>
      </div>
    </>
  );
}

type ActorProps = {
  line: Line;
  type: AnimType | undefined;
  high: number;
  scale: number;
  playback: Playback;
  onPlay: (direction: string) => void;
  onAssign: (at: Point) => void;
};

// A character on the floor: its sprite with the set height's line and the bracket, or an empty slot.
function Actor({ line, type, high, scale: z, playback, onPlay, onAssign }: ActorProps): JSX.Element {
  const label = `${line.character.name} ${type ? type.name : ""}`;
  if (!line.shows) {
    return <EmptySlot className="anim-actor none" icon={IconFilm}
      style={{ height: `${high + FLOOR}px` }}
      action={<button type="button" class="btn tonal small" aria-haspopup="menu" onClick={(event) => onAssign(underButton(event))}>{t("assign a sheet…")}</button>}>{type
        ? t("no {type} yet", { type: type.name }) : t("no file yet")}</EmptySlot>;
  }
  const { shows, anim } = line;
  // Stand on the floor by the lowest opaque pixel: the clear rows under it go below the line.
  const under = anim && anim.box ? (anim.height - 1 - anim.box.bottom) * z : 0;
  const half = anim ? (anim.width * z) / 2 : 0;
  return (
    <button type="button" class="anim-actor" style={{ height: `${high + FLOOR}px` }}
      aria-label={label} title={t("{what}: open the player", { what: label })}
      onClick={() => onPlay(shows.direction)}>
      <span style={{ marginBottom: `${FLOOR - under}px` }}>
        <Sprite url={shows.ref} anim={anim} clock={playback.clock} zoom={z} mirror={shows.mirrored} alt={label} />
      </span>
      {line.set && line.stands && <SetMarks line={line} set={line.set} stands={line.stands} scale={z} half={half} />}
    </button>
  );
}

type SetMarksProps = { line: Line; set: number; stands: number; scale: number; half: number };

// The set standing height's dashed line, and the bracket from the measured top with the difference.
function SetMarks({ line, set, stands, scale: z, half }: SetMarksProps): JSX.Element {
  const gap = stands - set;
  return (
    <>
      <span class={"lineup-set" + (line.isTall ? " off" : "")} style={{ bottom: `${FLOOR + set * z}px` }}
        title={t("set to stand {n} px", { n: set })}></span>
      {gap !== 0 && <span class={"lineup-gap" + (line.isTall ? " off" : "")}
        style={{ bottom: `${FLOOR + Math.min(stands, set) * z}px`, height: `${Math.abs(gap) * z}px`, left: `calc(50% + ${half + 8}px)` }}>
        <span class="lineup-delta mono">{signed(gap)}</span>
      </span>}
    </>
  );
}

type CheckTableProps = { lines: Line[]; type: AnimType | undefined; onSetFromFile: (line: Line) => void };

// What a line's name says under it: no file, mirrored, or only another side.
function notesOf(line: Line, type: AnimType | undefined): string[] {
  if (!line.shows) return [type ? t("no {type} yet", { type: type.name }) : t("no file yet")];
  const said: string[] = [];
  if (line.shows.mirrored) said.push(t("{side}, mirrored", { side: directionText(line.shows.direction) }));
  if (line.shows.asDrawn) said.push(t("only {side}", { side: directionText(line.shows.direction) }));
  return said;
}

// The table beside, the one table (`DataTable`): how tall each stands and is set, its fps and
// frames, and set from file; what is off in warn.
function CheckTable({ lines, type, onSetFromFile }: CheckTableProps): JSX.Element {
  return <DataTable label={t("heights and pace")} className="lineup-table" columns={checkColumns(type, onSetFromFile)} groups={oneGroup(lines)}
    keyOf={(line) => line.character.id} atOf={(line) => lines.indexOf(line)} />;
}

const offClass = (isOff: boolean): string => (isOff ? "off" : "");

// The table's columns: character (and what its file is), stands, set, fps, frames, set from file.
function checkColumns(type: AnimType | undefined, onSetFromFile: (line: Line) => void): Column<Line>[] {
  return [
    { id: "character", label: t("character"), cell: (line) => <><b>{line.character.name}</b>{notesOf(line, type).map((note) => <span key={note} class="hint lineup-note">{note}</span>)}</> },
    { id: "stands", label: t("stands"), width: "64px", className: "num", cell: (line) => (line.stands ? `${line.stands} px` : "–") },
    { id: "set", label: t("set"), width: "72px", className: "num", cell: (line) => (line.set
      ? <span class={offClass(line.isTall)}>{`${line.set} px`}</span> : <span class="hint">{t("not set")}</span>) },
    { id: "fps", label: t("fps"), width: "48px", className: "num", cell: (line) => <span class={offClass(line.isQuick)}>{line.anim ? line.anim.fps : "–"}</span> },
    { id: "frames", label: t("frames"), width: "64px", className: "num", cell: (line) => (line.anim ? line.anim.frames.length : "–") },
    { id: "fromFile", label: "", name: t("set from file"), width: "124px", cell: (line) => !!line.stands && line.stands !== line.set
      && <button type="button" class="btn tonal small" aria-label={t("set {name}'s standing height from the file", { name: line.character.name })}
        onClick={() => onSetFromFile(line)}>{t("set from file")}</button> },
  ];
}
