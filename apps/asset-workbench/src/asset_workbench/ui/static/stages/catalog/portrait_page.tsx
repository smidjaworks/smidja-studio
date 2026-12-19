// What a character's sides and moves tabs read before they draw (sides and moves belong to a
// character, 2026-12-18): its portrait as assets has it and the open project, whose renders are the
// ones it can build from. A character with no portrait in assets says so and leads to its details.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { t } from "../../lib/i18n.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import type { Entry } from "../assets/assets.js";
import type { Character } from "./state.js";

export type Portrait = { picture: Entry; folder: string | null };

// Where a take or a clip opens: its own page in assets.
export const openInAssets = (entry: Entry): void => { location.hash = `#/assets?state=all&item=${encodeURIComponent(entry.id)}`; };

type ReadProps = { id: string; children: (portrait: Portrait) => JSX.Element };

function ReadPortrait({ id, children }: ReadProps): JSX.Element {
  const [studio] = useAnswer(() => api.state(), []);
  const [first] = useAnswer(() => api.assets.page(id), [id]);
  if (!first || !studio) return <Loading>{t("reading its portrait…")}</Loading>;
  return children({ picture: first.picture, folder: studio.folder ?? null });
}

type WithPortraitProps = { character: Character; why: string; onDetails: () => void; children: ReadProps["children"] };

export function WithPortrait({ character, why, onDetails, children }: WithPortraitProps): JSX.Element {
  const { portrait } = character;
  if (!portrait || portrait.kind !== "library" || portrait.ok === false) {
    return <EmptyState title={t("{name} has no portrait in assets", { name: character.name })}
      action={<button type="button" class="btn tonal" onClick={onDetails}>{t("choose a portrait…")}</button>}>{why}</EmptyState>;
  }
  return <ReadPortrait key={portrait.ref} id={portrait.ref}>{children}</ReadPortrait>;
}
