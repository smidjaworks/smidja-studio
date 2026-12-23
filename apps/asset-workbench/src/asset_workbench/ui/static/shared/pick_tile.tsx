// The picker's tiles of ImageTile (imagetile.tsx draws them for `pick` and `pick mini`): the pick
// tile `.ptile`, a square picture with a caption under it, a star, a full-size button and its
// number when several are chosen in order; and the mini tile `.ptile-mini`, a small square toggle.
// PickGrid is the grid they stand in, the picker's and any other grid of pick tiles.

import type { ComponentChildren, JSX } from "preact";
import { IconExpand, IconStar } from "../ui/icons.js";
import type { PointHandlers } from "./pickdetail.js";
import { tileClass } from "./tilesize.js";
import type { TileSizeName } from "./tilesize.js";
import { classes } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import { IconButton } from "../ui/icon_button.js";

// Pick props:
//   thumb                the picture, drawn by the picker (a Thumb)
//   caption, sub         the caption line, and a second small line (the kind, the project)
//   on, order            chosen; `order` is its number when several are chosen in order
//   refused              why it cannot be chosen, in a few words ("not a picture"); the tile is greyed and disabled
//   starred              draws the star badge
//   title, label         the tooltip and the accessible name
//   onClick, onDblClick  choose it, use it at once
//   onEnlarge            the full-size button, and the space key on the tile
//   pointer              the hover/focus handlers a detail pane follows (usePointed)
//   onHold               the tile can be dragged onto the canvas beside it: its dragstart (shelf_drag.ts)
//   badge, foot          a mark on the picture; more under the caption (why, and a way out)
export type PickProps = {
  thumb: ComponentChildren;
  caption?: ComponentChildren;
  sub?: ComponentChildren;
  on?: boolean;
  order?: number | null;
  refused?: string | null;
  starred?: boolean;
  title?: string;
  label?: string;
  badge?: ComponentChildren;
  foot?: ComponentChildren;
  onClick?: ((event: MouseEvent) => void) | null;
  onDblClick?: ((event: MouseEvent) => void) | null;
  onEnlarge?: (() => void) | null;
  pointer?: Partial<PointHandlers>;
  onHold?: ((event: DragEvent) => void) | null;
};

export function PickTile({ thumb, caption, sub, on = false, order = null, refused = null, starred = false, title, label, badge, foot, onClick, onDblClick, onEnlarge, pointer = {}, onHold = null }: PickProps): JSX.Element {
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key === " " && onEnlarge) { event.preventDefault(); onEnlarge(); }
  };
  return <div class={"ptile" + (on ? " on" : "") + (refused ? " refused" : "")} draggable={onHold ? true : undefined} onDragStart={onHold ?? undefined}>
    <button type="button" class="ptile-pick" aria-pressed={on} disabled={!!refused} title={refused || title}
      aria-label={label} onClick={onClick ?? undefined} onDblClick={onDblClick ?? undefined}
      onKeyDown={handleKeyDown}
      onKeyUp={(event) => { if (event.key === " ") event.preventDefault(); }} {...pointer}>
      {thumb}
    </button>
    {badge}
    {starred && <span class="ptile-star" title={t("starred")}><IconStar size="sm" filled={true} /></span>}
    {order !== null && <span class="ptile-n">{order}</span>}
    {onEnlarge && !refused && <IconButton icon={IconExpand} size="sm" look="ptile-zoom" label={t("enlarge")} onClick={onEnlarge} />}
    <div class="ptile-cap"><span>{refused || caption}</span>{sub && <small>{sub}</small>}{foot}</div>
  </div>;
}

// The grid of pick tiles (`.pkr-grid`), its columns as wide as the S / M / L size. Given `size`, it
// stands in its own `.pkr` box sized so (a grid outside the picker: hand-off, copy from a game);
// without, the box around it holds the size (the picker's groups).
type PickGridProps = { size?: TileSizeName; className?: string; children?: ComponentChildren };

export function PickGrid({ size, className = "", children }: PickGridProps): JSX.Element {
  const grid = <div class="pkr-grid">{children}</div>;
  return size ? <div class={classes("pkr", tileClass(size), className)}>{grid}</div> : grid;
}

// Mini props: thumb, on, title, label, className, onClick, onDblClick (as Pick's).
export type MiniProps = Pick<PickProps, "thumb" | "on" | "title" | "label" | "onClick" | "onDblClick"> & { className?: string };

export function MiniTile({ thumb, on = false, title, label, className = "", onClick, onDblClick }: MiniProps): JSX.Element {
  return <button type="button" class={classes("ptile-mini", on && "on", className)}
    aria-pressed={on} aria-label={label} title={title} onClick={onClick ?? undefined} onDblClick={onDblClick ?? undefined}>{thumb}</button>;
}
