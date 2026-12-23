// A character's frame sets (sets and characters canvas 2026-11-23, C1): the sets whose row names it
// (ADR 0007, `character_id`), and on a base each of its variations' under *variation · <name>*,
// so the catalog and the assets' *by character* tree say the same tree. A set opens where it would
// resume; *in assets →* shows every set. A set is given its character by *belongs to…* (the set
// bar, the tree), or by being made from the character's renders or linked from its slots.

import type { JSX } from "preact";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { CatFold } from "./cat_fold.js";
import type { CatalogData, Character, OpenSet } from "./state.js";
import { t, tn } from "../../lib/i18n.js";
import { placeHref } from "../../lib/route.js";

type GameSet = Answer<"getCatalogFramesets">["projects"][number]["sets"][number] & { project_path: string };

// Every set of the game's folders once, by its id; a set with no row has no character to name.
function setsWithRows(answer: Answer<"getCatalogFramesets"> | null): GameSet[] {
  const byId = new Map<string, GameSet>();
  for (const project of answer ? answer.projects : []) {
    for (const set of project.sets) if (set.id && !byId.has(set.id)) byId.set(set.id, { ...set, project_path: project.path });
  }
  return [...byId.values()].sort((a, b) => a.name.localeCompare(b.name));
}

function SetLinks({ sets, onOpenSet }: { sets: GameSet[]; onOpenSet?: OpenSet }): JSX.Element {
  return (
    <div class="cat-row cat-sets">
      {sets.map((set) => (
        <button key={set.id ?? set.name} type="button" class="btn tonal small" disabled={!onOpenSet} title={t("open {name}", { name: set.name })}
          onClick={() => onOpenSet && onOpenSet({ project_path: set.project_path, set: set.name })}>
          {set.name} <span class="hint">{tn(set.count, "{n} frame", "{n} frames")}</span></button>
      ))}
    </div>
  );
}

type CharacterSetsProps = { data: CatalogData; character: Character; onOpenSet?: OpenSet };

export function CharacterSets({ data, character, onOpenSet }: CharacterSetsProps): JSX.Element {
  const [answer] = useAnswer(() => api.catalog.framesets(), [character.id, character.updated], { empty: null });
  const sets = setsWithRows(answer);
  const own = sets.filter((set) => set.character_id === character.id);
  const variations = data.characters.filter((one) => one.variant_of === character.id)
    .map((variation) => ({ variation, sets: sets.filter((set) => set.character_id === variation.id) }))
    .filter((branch) => branch.sets.length > 0);
  const count = own.length + variations.reduce((sum, branch) => sum + branch.sets.length, 0);
  return (
    <CatFold id="sets" className="cat-sets-section" title={t("frame sets")} summary={count ? tn(count, "{n} set", "{n} sets") : t("none yet")}>
      <div class="cat-row">
        <span class="hint">{count ? t("the sets that belong to it") : t("no set belongs to it yet; say whose a set is with belongs to… on it")}</span>
        <span class="grow"></span>
        <a class="btn text small" href={placeHref("assets", { state: "all", kind: "frameset" })}>{t("in assets →")}</a></div>
      {own.length > 0 && <SetLinks sets={own} onOpenSet={onOpenSet} />}
      {variations.map(({ variation, sets: theirs }) => (
        <div key={variation.id}>
          <span class="field-cap">{t("variation · {name}", { name: variation.name })}</span>
          <SetLinks sets={theirs} onOpenSet={onOpenSet} />
        </div>
      ))}
    </CatFold>
  );
}
