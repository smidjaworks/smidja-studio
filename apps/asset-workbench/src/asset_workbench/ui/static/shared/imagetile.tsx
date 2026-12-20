// The one thumbnail card. The gallery, the library, the batch viewer and the render
// lists all draw a picture with a caption and some actions; they used to carry a copy
// each, and only the gallery's could star. An action is drawn only when the page
// passes its handler, so a page asks for exactly what it supports and the markup
// (and its classes, which the tests and style.css find it by) stays the same everywhere.
//
// Four shapes:
//   the card (default): `.gallery-tile`, a bordered card with its caption inside it.
//   the compact tile: `.rtile`, the square in a render list. It also draws the states
//   a render passes through (queued, held, running, failed, interrupted), so it is one
//   tile from the queue to the picture. Where one of several is picked (a maker's results,
//   shared/edit_tiles.tsx) it wears the pick tick and an enlarge button in its corners.
// A card or a compact tile that holds a clip plays it in place while pointed at or focused
// (shared/clip_hover.tsx); a card of an animation plays it the same way. A card far off screen
// (lib/hooks.ts useNearView) draws its square without the picture, so a long grid holds only the
// pictures near the view.
//   the pick tile (`pick`): `.ptile`, the one tile every picker draws (shared/picker.js): a
//   square picture and a caption under it, a star, a full-size button and, when several are
//   chosen in order, the number it was chosen as.
//   the mini tile (`pick mini`): `.ptile-mini`, a small square toggle of a picture alone, in a row
//   of them (a picker's "used before", a character's references); `className` sets its size.
// The pick and mini tiles are pick_tile.tsx's, and so is PickGrid, the grid they stand in.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useNearView } from "../lib/hooks.js";
import { IconCheck, IconExpand, IconPause, IconStar, IconStop } from "../ui/icons.js";
import { MediaBadge, mediaOf } from "./pipeline_kind.js";
import type { MediaCarrier } from "./pipeline_kind.js";
import { TrackTile, TrackWave } from "./track_player.js";
import { useClipHover } from "./clip_hover.js";
import type { HoverPlay } from "./clip_hover.js";
import { StarButton } from "./star_button.js";
import { PickTick, TagChips } from "./marks.js";
import { MiniTile, PickTile } from "./pick_tile.js";
import type { MiniProps, PickProps } from "./pick_tile.js";
import { t } from "../lib/i18n.js";
import { IconButton } from "../ui/icon_button.js";

export { PickGrid } from "./pick_tile.js";
export type { MiniProps, PickProps } from "./pick_tile.js";

// A caption button must not also select or focus the tile under it.
const stopping = (handler: () => void) => (event: MouseEvent) => {
  event.stopPropagation();
  handler();
};

// What a card draws of its picture: a render, a library entry, a frame set's first frame.
export type CardItem = MediaCarrier & {
  id?: string;
  prompt?: string | null;
  label?: string | null;
  seed?: number | null;
  starred?: boolean | null;
  tags?: string[] | null;
  lyrics?: string;
};

// Card props:
//   item, src            the render or library entry and its thumbnail url ("" draws the empty cell)
//   caption              what the caption row says (default "seed N"), cut short where the row is
//                        narrow; the keep toggle and `tools` sit at its end, so the card is the
//                        picture, one row and its tags
//   selected, kept, cursor, className   how the card looks; `at` is data-at for keyboard movement
//   badge, overlay       extra nodes on the picture; `badge` replaces the media badge
//   onClick              the whole card was clicked (select, focus)
//   onMenu               the card was right-clicked (its menu opens at the pointer)
//   onOpen               the enlarge button in the picture's lower right corner (shown while the
//                        card is pointed at or focused), and a double click on the picture unless
//                        dblOpen is false; openLabel / openTitle name it where it opens something else
//   tools                the caption row's end: the item's ItemMenu, where remove… is
//   onSelect             draws the selection tick (cards that are not selected by clicking them)
//   onStar, onKeep
//   playSrc              the file of a track or a clip: a track's tile is its waveform and plays it in place
//                        (shared/track_player.tsx), a clip plays over its still while pointed at (shared/clip_hover.tsx)
export type CardProps = {
  item: CardItem;
  src?: string;
  playSrc?: string | null;
  caption?: ComponentChildren;
  selected?: boolean;
  kept?: boolean;
  cursor?: boolean;
  className?: string;
  at?: number;
  badge?: ComponentChildren;
  overlay?: ComponentChildren;
  tools?: ComponentChildren;
  onClick?: ((event: MouseEvent) => void) | null;
  onMenu?: ((event: MouseEvent) => void) | null;
  onOpen?: (() => void) | null;
  dblOpen?: boolean;
  onSelect?: (() => void) | null;
  onStar?: (() => void) | null;
  onKeep?: (() => void) | null;
  openLabel?: string;
  openTitle?: string;
};

