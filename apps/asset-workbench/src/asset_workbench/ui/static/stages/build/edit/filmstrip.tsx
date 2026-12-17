// The filmstrip under the workspace: one tile per frame in the folder,
// showing the edited pixels once the frame has been touched and the
// server's thumbnail until then, with a check to put it in the batch.
// Select all and clear lead the strip, so the batch is one click away
// whichever panel section is open. A right click on a tile is its menu (`onMenu`, menus.tsx).

import type { JSX } from "preact";
import { routes } from "./routes.js";
import { IconCheck, IconDiamond } from "../../../ui/icons.js";
import type { FrameEntry, Survey } from "./live.js";
import type { HeldFrames, Point } from "./model/types.js";
import { FilmPlayBar } from "./film_play_bar.js";
import type { FilmPlay } from "./film_play.js";
import * as api from "../../../lib/api.js";
import { t } from "../../../lib/i18n.js";

type SizeEntry = Survey["frames"][number];
// The layer painted on, and the indices held that have something on it.
type Painted = { name: string; frames: Set<number> };

type FilmstripProps = {
  frames: FrameEntry[];
  held: HeldFrames;
  revision: string | undefined;
  active: number;
  checked: Set<number>;
  sizes?: SizeEntry[] | null;
  marks?: Set<number> | null;
  painted?: Painted | null;
  onSelect: (index: number) => void;
  onToggleChecked: (index: number) => void;
  onCheckAll: () => void;
  onClearChecked: () => void;
  onMenu?: ((index: number, at: Point) => void) | null;
  film?: FilmPlay | null;
  // The new pictures not saved yet, by frame (redraw/): shown in their frames' places.
  redrawn?: Map<number, string> | null;
};

type FilmTileProps = Omit<FilmstripProps, "frames" | "onCheckAll" | "onClearChecked" | "film"> & { frame: FrameEntry };

function FilmTile({ frame: f, held, revision, active, checked, sizes = null, marks = null, painted = null, redrawn = null, onSelect, onToggleChecked, onMenu = null }: FilmTileProps): JSX.Element {
  const loaded = held.get(f.index);
  const isOn = f.index === active;
  const isChecked = checked.has(f.index);
  const isDim = checked.size > 0 && !isChecked && !isOn;
  const size = sizes && sizes[f.index];
  const isNew = redrawn?.get(f.index);
  const handleMenu = onMenu && ((event: MouseEvent) => { event.preventDefault(); onMenu(f.index, { x: event.clientX, y: event.clientY }); });
  const handleCheck = (event: MouseEvent) => {
    event.stopPropagation();
    onToggleChecked(f.index);
  };
  return (
    <div class={"film-tile" + (isOn ? " on" : "") + (isDim ? " dim" : "") + (size && size.off ? " off" : "") + (isNew ? " new" : "")}
      title={f.name} onClick={() => onSelect(f.index)} onContextMenu={handleMenu || undefined}>
      <img src={isNew ? api.generate.thumbUrl(isNew, 128) : loaded && loaded.thumb ? loaded.thumb : routes.sourceUrl(f.index, 128, revision)}
        alt={f.name} draggable={false} loading="lazy" />
      {isNew && <span class="film-new" title={t("a new frame, not saved yet")}>{t("new")}</span>}
      {!isNew && loaded && loaded.sourceOp && <span class="keyed-mark" title={t("keyed")}><IconCheck size="xs" /></span>}
      {size && size.height > 0 && <span class="film-height" title={t("the character's height in this frame")}>{size.height}</span>}
      {marks && <span class={"film-marks" + (marks.has(f.index) ? " on" : "")}
        title={marks.has(f.index) ? t("this frame carries anchors") : t("no anchors on this frame")}><IconDiamond size="xs" filled={marks.has(f.index)} /></span>}
      <button class={"tile-check" + (isChecked ? " on" : "")} title={isChecked ? t("uncheck") : t("check for a batch")}
        aria-pressed={isChecked} onClick={handleCheck}>
        {isChecked && <IconCheck size="xs" />}
      </button>
      <span class="tile-num">{String(f.index + 1).padStart(3, "0")}</span>
      {painted && painted.frames.has(f.index) && <span class="film-painted" title={t("{name} has pixels on this frame", { name: painted.name })}></span>}
    </div>
  );
}

// The focus taken off the filmstrip, when it has it.
export function leaveFilmstrip(): void {
  const focused = document.activeElement;
  if (focused instanceof HTMLElement && focused.closest(".filmstrip")) focused.blur();
}

// `held` is the store's map of loaded frames, read for thumbs and key marks.
// `sizes` is the size survey's frames ([{height, off}] by index) or null while it is measured.
// `painted` is the layer painted on ({ name, frames }: the indices held that have something on it),
// marked under each such tile.
// `film` is the set played in place (film_play.ts), its controls at the strip's end.
// The strip takes the focus (a tile clicked, or tabbed to), so its keys (Del removes a frame) are
// heard there and not on the canvas: a press on the canvas leaves it (`leaveFilmstrip`), since the
// canvas keeps the pointer from moving the focus.
export function Filmstrip({ frames, checked, onCheckAll, onClearChecked, film = null, ...tile }: FilmstripProps): JSX.Element {
  const isAll = frames.length > 0 && frames.every((f) => checked.has(f.index));
  return (
    <div class="filmstrip" tabIndex={0} aria-label={t("filmstrip")}>
      <div class="film-batch" role="group" aria-label={t("batch")}>
        <span class="film-count">{t("{n}/{count} checked", { n: checked.size, count: frames.length })}</span>
        <button type="button" class="btn tonal small" title={t("check every frame (ctrl+A)")}
          disabled={isAll} onClick={onCheckAll}>{t("select all")}</button>
        <button type="button" class="btn text small" disabled={checked.size === 0}
          onClick={onClearChecked}>{t("deselect")}</button>
      </div>
      {frames.map((f) => <FilmTile key={f.index} frame={f} checked={checked} {...tile} />)}
      {film && <FilmPlayBar film={film} />}
    </div>
  );
}
