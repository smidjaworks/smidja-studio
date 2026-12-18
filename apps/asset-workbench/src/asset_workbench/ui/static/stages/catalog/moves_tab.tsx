// A character's moves (sides and moves belong to a character, 2026-12-18): its portrait's moves as
// a picture's page has them (stages/assets/picture_moves.tsx), in a session of the character's own,
// so the moves the game still needs of it are ticked and marked and the sheet's moves are its
// own. A character with no portrait in assets has nothing to make them from: it says so.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { t } from "../../lib/i18n.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { CharacterMoves, usePictureHost, usePicturePage } from "../assets/assets.js";
import type { Entry } from "../assets/assets.js";
import { useOpenSheet } from "./portrait_make.js";
import type { Character, OpenSet } from "./state.js";

type MovesTabProps = { character: Character; owed: string[]; onOpenSet?: OpenSet; onDetails: () => void };

// Where a clip opens: its own page in assets.
const openClip = (clip: Entry): void => { location.hash = `#/assets?state=all&item=${encodeURIComponent(clip.id)}`; };

type PortraitProps = Omit<MovesTabProps, "onDetails"> & { picture: Entry; folder: string | null };

function PortraitMoves({ character, owed, onOpenSet, picture, folder }: PortraitProps): JSX.Element {
  const host = usePictureHost(folder);
  const page = usePicturePage(host, picture, true);
  const onOpen = useOpenSheet(onOpenSet);
  const owner = { character: { id: character.id, name: character.name, directions: character.directions, owed }, back: "#/catalog/characters" };
  return <div class="cat-section cat-moves"><CharacterMoves host={host} page={page} onOpen={onOpen} onClip={openClip} owner={owner} /></div>;
}

// The portrait as assets has it, and the open project, before the moves are read.
function ReadPortrait({ id, ...props }: Omit<MovesTabProps, "onDetails"> & { id: string }): JSX.Element {
  const [studio] = useAnswer(() => api.state(), []);
  const [first] = useAnswer(() => api.assets.page(id), [id]);
  if (!first || !studio) return <Loading>{t("reading its moves…")}</Loading>;
  return <PortraitMoves {...props} picture={first.picture} folder={studio.folder ?? null} />;
}

export function MovesTab({ character, onDetails, ...props }: MovesTabProps): JSX.Element {
  const { portrait } = character;
  if (!portrait || portrait.kind !== "library" || portrait.ok === false) {
    return <EmptyState title={t("{name} has no portrait in assets", { name: character.name })}
      action={<button type="button" class="btn tonal" onClick={onDetails}>{t("choose a portrait")}</button>}>
      {t("its moves are made from its portrait: a clip of each move, then one sheet")}</EmptyState>;
  }
  return <ReadPortrait key={portrait.ref} id={portrait.ref} character={character} {...props} />;
}
