"use strict";

// The game place's about tab: the game's name and folder, and how it is seen. The view (side view,
// top-down, isometric) is the game's own, kept in its catalog: the catalog's sides page lays a
// character out by it, and a new character is offered the direction counts that fit it.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { errorText, t } from "../lib/i18n.js";
import { useAnswer } from "../lib/hooks.js";
import { Facts } from "../ui/facts.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { Segmented } from "../ui/toggles.js";
import * as api from "../lib/api.js";

export function AboutTab({ game, folder }) {
  const [catalog] = useAnswer(() => api.catalog.read(), [folder]);
  const [view, setView] = useState(/** @type {string | null | undefined} */ (undefined));
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState(null);
  const shown = view !== undefined ? view : catalog ? catalog.game.view : null;
  const choose = (next) => {
    setError(null);
    setSaved(false);
    api.catalog.game({ view: next || null })
      .then((answer) => { setView(answer.view); setSaved(true); })
      .catch((e) => setError(errorText(e)));
  };
  return html`<div class="game-about">
    <${Facts} label="the game" columns=${1} items=${[
      ["name", game],
      ["folder", folder, { mono: true }],
    ]} />
    <${SettingGroup} label=${t("how the game is seen")}>
      <${SettingRow} label=${t("view")} saved=${saved} error=${error}
        hint=${t("Side view is a platformer's camera: characters face left and right. Top-down and isometric look from above, so a character faces 4 or 8 ways. The catalog's sides page lays a character out by it.")}>
        <${Segmented} label=${t("view")} value=${shown || ""} disabled=${!catalog} onChange=${choose}
          options=${[["", t("not set")], ["side", t("side view")], ["top_down", t("top-down")], ["isometric", t("isometric")]]} />
      <//>
    <//>
  </div>`;
}
