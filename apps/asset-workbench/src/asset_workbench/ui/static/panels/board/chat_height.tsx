// How tall the chat's sheet is (board canvas 2026-11-14, G1): as tall as the board allows above
// the dock, until its top edge is dragged lower; the height dragged to is kept for every game.
// style.css keeps it between its smallest and the room there is (.bd-chat-drawer, --bd-chat-h).

import type { JSX } from "preact";
import { useLayoutEffect, useRef } from "../../vendor/hooks.module.js";
import { usePref } from "../../lib/prefs.js";
import { dragOnWindow } from "../../lib/pointer.js";
import { t } from "../../lib/i18n.js";

// 0: no height chosen, the sheet takes the room there is.
const FULL = 0;
// style.css clamps the sheet to the same 260px, so the grip and the sheet stop together.
const SMALLEST = 260;

export type ChatHeight = { style: string | undefined; handleGrip: (down: PointerEvent) => void; reset: () => void };

export function useChatHeight(): ChatHeight {
  const [height, setHeight] = usePref<number>("board.chat.height", FULL, { scope: "global", valid: (value) => typeof value === "number" });
  const handleGrip = (down: PointerEvent): void => {
    const sheet = (down.currentTarget as HTMLElement).parentElement;
    if (!sheet) return;
    down.preventDefault();
    const startY = down.clientY;
    const startHeight = sheet.getBoundingClientRect().height;
    dragOnWindow((event) => setHeight(Math.max(SMALLEST, Math.round(startHeight + startY - event.clientY))));
  };
  return { style: height > FULL ? `--bd-chat-h:${height}px` : undefined, handleGrip, reset: () => setHeight(FULL) };
}

// How tall the dock under the sheet is, told to the holder they share (--bd-dock-h), so the sheet
// stands on the dock whether its adds are in one row or have wrapped to two. Told before the sheet
// is first painted, so it does not jump once the dock is measured.
function useDockRoom(gripRef: { current: HTMLElement | null }): void {
  useLayoutEffect(() => {
    const holder = gripRef.current?.parentElement?.parentElement;
    const dock = holder?.querySelector<HTMLElement>(":scope > .bd-dock");
    if (!holder || !dock || typeof ResizeObserver === "undefined") return undefined;
    const tell = () => holder.style.setProperty("--bd-dock-h", `${Math.round(dock.getBoundingClientRect().height)}px`);
    const watch = new ResizeObserver(tell);
    watch.observe(dock);
    tell();
    return () => { watch.disconnect(); holder.style.removeProperty("--bd-dock-h"); };
  }, []);
}

// The sheet's top edge, dragged to make it shorter or taller; a double-click gives the height back.
export function ChatGrip({ sheet }: { sheet: ChatHeight }): JSX.Element {
  const gripRef = useRef<HTMLDivElement | null>(null);
  useDockRoom(gripRef);
  return <div ref={gripRef} class="bd-chat-grip" role="separator" aria-orientation="horizontal" aria-label={t("resize the chat")}
    title={t("drag to resize the chat; double-click for its full height")} onPointerDown={sheet.handleGrip} onDblClick={sheet.reset}></div>;
}
