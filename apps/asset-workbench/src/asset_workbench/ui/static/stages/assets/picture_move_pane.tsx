// The pane beside a picture's moves (picture_moves.tsx): the move chosen, its clip playing over
// what happens in it, its length and the whole text it is asked with; with none chosen, what every
// move shares (the clip's canvas, the character, the ticks), as make moves' first step asks it.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t, tw } from "../../lib/i18n.js";
import { isMotionReduced } from "../../lib/motion.js";
import { TextArea } from "../../ui/fields.js";
import { Select } from "../../ui/select.js";
import { Segmented } from "../../ui/toggles.js";
import { CanvasFields, CanvasPreview, canvasLine } from "../build/moves_canvas_view.js";
import { FACES, LENGTHS } from "../build/moves_model.js";
import { MoveSeam } from "../build/moves_pick.js";
import { MoveSent } from "../build/moves_row.js";
import { AskShared } from "../build/moves_shared.js";
import type { Entry } from "./assets_model.js";
import { clipOf, isMissing, offSheet } from "./picture_moves_model.js";
import type { MovePlace } from "./picture_moves_model.js";
import type { PictureMoves } from "./use_picture_moves.js";

type PaneProps = { place: MovePlace; works: PictureMoves };

// The clip the move uses, playing over and over; its own controls where nothing moves by itself.
function MoveClip({ place, works }: PaneProps): JSX.Element | null {
  const { type, takes, shown, isPicked } = place;
  if (!shown) return null;
  const at = takes.findIndex((take) => take.id === shown.id) + 1;
  const isQuiet = isMotionReduced();
  return (
    <>
      <video key={shown.id} class="mv-clip" src={api.library.imageUrl(shown.id)} muted loop playsInline autoPlay={!isQuiet} controls={isQuiet} aria-label={t("{move}, take {n}", { move: type.name, n: at })}></video>
      <span class="hint">{t("take {n} of {count}", { n: at, count: takes.length })} · {isPicked ? t("goes on the sheet") : t("not on the sheet")}</span>
      {type.loops && <MoveSeam move={type} chosen={clipOf(shown) || null} range={works.moves.session.ranges[type.id] ?? null}
        onRange={(range) => works.acts.setRange(type, range)} />}
    </>
  );
}

function MoveActions({ place, works, onClip }: PaneProps & { onClip: (entry: Entry) => void }): JSX.Element {
  const { type, row, shown, canBuild, isPicked } = place;
  const { acts, ask } = works;
  return (
    <div class="pic-acts">
      <button type="button" class="btn text small" aria-expanded={!!row.open} onClick={() => ask.setRow(type.id, { open: !row.open })}>
        {row.open ? t("fold what is sent") : t("what is sent…")}</button>
      {shown && <button type="button" class="btn text small" disabled={!canBuild} title={canBuild ? undefined : t("only this project's renders build a frame set")}
        onClick={() => acts.choose(type, isPicked ? offSheet(clipOf(shown)) : clipOf(shown))}>{isPicked ? t("leave off the sheet") : t("put on the sheet")}</button>}
      {shown && <button type="button" class="btn text small" onClick={() => onClip(shown)}>{t("open it")}</button>}
      {isMissing(place) && <button type="button" class="btn text small" onClick={() => acts.leave(type)}>{t("leave this move out")}</button>}
    </div>
  );
}

export function MovePane({ place, works, onClip }: PaneProps & { onClip: (entry: Entry) => void }): JSX.Element {
  const { type, row } = place;
  const { ask, moves } = works;
  return (
    <>
      <h3>{type.name}</h3>
      <MoveClip place={place} works={works} />
      <TextArea rows={3} label={t("what happens")} value={row.text} onInput={(event) => ask.setRow(type.id, { text: event.currentTarget.value })} />
      <div class="mv-shared">
        {ask.isLengthy && <Segmented className="move-length" label={t("{move} length", { move: type.name })} value={row.length}
          onChange={(length: number) => ask.setRow(type.id, { length })} options={LENGTHS.map((count) => [count, `${count} s`])} />}
        <Select label={t("this picture faces")} value={moves.session.faces} options={FACES.map((face) => ({ value: face.value, label: tw(face.label) }))}
          onChange={(event) => ask.faceTo(event.currentTarget.value)} />
      </div>
      <MoveActions place={place} works={works} onClip={onClip} />
      {row.open && <MoveSent type={type} ask={ask} />}
    </>
  );
}

export function SharedPane({ works }: { works: PictureMoves }): JSX.Element {
  const { moves, ask } = works;
  const { size } = ask.picture;
  return (
    <div class="mv-shared">
      <h3>{t("what every move shares")}</h3>
      <CanvasPreview canvas={moves.session.canvas} picture={ask.picture} />
      {size && <span class="moves-canvas-line">{canvasLine(moves.session.canvas, size)}</span>}
      <CanvasFields moves={moves} picture={ask.picture} />
      <AskShared moves={moves} ask={ask} />
    </div>
  );
}
