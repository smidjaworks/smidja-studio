// *export…* in the sound place's head, on both its sides (sounds in the game export canvas 2026-12-29,
// W1): the game export opened on what is heard. A game in a Godot project is synced instead, so there it
// is *sync…* and leads to the game's Godot tab.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t } from "../../lib/i18n.js";
import { placeHref } from "../../lib/route.js";
import { GameExport } from "../../shared/game_export/dialog.js";
import { godotFolders } from "../../shared/godot_model.js";

export function ExportButton(): JSX.Element {
  const [isOpen, setOpen] = useState(false);
  if (godotFolders()) return <a class="btn text" href={placeHref("game", { tab: "godot" })} title={t("the sounds in use and the recorded lines, into the Godot project")}>{t("sync…")}</a>;
  return (
    <>
      <button type="button" class="btn text" title={t("the sounds in use and the recorded lines, into the game's folder")} onClick={() => setOpen(true)}>{t("export…")}</button>
      {isOpen && <GameExport start="sounds" onClose={() => setOpen(false)} />}
    </>
  );
}
