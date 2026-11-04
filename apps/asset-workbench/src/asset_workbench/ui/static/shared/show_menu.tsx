// The *show…* menu of a place's tiles (assets canvas 2026-10-31, 7A): an eye and a tick row per
// part (title, seed, kind, date, size, file size, pipeline, tab, kept and star). A change is
// this place's and remembered; *reset to defaults* hands it back to settings › gallery, which
// the last line opens.

import type { JSX } from "preact";
import { t, tw } from "../lib/i18n.js";
import { MenuButton } from "../ui/menus.js";
import { IconEye } from "../ui/icons.js";
import { ROWS, useShown } from "../lib/show_parts.js";
import { openSettings } from "../lib/settings_link.js";

export { OPEN_SETTINGS_EVENT } from "../lib/settings_link.js";

type ShowMenuProps = { place: string };

export function ShowMenu({ place }: ShowMenuProps): JSX.Element {
  const shown = useShown("tiles", place);
  const items: MenuItem[] = [
    ...ROWS.tiles.map(([id, name]) => ({ id, label: tw(name), check: true, on: shown.on.has(id) })),
    "divider",
    { id: "reset", label: t("reset to defaults"), disabled: !shown.own },
    { id: "settings", label: t("defaults for every place in settings › tiles and viewer…") },
  ];
  const handlePick = (id: string) => {
    if (id === "reset") shown.reset();
    else if (id === "settings") openSettings("gallery");
    else shown.toggle(id);
  };
  return <MenuButton className="show-menu" label={<><IconEye size="sm" /> {t("show…")}</>}
    title={t("what the tiles show here")} items={items} onPick={handlePick} />;
}
