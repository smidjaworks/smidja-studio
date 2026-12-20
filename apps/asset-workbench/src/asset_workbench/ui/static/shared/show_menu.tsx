// The *show…* menu of a place's tiles (assets canvas 2026-10-31, 7A): an eye and a tick row per
// part (title, seed, kind, date, size, file size, pipeline, tab, kept and star). A change is
// this place's and remembered; *reset to defaults* hands it back to settings › gallery, which
// the last line opens.

import type { JSX } from "preact";
import { t, tw } from "../lib/i18n.js";
import { MenuButton } from "../ui/menus.js";
import { IconEye } from "../ui/icons.js";
import { ROWS, useShown } from "../lib/show_parts.js";
import type { Shown } from "../lib/show_parts.js";
import { openSettings } from "../lib/settings_link.js";

export { OPEN_SETTINGS_EVENT } from "../lib/settings_link.js";

// A show menu's lines, here and in the viewer's eye (shared/lightbox_tools.tsx): a tick per part
// (`on` the ones shown), a line, *reset to defaults* while the place has a choice of its own,
// then `after`.
export function shownItems(rows: ReadonlyArray<readonly [string, string]>, on: Set<string>, shown: Shown, after: MenuItem[] = []): MenuItem[] {
  return [
    ...rows.map(([id, name]) => ({ id, label: tw(name), check: true, on: on.has(id) })),
    "divider",
    { id: "reset", label: t("reset to defaults"), disabled: !shown.own },
    ...after,
  ];
}

// A pick in a show menu: *reset to defaults*, or a part ticked on or off.
export const pickShown = (shown: Shown, id: string): void => (id === "reset" ? shown.reset() : shown.toggle(id));

type ShowMenuProps = { place: string };

export function ShowMenu({ place }: ShowMenuProps): JSX.Element {
  const shown = useShown("tiles", place);
  const items = shownItems(ROWS.tiles, shown.on, shown,
    [{ id: "settings", label: t("defaults for every place in settings › tiles and viewer…") }]);
  const handlePick = (id: string) => (id === "settings" ? openSettings("gallery") : pickShown(shown, id));
  return <MenuButton className="show-menu" label={<><IconEye size="sm" /> {t("show…")}</>}
    title={t("what the tiles show here")} items={items} onPick={handlePick} />;
}