// What plays over a card's still while it is pointed at: a clip, an animation (the sheet's GIF or
// WebP, whose thumbnail is its first frame), or nothing.
const hoverPlayOf = (item: CardItem): HoverPlay | null =>
  (mediaOf(item) === "video" ? "clip" : item.kind === "animation" ? "animation" : null);

type CardPictureProps = Pick<CardProps, "item" | "src" | "playSrc" | "badge" | "overlay" | "selected" | "onOpen" | "dblOpen" | "onSelect" | "onStar">;

// The card's picture (a track's waveform, which plays in place) with its marks over it.
function CardPicture({ item, src, playSrc, badge, overlay, selected = false, onOpen, dblOpen = true, onSelect, onStar }: CardPictureProps): JSX.Element {
  const handleDblClick = (event: MouseEvent) => {
    if (onOpen && !(event.target as Element).closest("button, input")) onOpen();
  };
  const plays = hoverPlayOf(item);
  const clip = useClipHover(plays ? playSrc : null, item.prompt || undefined, plays || "clip");
  // Far off screen the picture is not drawn: the square keeps its size, so nothing moves.
  const box = useRef<HTMLDivElement | null>(null);
  const isNear = useNearView(box);
  return <div ref={box} class="thumb" onDblClick={onOpen && dblOpen ? handleDblClick : undefined} {...clip.on}>
    {playSrc && mediaOf(item) === "audio"
      ? <TrackTile id={item.id ?? ""} src={playSrc} lyrics={item.lyrics}
          label={item.label || (item.seed != null ? t("seed {seed}", { seed: item.seed }) : t("the track"))} />
      : src && isNear ? <img loading="lazy" decoding="async" src={src} alt={item.prompt ?? undefined} /> : null}
    {clip.layer}{clip.mark}
    {badge === undefined ? <MediaBadge item={item} /> : badge}
    {overlay}
    {onSelect && <PickTick on={selected} onClick={onSelect} />}
    {onStar && <StarButton on={!!item.starred} onClick={onStar} />}
  </div>;
}

type CornerProps = Pick<CardProps, "onOpen" | "openLabel" | "openTitle">;

// The picture's lower right corner, shown while the card is pointed at or focused: the enlarge button.
function CardCorner({ onOpen, openLabel, openTitle }: CornerProps): JSX.Element | null {
  if (!onOpen) return null;
  return <span class="tile-corner">
    <IconButton icon={IconExpand} size="sm" look="tile-zoom" label={openLabel ?? t("enlarge")} hint={openTitle} onClick={stopping(onOpen)} />
  </span>;
}

function Card({
  item, src, playSrc, caption, selected = false, kept = false, cursor = false, className = "", at,
  badge, overlay, tools, onClick, onMenu, onOpen, dblOpen = true, onSelect, onStar, onKeep, openLabel = t("enlarge and show details"), openTitle = t("details"),
}: CardProps): JSX.Element {
  const classes = "gallery-tile" + (kept ? " kept" : "") + (selected ? " picked" : "") +
    (cursor ? " cursor" : "") + (className ? " " + className : "");
  const corner = <CardCorner onOpen={onOpen} openLabel={openLabel} openTitle={openTitle} />;
  return <div class={classes} data-at={at} onClick={onClick ?? undefined} onContextMenu={onMenu ?? undefined}>
    <CardPicture item={item} src={src} playSrc={playSrc} badge={badge} overlay={<>{overlay}{corner}</>} selected={selected}
      onOpen={onOpen} dblOpen={dblOpen} onSelect={onSelect} onStar={onStar} />
    <div class="cap"><span class="cap-words">{caption || <span class="name">{item.seed != null ? t("seed {seed}", { seed: item.seed }) : item.label || t("from disk")}</span>}</span>
      {onKeep && <button type="button" class="kept-mark" aria-pressed={kept}
        aria-label={kept ? t("kept; click to stop keeping it") : t("keep this render")}
        onClick={stopping(onKeep)}>{kept ? <><IconCheck size="sm" /> {t("kept")}</> : t("keep")}</button>}
      {tools}</div>
    <TagChips tags={item.tags} />
  </div>;
}

