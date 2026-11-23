// The "…" beside a take's button (sets and characters canvas 2026-11-22, A1): a take of the set is
// its next version, and this menu holds the rare other way, "save as a new set…", which asks a name
// (NewSetNaming in dialogs.tsx). Shared by the background tab, the size tab and the normalise dialog;
// drawn with the MenuButton it is handed (the host's, in an island, on the edit page).

import type { JSX } from "preact";
import { IconMore } from "../../../ui/icons.js";
import { t } from "../../../lib/i18n.js";
import type { MenuButtonType } from "./panel_anchors.js";

type NewSetMenuProps = { MenuButton: MenuButtonType; disabled?: boolean; onNewSet: () => void };

export function NewSetMenu({ MenuButton, disabled = false, onNewSet }: NewSetMenuProps): JSX.Element {
  return <MenuButton icon={<IconMore size="md" />} label={t("more save choices")} title={t("more save choices")} disabled={disabled}
    className="take-more" items={[{ id: "new-set", label: t("save as a new set…") }]} onPick={onNewSet} />;
}
