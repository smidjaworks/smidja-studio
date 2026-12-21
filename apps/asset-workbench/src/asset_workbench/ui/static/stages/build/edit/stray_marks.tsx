// The strays marked over the frame, each in its kind's colour, a kept one dashed (canvas
// 4iZcsUGqedUDkCD4tNUeX3, A). A mark takes the click that keeps its find, or gives it back; a press
// anywhere else is still the tool's. The one "next find" stands on can be tabbed to, so space or
// enter keeps it.

import type { JSX } from "preact";
import type { StrayFind, StrayKind, Strays } from "./strays.js";
import { t, tw, w } from "../../../lib/i18n.js";

const KIND_WORDS: Record<StrayKind, string> = {
  leftover: w("background left on the edge"),
  speck: w("loose speck"),
  pinhole: w("pinhole"),
  odd: w("single odd colour"),
};

// Room between a find and its mark, and the least a mark measures, in screen pixels: a click has to
// land on one pixel of a frame shown small.
const ROOM = 2;
const LEAST = 10;

// `tabindex` in small letters: an svg element keeps the case it is given, and tabIndex is not one.
type MarkProps = { find: StrayFind; zoom: number; isKept: boolean; isAt: boolean; onToggle: (id: string) => void };

function StrayMark({ find, zoom, isKept, isAt, onToggle }: MarkProps): JSX.Element {
  const [x, y, width, height] = find.box;
  const wide = Math.max(LEAST, width * zoom + ROOM * 2);
  const tall = Math.max(LEAST, height * zoom + ROOM * 2);
  const what = tw(KIND_WORDS[find.kind]);
  const handleKey = (event: KeyboardEvent) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    event.stopPropagation();
    onToggle(find.id);
  };
  return (
    <rect class={`stray-mark ${find.kind}` + (isKept ? " kept" : "") + (isAt ? " at" : "")} rx="2"
      x={(x + width / 2) * zoom - wide / 2} y={(y + height / 2) * zoom - tall / 2} width={wide} height={tall}
      role="button" tabindex={isAt ? 0 : -1} aria-pressed={isKept} aria-label={what}
      onPointerDown={(event) => { if (event.button === 0) event.stopPropagation(); }}
      onClick={() => onToggle(find.id)} onKeyDown={handleKey}>
      <title>{isKept ? t("{what}, kept: click to take it out", { what }) : t("{what}: click to keep it", { what })}</title>
    </rect>
  );
}

type StrayMarksProps = { strays: Strays; zoom: number };

export function StrayMarks({ strays, zoom }: StrayMarksProps): JSX.Element | null {
  const { here } = strays;
  if (!here) return null;
  const marks = [...here.finds.map((find) => ({ find, isKept: false })), ...here.kept.map((find) => ({ find, isKept: true }))];
  return (
    <svg class="stray-marks" role="group" aria-label={t("strays")}>
      {marks.map(({ find, isKept }) => <StrayMark key={find.id} find={find} zoom={zoom} isKept={isKept} isAt={strays.at === find.id} onToggle={strays.toggle} />)}
    </svg>
  );
}