// A thumbnail asked for the moment its render ends can fail before the file is there; it is asked
// again a few times, a little later each, rather than left blank until something redraws it.
const RETRIES = 4;
function RetryImg({ src, alt }: { src: string; alt?: string }): JSX.Element {
  const [tries, setTries] = useState(0);
  useEffect(() => setTries(0), [src]);
  const url = tries ? `${src}${src.includes("?") ? "&" : "?"}try=${tries}` : src;
  const handleError = () => { if (tries < RETRIES) setTimeout(() => setTries((count) => count + 1), 400 * (tries + 1)); };
  return <img src={url} alt={alt} onError={handleError} />;
}

// Compact props:
//   status               queued | held | running | done | failed | aborted | skipped
//                        (held: its prompt is passed over for now; aborted: interrupted on
//                        purpose, not a failure; skipped: never sent, its prompt was stopped)
//   item                 what the badge and the running bar read (media, node, step, steps)
//   src, alt             the thumbnail, once done
//   playSrc              a track's file: its square is its waveform (TrackWave) instead of the thumbnail;
//                        a clip's: it plays over its still while pointed at or focused
//   caption              under the square ("seed 3", "image 2")
//   skipping             the run is stopping: queued tiles read "not rendered"
//   error, onRetry, retryLabel   the failed state's message and its retry button
//   onOpen               click or Enter enlarges (done only); onStar draws the star (done only)
//   onPick, picked       draws the pick tick in the corner (done only), on when `picked`; space picks
//   enlarge              with onOpen: an enlarge button in the other corner, for the same thing
//   onLook, lookLabel    a click (Enter) on the square looks at it instead (edit with a pipeline's
//                        before / after); the enlarge button still enlarges
// What a compact tile reads of its render: the media badge, and the running bar's node and steps.
export type CompactItem = MediaCarrier & { node?: string | null; step?: number; steps?: number | null; starred?: boolean | null };

export type CompactProps = {
  status?: string;
  item?: CompactItem;
  src?: string;
  playSrc?: string | null;
  alt?: string;
  caption?: ComponentChildren;
  skipping?: boolean;
  error?: string;
  onRetry?: (() => void) | null;
  retryLabel?: string;
  onOpen?: (() => void) | null;
  onStar?: (() => void) | null;
  onPick?: (() => void) | null;
  picked?: boolean;
  enlarge?: boolean;
  onLook?: (() => void) | null;
  lookLabel?: string;
};

type CompactBodyProps = Pick<CompactProps, "item" | "src" | "playSrc" | "alt" | "skipping" | "error" | "onRetry" | "retryLabel"> & { status: string; item: CompactItem };

// The running bar: the node ComfyUI is in and how far its sampler is.
function RunningBody({ item }: { item: CompactItem }): JSX.Element {
  const step = item.step ?? 0;
  return <div class="rrun">
    <span class="rnode">{item.node || t("starting")}</span>
    {item.steps ? <><div class="stepbar" role="progressbar" aria-label={t("sampling steps")}
        aria-valuemin={0} aria-valuemax={item.steps} aria-valuenow={item.step}>
        <span class="stripe" style={`width: ${Math.round((100 * step) / item.steps)}%`}></span></div>
      <span class="rstep">{t("step {n} / {count}", { n: item.step ?? 0, count: item.steps })}</span></>
      : <span class="rstep">{t("waiting for ComfyUI")}</span>}
  </div>;
}

