// The place drop veil: a place dimmed while files are dragged over it, with the picker's drop box
// in the middle saying what a drop does (import canvas 2026-11-15). It covers the part of the
// place in view, whatever it is scrolled to, and never the rail or the title bar; it takes no
// pointer, so the drag stays the place's own (lib/hooks.ts usePlaceDrop holds it).
//
// It goes first inside the place's element, which wears the handlers:
//
//   const [dragged, dropHandlers] = usePlaceDrop(take);
//   <div class="stage" {...dropHandlers}>{dragged !== null && <DropVeil title={…} hint={…} />} … </div>

import type { JSX } from "preact";
import { useLayoutEffect, useRef, useState } from "../vendor/hooks.module.js";
import { scroller } from "../lib/hooks.js";
import { IconDownload } from "./icons.js";

// The box's glyph, larger than a button's.
const GLYPH = 28;

// title  what a drop does here ("drop to import into assets")
// hint   one line under it: how many files, what is taken, where they go
type DropVeilProps = { title: string; hint?: string | null };

export function DropVeil({ title, hint = null }: DropVeilProps): JSX.Element {
  const veil = useRef<HTMLDivElement | null>(null);
  const [height, setHeight] = useState<number | null>(null);
  // As tall as what the place scrolls in, so the box is in the middle of what is seen.
  useLayoutEffect(() => { setHeight(scroller(veil.current)?.clientHeight ?? null); }, []);
  return (
    <div ref={veil} class="drop-veil" role="status">
      <div class="drop-veil-cover" style={height === null ? undefined : { height: `${height}px` }}>
        <div class="pkr-drop source-drop over drop-veil-box">
          <span class="drop-veil-glyph" aria-hidden="true"><IconDownload size={GLYPH} /></span>
          <strong>{title}</strong>
          {hint && <span class="hint">{hint}</span>}
        </div>
      </div>
    </div>
  );
}
