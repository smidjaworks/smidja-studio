// A picture's moves (in the window canvas 2026-12-16, row p): a row each, its clips in the row, and
// the sheet they become. It is make moves (stages/build/moves.tsx) on the page: the same words,
// canvas, pipeline and sheet, without its steps. The pane beside has the move chosen
// (picture_move_pane.tsx), else what every move shares; the bar is picture_moves_bar.tsx.
// `CharacterMoves` is the same without the picture's head: a character's moves tab, made from its
// portrait, with the moves the game needs of it marked.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { Chip } from "../../ui/chip.js";
import { Loading } from "../../ui/empty.js";
import { useClipHover } from "../../shared/clip_hover.js";
import { NameDialog } from "../../shared/name_dialog.js";
import { Thumb } from "../../shared/thumb.js";
import { PageBody, ViewerPage } from "../../shared/viewer_page.js";
import type { PageFrame, PageParts } from "../../shared/viewer_page.js";
import { NoAnimTypes } from "../build/moves.js";
import { PictureSummary } from "../build/moves_picture.js";
import type { AnimType } from "../build/moves_model.js";
import { MovesSheet } from "../build/moves_sheet.js";
import type { Entry } from "./assets_model.js";
import { MovePane, SharedPane } from "./picture_move_pane.js";
import { MovesBar, SheetBar } from "./picture_moves_bar.js";
import { clipOf, isMissing } from "./picture_moves_model.js";
import type { MovePlace } from "./picture_moves_model.js";
import { usePictureMoves } from "./use_picture_moves.js";
import type { MovesOwner, PictureMoves } from "./use_picture_moves.js";
import type { PictureHost, PicturePage } from "./use_picture_page.js";

type TakeProps = { take: Entry; label: string; isOn: boolean; onClick: () => void };

// A clip of a move: it plays while pointed at, and a click makes it the move's.
export function ClipTake({ take, label, isOn, onClick }: TakeProps): JSX.Element {
  const hover = useClipHover(api.library.imageUrl(take.id), label);
  return (
    <button type="button" class={"pic-take clip" + (isOn ? " on" : "")} aria-pressed={isOn} aria-label={label} onClick={onClick} {...hover.on}>
      <Thumb src={api.library.thumbUrl(take.id, 160)} alt="" />{hover.isPlaying && hover.layer}</button>
  );
}

type RowProps = { place: MovePlace; works: PictureMoves; isShown: boolean; onShow: () => void };

// What a move's row ends with: its clips stopped while they come, else more of them, or the first.
function RowEnd({ place, works }: Pick<RowProps, "place" | "works">): JSX.Element {
  const { type, coming, takes } = place;
  const { acts, ask } = works;
  const lines = [...new Set(coming.map((one) => one.ask))];
  if (lines.length) return <button type="button" class="btn text small" aria-label={t("stop {move}", { move: type.name })} onClick={() => lines.forEach(acts.stop)}>{t("stop")}</button>;
  return (
    <button type="button" class={"btn small " + (takes.length ? "text" : "tonal")} disabled={acts.isBusy || !ask.canAsk(type.id)} onClick={() => { acts.render([type]); }}
      aria-label={takes.length ? tn(acts.seeds, "{n} more of {move}", "{n} more of {move}", { move: type.name }) : tn(acts.seeds, "make {n} of {move}", "make {n} of {move}", { move: type.name })}>
      {takes.length ? tn(acts.seeds, "{n} more", "{n} more") : t("make {n}", { n: acts.seeds })}</button>
  );
}

function MoveLine({ place, works, isShown, onShow }: RowProps): JSX.Element {
  const { type, row, takes, shown, isPicked, coming } = place;
  const pick = (take: Entry) => { works.acts.choose(type, clipOf(take)); onShow(); };
  return (
    <div role="listitem" class={"mv-row" + (isShown ? " on" : "")} aria-label={type.name}>
      <button type="button" class="mv-name" aria-pressed={isShown} onClick={onShow}>
        <b>{type.name}</b><span>{type.loops ? t("loops") : t("once")}{works.ask.isLengthy && ` · ${row.length} s`}</span>
        {works.needs.has(type.name) && <span class="mv-needed">{t("the game needs it")}</span>}</button>
      <p title={row.text}>{row.text}</p>
      <div class="takes-line">
        {takes.map((take, at) => <ClipTake key={take.id} take={take} label={t("{move}, take {n}", { move: type.name, n: at + 1 })} isOn={isPicked && take.id === shown?.id} onClick={() => pick(take)} />)}
        {coming.map((one) => <span key={one.key} class="pic-take wait" role="status">{one.status === "running" ? t("rendering") : t("waiting")}</span>)}
        {isMissing(place) && <span class="hint">{t("nothing yet")}</span>}
      </div>
      <RowEnd place={place} works={works} />
    </div>
  );
}

