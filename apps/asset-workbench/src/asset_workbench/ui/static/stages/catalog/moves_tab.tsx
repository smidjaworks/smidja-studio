// A character's moves (sides and moves belong to a character, 2026-12-18): its portrait's moves as
// a picture's page has them (stages/assets/picture_moves.tsx), in a session of the character's own,
// so the moves the game still needs of it are ticked and marked and the sheet's moves are its
// own. The portrait is read by portrait_page.tsx.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { CharacterMoves, usePictureHost, usePicturePage } from "../assets/assets.js";
import { WithPortrait } from "./portrait_page.js";
import type { Portrait } from "./portrait_page.js";
import { useOpenSheet } from "./portrait_make.js";
import type { Character, OpenSet } from "./state.js";
import { openInAssets } from "../../shared/open_assets.js";

type MovesTabProps = { character: Character; owed: string[]; onOpenSet?: OpenSet; onDetails: () => void };

function PortraitMoves({ character, owed, onOpenSet, picture, folder }: Omit<MovesTabProps, "onDetails"> & Portrait): JSX.Element {
  const host = usePictureHost(folder);
  const page = usePicturePage(host, picture, true);
  const onOpen = useOpenSheet(onOpenSet);
  const owner = { character: { id: character.id, name: character.name, directions: character.directions, owed }, back: "#/catalog/characters" };
  return <div class="cat-section cat-pic"><CharacterMoves host={host} page={page} onOpen={onOpen} onClip={(entry) => openInAssets(entry.id)} owner={owner} /></div>;
}

export const MovesTab = ({ character, onDetails, ...props }: MovesTabProps): JSX.Element => (
  <WithPortrait character={character} onDetails={onDetails} why={t("its moves are made from its portrait: a clip of each move, then one sheet")}>
    {(portrait) => <PortraitMoves character={character} {...props} {...portrait} />}
  </WithPortrait>
);
