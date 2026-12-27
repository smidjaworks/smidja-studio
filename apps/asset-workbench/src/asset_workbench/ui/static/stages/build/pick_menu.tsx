// A frame's right-click menu in pick (gaps canvas 2026-11-15, row 8): the make list
// (shared/make_list.tsx) on the frame under the pointer, which is kept in assets when a make starts
// from it (shared/set_make.tsx `frameSubject`). Pick shows what the current pick was made from, not
// always the current version, so the menu names the version its frame's number counts in. Nothing
// else is in it, so every row has its icon.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { ContextMenu } from "../../ui/menus.js";
import { useBanner } from "../../ui/banner.js";
import { makeItems, runMake } from "../../shared/make_list.js";
import { frameSubject } from "../../shared/set_make.js";
import { t } from "../../lib/i18n.js";

type FrameMenuAt = { at: { x: number; y: number }; index: number };

// Where the menu is open, and the press that opens it; without a set's name nothing opens.
export function useFrameMenu(set: string | null | undefined) {
  const [menu, setMenu] = useState<FrameMenuAt | null>(null);
  const open = (event: MouseEvent, index: number): void => {
    if (!set) return;
    event.preventDefault();
    setMenu({ at: { x: event.clientX, y: event.clientY }, index });
  };
  return { menu, open, close: () => setMenu(null) };
}

type FrameMenuState = ReturnType<typeof useFrameMenu>;

export function FrameMenu({ set, version, menu }: { set: string; version: number; menu: FrameMenuState }): JSX.Element | null {
  const showBanner = useBanner();
  if (!menu.menu) return null;
  const subjects = [frameSubject(set, menu.menu.index, { version })];
  return <ContextMenu at={menu.menu.at} label={t("frame {n}", { n: menu.menu.index + 1 })} items={makeItems(subjects)}
    onPick={(id) => { runMake(id, subjects).catch((error) => showBanner.error(error as Error)); }} onClose={menu.close} />;
}