// What the square shows for the state a render is in.
function CompactBody({ status, item, src, playSrc, alt, skipping, error, onRetry, retryLabel }: CompactBodyProps): JSX.Element {
  if (status === "done" && src) {
    return <>{playSrc && mediaOf(item) === "audio" ? <TrackWave src={playSrc} title={alt} /> : <RetryImg src={src} alt={alt} />}<MediaBadge item={item} /></>;
  }
  if (status === "running") return <RunningBody item={item} />;
  if (status === "failed") {
    return <div class="rfail"><b>{t("failed")}</b><span title={error}>{error}</span>
      {onRetry && <button class="btn tonal" aria-label={retryLabel} onClick={onRetry}>{t("retry")}</button>}</div>;
  }
  if (status === "held") return <span class="rbox-note"><IconPause size="xl" />{t("held")}</span>;
  if (status === "aborted") return <span class="rbox-note"><IconStop size="lg" />{t("interrupted")}</span>;
  return <span class="rbox-note">{(skipping && status === "queued") || status === "skipped" ? t("not rendered") : t("queued")}</span>;
}

type CompactMarksProps = Pick<CompactProps, "item" | "onOpen" | "onStar" | "onPick" | "picked" | "enlarge">;

// What a finished tile wears in its corners: the pick tick, the enlarge button, the star.
function CompactMarks({ item = {}, onOpen, onStar, onPick, picked = false, enlarge = false }: CompactMarksProps): JSX.Element {
  return <>
    {onPick && <PickTick on={picked} onClick={onPick} labels={[t("pick this one"), t("picked")]} />}
    {enlarge && onOpen && <IconButton icon={IconExpand} size="sm" look="rtile-zoom" label={t("enlarge")} hint={t("enlarge (enter)")} onClick={onOpen} />}
    {onStar && <StarButton on={!!item.starred} onClick={onStar} />}
  </>;
}

// Enter enlarges; space picks where the tile is picked from, and enlarges elsewhere.
const compactKeys = (onOpen: CompactProps["onOpen"], onPick: CompactProps["onPick"]) => (event: KeyboardEvent) => {
  const action = event.key === " " ? onPick || onOpen : event.key === "Enter" ? onOpen : null;
  if (!action || event.target !== event.currentTarget) return;
  event.preventDefault();
  action();
};

function Compact({ status = "done", item = {}, src, playSrc, alt, caption, skipping = false, error, onRetry, retryLabel, onOpen, onStar, onPick, picked, enlarge, onLook, lookLabel }: CompactProps): JSX.Element {
  const classes = "rbox " + ((status === "queued" && skipping) || status === "skipped" ? "skip" : status);
  const isShown = status === "done" && !!src;
  const clip = useClipHover(isShown && mediaOf(item) === "video" ? playSrc : null, alt);
  const body = <><CompactBody status={status} item={item} src={src} playSrc={playSrc} alt={alt} skipping={skipping}
    error={error} onRetry={onRetry} retryLabel={retryLabel} />{clip.layer}</>;
  // The whole tile is pointed at: reaching for a corner mark does not stop the clip.
  // The play mark sits beside the square, not in it: the square may be a button itself.
  return <div class="rtile" {...clip.on}>
    <div class="rtile-pic">
      {isShown && (onLook || onOpen)
        ? <div class={classes + (onLook ? "" : " lbx-open")} role="button" tabindex={0} aria-label={onLook ? lookLabel : t("enlarge image")}
            onClick={onLook || onOpen || undefined} onKeyDown={compactKeys(onLook || onOpen, onPick)}>{body}</div>
        : <div class={classes}>{body}</div>}
      {clip.mark}
    </div>
    {isShown && <CompactMarks item={item} onOpen={onOpen} onStar={onStar} onPick={onPick} picked={picked} enlarge={enlarge} />}
    <div class="rcap">{caption}</div>
  </div>;
}

// The shape is said by the flags: `compact`, `pick`, `pick mini`, else the card.
type ImageTileProps =
  | ({ compact: true; pick?: false; mini?: false } & CompactProps)
  | ({ pick: true; mini: true; compact?: false } & MiniProps)
  | ({ pick: true; mini?: false; compact?: false } & PickProps)
  | ({ compact?: false; pick?: false; mini?: false } & CardProps);

export function ImageTile(props: ImageTileProps): JSX.Element {
  if (props.pick) {
    const { pick, mini, compact, ...rest } = props;
    return mini ? <MiniTile {...rest as MiniProps} /> : <PickTile {...rest as PickProps} />;
  }
  const { pick, mini, compact, ...rest } = props;
  return compact ? <Compact {...rest as CompactProps} /> : <Card {...rest as CardProps} />;
}
