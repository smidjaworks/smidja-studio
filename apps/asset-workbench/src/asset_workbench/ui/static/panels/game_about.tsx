// The game place's about tab: the game's name and folder, and how it is seen. The view (side view,
// top-down, isometric) is the game's own, kept in its catalog: the catalog's sides page lays a
// character out by it, and a new character is offered the direction counts that fit it. A game in a
// Godot project shows the project and its sync; any other game can be moved into one
// (shared/godot_about.tsx).

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { errorText, t } from "../lib/i18n.js";
import { useAnswer } from "../lib/hooks.js";
import { Facts } from "../ui/facts.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { Segmented } from "../ui/toggles.js";
import * as api from "../lib/api.js";
import { GodotAbout, MoveIntoGodot } from "../shared/godot_about.js";
import type { OpenHit } from "../shared/godot_model.js";

type View = NonNullable<BodyOf<"saveGame">["view"]>;

// The view the game is seen in: what was chosen here (undefined until something is), the
// catalog's, and choosing another.
function useGameView(folder: string | null) {
  const [catalog] = useAnswer(() => api.catalog.read(), [folder]);
  const [chosen, setChosen] = useState<View | null | undefined>(undefined);
  const [isSaved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const shown = chosen !== undefined ? chosen : catalog ? catalog.game.view : null;
  const choose = (next: View | ""): void => {
    setError(null);
    setSaved(false);
    api.catalog.game({ view: next || null })
      .then((answer) => { setChosen(answer.view); setSaved(true); })
      .catch((e) => setError(errorText(e)));
  };
  return { hasCatalog: !!catalog, shown, isSaved, error, choose };
}

type AboutTabProps = {
  game: string | null; gameId: string | null; folder: string | null; isGodot: boolean; onMoved: (id: string) => void; onOpenHit: OpenHit;
};

export function AboutTab({ game, gameId, folder, isGodot, onMoved, onOpenHit }: AboutTabProps): JSX.Element {
  const { hasCatalog, shown, isSaved, error, choose } = useGameView(folder);
  return (
    <div class="game-about">
      <Facts label={t("the game")} columns={1} items={[
        [t("name"), game],
        [t("folder"), folder, { mono: true }],
      ]} />
      <SettingGroup label={t("how the game is seen")}>
        <SettingRow label={t("view")} saved={isSaved} error={error}
          hint={t("Side view is a platformer's camera: characters face left and right. Top-down and isometric look from above, so a character faces 4 or 8 ways. The catalog's sides page lays a character out by it.")}>
          <Segmented label={t("view")} value={shown || ""} disabled={!hasCatalog} onChange={choose}
            options={[["", t("not set")], ["side", t("side view")], ["top_down", t("top-down")], ["isometric", t("isometric")]]} />
        </SettingRow>
      </SettingGroup>
      {isGodot ? <GodotAbout onOpenHit={onOpenHit} /> : <MoveIntoGodot id={gameId} onMoved={onMoved} />}
    </div>
  );
}