// The moves not listed, each a click away, and one of one's own.
function AddMoves({ works, onAdded }: { works: PictureMoves; onAdded: (type: AnimType) => void }): JSX.Element {
  const [isNaming, setNaming] = useState(false);
  const listed = new Set((works.places || []).map(({ type }) => type.id));
  const add = (type: AnimType) => { works.acts.list(type); onAdded(type); };
  return (
    <div class="mv-add" role="group" aria-label={t("add a move")}>
      {works.moves.types.filter((type) => !listed.has(type.id)).map((type) => <Chip key={type.id} onClick={() => add(type)}>+ {type.name}</Chip>)}
      <Chip title={t("a new animation type of the game")} onClick={() => setNaming(true)}>{t("+ your own…")}</Chip>
      {isNaming && <NameDialog title={t("a move of your own")} label={t("its name")} max={48} yes={t("add it")} onClose={() => setNaming(false)}
        onYes={(name) => works.acts.addOwn(name).then(onAdded)} />}
    </div>
  );
}

type ListProps = { works: PictureMoves; shown: string | null; onShow: (id: string | null) => void };

function MovesList({ works, shown, onShow }: ListProps): JSX.Element {
  const { moves, ask, places } = works;
  if (!places) return <Loading>{t("reading its moves…")}</Loading>;
  return (
    <div class="mv-list">
      <PictureSummary moves={moves} ask={ask} change={t("what every move shares")} onChange={() => onShow(null)} />
      {!moves.types.length && <NoAnimTypes />}
      <div role="list" aria-label={t("moves")}>
        {places.map((place) => <MoveLine key={place.type.id} place={place} works={works} isShown={shown === place.type.id} onShow={() => onShow(place.type.id)} />)}
      </div>
      <AddMoves works={works} onAdded={(type) => onShow(type.id)} />
    </div>
  );
}

type Opens = Parameters<typeof usePictureMoves>[2];
type MovesFrom = { host: PictureHost; page: PicturePage; onOpen: Opens; onClip: (entry: Entry) => void; owner?: MovesOwner };

// The moves' stage, pane and bar: the rows and the move chosen, or the sheet being built.
function useMovesParts({ host, page, onOpen, onClip, owner = null }: MovesFrom): Omit<PageParts, "label"> {
  const works = usePictureMoves(host, page, onOpen, owner);
  const [shown, setShown] = useState<string | null>(null);
  const place = works.places?.find(({ type }) => type.id === shown) ?? null;
  if (works.moves.session.phase === "sheet") {
    return { sideLabel: t("the sheet"), main: <div class="mv-list"><MovesSheet moves={works.moves} /></div>,
      side: <p class="hint">{t("it stops at a move that needs you and goes on with the others")}</p>, foot: <SheetBar works={works} /> };
  }
  return { sideLabel: place ? t("this move") : t("what every move shares"),
    main: <MovesList works={works} shown={shown} onShow={setShown} />,
    side: place ? <MovePane place={place} works={works} onClip={onClip} /> : <SharedPane works={works} />,
    foot: <MovesBar host={host} item={page.item} works={works} /> };
}

type MovesViewProps = { list: PictureHost; page: PicturePage; frame: PageFrame; onOpen: Opens; onClip: (entry: Entry) => void };

export function MovesView({ list, page, frame, onOpen, onClip }: MovesViewProps): JSX.Element {
  return <ViewerPage {...frame} {...useMovesParts({ host: list, page, onOpen, onClip })} />;
}

type CharacterMovesProps = MovesFrom & { owner: NonNullable<MovesOwner> };

export function CharacterMoves(props: CharacterMovesProps): JSX.Element {
  return <PageBody label={t("{name}'s moves", { name: props.owner.character.name })} {...useMovesParts(props)} />;
}
