// A character's sides: the portrait from every side, made on a picture's page's grid
// (stages/assets/picture_sides.tsx) with the places its directions need marked (sides and moves
// belong to a character, 2026-12-18); or one animation from every direction it faces (sides.tsx).
// The portrait shows first.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t } from "../../lib/i18n.js";
import { Segmented } from "../../ui/toggles.js";
import { DIRECTIONS } from "../../shared/assign_dialog.js";
import { openInAssets } from "../../shared/open_assets.js";
import { sideOf } from "../../shared/views.js";
import { CharacterSides, usePictureHost, usePicturePage } from "../assets/assets.js";
import type { SideId } from "../assets/assets.js";
import { WithPortrait } from "./portrait_page.js";
import type { Portrait } from "./portrait_page.js";
import { SidesView } from "./sides.js";
import type { Character } from "./state.js";

type SidesTabProps = Parameters<typeof SidesView>[0] & { onDetails: () => void };

// The places of the grid the character's directions need (none for one direction).
const needsOf = (character: Character): ReadonlySet<SideId> =>
  new Set((DIRECTIONS[character.directions] || []).flatMap((direction) => { const side = sideOf(direction); return side ? [side.id] : []; }));

function PortraitSides({ character, picture, folder }: { character: Character } & Portrait): JSX.Element {
  const host = usePictureHost(folder);
  const page = usePicturePage(host, picture, true);
  return <div class="cat-pic"><CharacterSides name={character.name} host={host} page={page} onOpen={(entry) => openInAssets(entry.id)} onFlipped={page.reload} needs={needsOf(character)} /></div>;
}

type Shown = "portrait" | "animations";

export function SidesTab({ onDetails, ...props }: SidesTabProps): JSX.Element {
  const [shown, setShown] = useState<Shown>("portrait");
  const { character } = props;
  return (
    <div class="cat-section cat-sides">
      <Segmented label={t("the sides of")} value={shown} onChange={setShown}
        options={[["portrait", t("the portrait")], ["animations", t("its animations")]]} />
      {shown === "animations" ? <SidesView {...props} />
        : <WithPortrait character={character} onDetails={onDetails} why={t("its sides are made from its portrait: ask for the places its directions need")}>
            {(portrait) => <PortraitSides character={character} {...portrait} />}
          </WithPortrait>}
    </div>
  );
}
