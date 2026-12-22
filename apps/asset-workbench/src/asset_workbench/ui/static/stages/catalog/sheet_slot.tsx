// One slot on a sheet card (canvas AGq8XE5ZR9MD7tpmjruUWp, S2): its picture large, playing on the
// clock the cards share, a click on it opening the player and a right-click anywhere on the slot its
// menu (slot_menu.tsx), *edit its frames →* among the rest; under it the frames and the fps, no
// buttons. What it points at, a sheet
// and which of its animations (`fox-run.png › idle`), is the picture's tooltip. Without `ways` (the
// base's slot on a followed card) it only shows.

import type { JSX } from "preact";
import { EmptySlot } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Sprite, useAnim } from "../../shared/anim_play.js";
import type { Anim, Clock } from "../../shared/anim_play.js";
import { underButton } from "../../shared/assign_dialog.js";
import type { Point } from "../../shared/assign_dialog.js";
import { directionText } from "../../shared/catalog_status.js";
import type { SlotAt, SlotWays } from "./slot_menu.js";
import { playsOf } from "./slot_player.js";
import type { LibraryById, LibraryEntry } from "./portrait.js";
import type { CatalogAnimation } from "./state.js";
import * as api from "../../lib/api.js";
import { folderName } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";

// What a card's pictures show: the animation playing, or the sheet it is on.
export type SheetShow = "play" | "sheet";

// The room a sprite is fitted into, in px: a card's narrowest picture inside its padding.
const ROOM = { width: 150, height: 120 };

type SlotFiles = { sheet: LibraryEntry | undefined; anim: LibraryEntry | undefined };

// The slot's files that are still in assets.
function filesOf(slot: CatalogAnimation | undefined, byId: LibraryById): SlotFiles {
  return {
    sheet: slot?.sheet_ref && slot.sheet_ok !== false ? byId.get(slot.sheet_ref) : undefined,
    anim: slot?.anim_ref && slot.anim_ok !== false ? byId.get(slot.anim_ref) : undefined,
  };
}

// What a slot points at: the sheet and its animation's name, or its files' names.
function pointsAt(slot: CatalogAnimation, { sheet, anim }: SlotFiles): string {
  if (sheet && slot.anim_name) return `${folderName(sheet.file)} › ${slot.anim_name}`;
  return [sheet, anim].filter((entry) => !!entry).map((entry) => folderName(entry.file)).join(" · ");
}

// Where the character stands in the file and how far that is zoomed to fill the room.
function fitted(anim: Anim) {
  const box = anim.box ?? { left: 0, top: 0, right: anim.width - 1, bottom: anim.height - 1 };
  const width = box.right - box.left + 1;
  const height = box.bottom - box.top + 1;
  const zoom = Math.min(ROOM.width / width, ROOM.height / height);
  return { zoom, left: -box.left * zoom, top: -box.top * zoom, width: width * zoom, height: height * zoom };
}

// The animation cut to its opaque box, so the empty border around a character takes no room.
function FittedSprite({ url, clock, alt }: { url: string; clock: Clock; alt: string }): JSX.Element {
  const anim = useAnim(url);
  if (!anim) return <Sprite anim={anim} url={url} clock={clock} alt={alt} />;
  const { zoom, left, top, width, height } = fitted(anim);
  return (
    <span class="cat-sheet-fit" style={{ width: `${width}px`, height: `${height}px` }}>
      <Sprite anim={anim} clock={clock} zoom={zoom} alt={alt} style={`left: ${left}px; top: ${top}px`} />
    </span>
  );
}

type PictureProps = { shown: SlotAt; files: SlotFiles; show: SheetShow; clock: Clock; ways?: SlotWays };

// The picture, a button where the slot can be worked with.
function SlotPicture({ shown, files, show, clock, ways }: PictureProps): JSX.Element {
  const { slot, label } = shown;
  const still = files.sheet ?? files.anim;
  const url = show === "sheet" && files.sheet ? null : playsOf(slot);
  const picture = url
    ? <FittedSprite url={url} clock={clock} alt={label} />
    : still && <img class="px" src={api.library.imageUrl(still.id)} alt={label} />;
  const title = slot && pointsAt(slot, files);
  if (!ways) return <span class="cat-sheet-pic checker" title={title}>{picture}</span>;
  return <button type="button" class="cat-sheet-pic checker" title={title} aria-label={t("{name}: open the player", { name: label })}
    aria-haspopup="menu" onClick={() => ways.play(shown)}>{picture}</button>;
}

// What is wrong with what a slot points at.
function SlotBadges({ slot, files }: { slot: CatalogAnimation; files: SlotFiles }): JSX.Element {
  const isNamed = !!(files.sheet && slot.anim_name);
  return (
    <>
      {isNamed && slot.anim_name_ok === false && <span class="badge warn">{t("{name} is gone from the sheet", { name: slot.anim_name })}</span>}
      {!isNamed && !files.anim && <span class="badge warn">{t("no animation")}</span>}
      {!files.sheet && <span class="badge">{t("no sheet")}</span>}
    </>
  );
}

// A slot with nothing to show: never assigned, or its file is gone.
function NoSheet({ slot, onAssign }: { slot: CatalogAnimation | undefined; onAssign?: (at: Point) => void }): JSX.Element {
  const isBroken = !!((slot?.anim_ref && slot.anim_ok === false) || (slot?.sheet_ref && slot.sheet_ok === false));
  const assign = onAssign && <button type="button" class="btn tonal small" aria-haspopup="menu"
    onClick={(event) => onAssign(underButton(event))}>{t("assign a sheet…")}</button>;
  return <EmptySlot className="cat-sheet-none" icon={IconFilm} action={assign}>{isBroken ? t("its file is gone") : t("no sheet yet")}</EmptySlot>;
}

// A right-click on the slot: its menu at the press, or under the picture when the menu key asked.
function openMenuOf(shown: SlotAt, ways: SlotWays) {
  return (event: MouseEvent) => {
    event.preventDefault();
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    const isKey = event.clientX === 0 && event.clientY === 0;
    ways.openMenu(shown, isKey ? { x: box.left, y: box.top } : { x: event.clientX, y: event.clientY });
  };
}

type SheetSlotProps = {
  shown: SlotAt;
  byId: LibraryById;
  show: SheetShow;
  clock: Clock;
  ways?: SlotWays;
  onAssign?: (at: Point) => void;
};

export function SheetSlot({ shown, byId, show, clock, ways, onAssign }: SheetSlotProps): JSX.Element {
  const { slot, direction } = shown;
  const files = filesOf(slot, byId);
  const isShown = !!slot && !!(files.sheet || files.anim);
  const facts = slot && [slot.frames && tn(slot.frames, "{n} frame", "{n} frames"), slot.fps && t("{fps} fps", { fps: slot.fps })].filter(Boolean).join(" · ");
  return (
    <div class="cat-sheet-slot" onContextMenu={isShown && ways ? openMenuOf(shown, ways) : undefined}>
      {direction && <span class="cat-sheet-side">{directionText(direction)}</span>}
      {isShown
        ? <>
          <SlotPicture shown={shown} files={files} show={show} clock={clock} ways={ways} />
          <SlotBadges slot={slot} files={files} />
          <div class="cat-sheet-foot"><span class="hint">{facts}</span></div>
        </>
        : <NoSheet slot={slot} onAssign={onAssign} />}
    </div>
  );
}
