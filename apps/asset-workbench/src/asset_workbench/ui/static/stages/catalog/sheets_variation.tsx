// What a variation's sheets view adds to a base's (variations canvas 2026-11-17, S1 and C2): a type
// it follows is a dashed, faded card showing the base's sheet with a FollowsMark, *make its own*
// (a planned row in each direction, so the type is its own from then) and *not needed*; a type it
// does not need is a slim row with *needed again*. The three changes are useVariationTypes'.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { FollowsMark } from "../../shared/variation_parts.js";
import { directionsOf } from "./variation_model.js";
import type { Cell } from "./variation_model.js";
import type { Act, AnimType, Character } from "./state.js";
import { t } from "../../lib/i18n.js";

export type VariationTypes = {
  makeOwn: (type: AnimType, cell: Cell) => void;
  notNeeded: (type: AnimType) => void;
  neededAgain: (type: AnimType) => void;
};

// Making a followed type its own (`/catalog/animations/save` with the variation's id), saying it
// is not needed (its requirement removed) and needed again (back to what the base requires).
export function useVariationTypes(character: Character, act: Act): VariationTypes {
  const require = (type: AnimType, mode: "remove" | "default", said: string) =>
    act(api.catalog.setRequirement({ character_id: character.id, anim_type_id: type.id, mode }), said);
  return {
    makeOwn: (type, cell) => {
      act(api.catalog.animations.save({ character_id: character.id, anim_type_id: type.id, directions: directionsOf(cell), status: "planned" }),
        t("{type} is {name}'s own now", { type: type.name, name: character.name }));
    },
    notNeeded: (type) => { require(type, "remove", t("{name} does not need {type}", { name: character.name, type: type.name })); },
    neededAgain: (type) => { require(type, "default", t("{name} needs {type} again", { name: character.name, type: type.name })); },
  };
}

type FollowedCardProps = { type: AnimType; cell: Cell; ways: VariationTypes; children: Children };

// A type the variation follows: the base's lines (children), faded, and the two ways out.
export function FollowedCard({ type, cell, ways, children }: FollowedCardProps): JSX.Element {
  return (
    <div class="cat-sheet-card follows">
      <div class="cat-row"><b class="grow">{type.name}</b><FollowsMark /></div>
      <div class="follows-body">{children}</div>
      <div class="cat-row">
        <span class="hint grow">{t("nothing to make unless it should look different")}</span>
        <button type="button" class="btn text small" onClick={() => ways.notNeeded(type)}>{t("not needed")}</button>
        <button type="button" class="btn tonal small" onClick={() => ways.makeOwn(type, cell)}>{t("make its own")}</button>
      </div>
    </div>
  );
}

type NotNeededRowProps = { type: AnimType; ways: VariationTypes };

// A type of the base's the variation does not need.
export function NotNeededRow({ type, ways }: NotNeededRowProps): JSX.Element {
  return (
    <div class="cat-sheet-skip">
      <b>{type.name}</b><span class="hint grow">{t("not needed")}</span>
      <button type="button" class="btn text small" onClick={() => ways.neededAgain(type)}>{t("needed again")}</button>
    </div>
  );
}
