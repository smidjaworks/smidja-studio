// The family strip under a character's name (variations canvas 2026-11-17, S1): a VariationChip
// for the base (its label, or "the base") and one per variation (what it owns and follows), then
// "+ a variation…". Picking a chip opens that character, as the list does, so every view below
// shows the one picked. Drawn only for a character that has variations or is one.

import type { JSX } from "preact";
import { IconPlus } from "../../ui/icons.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { VariationChip } from "../../shared/variation_parts.js";
import { baseLabel, familyOf, ownText, variationRowOf } from "./variation_model.js";
import type { CatalogData, Character, CoverageMatrix } from "./state.js";
import { t } from "../../lib/i18n.js";

type FamilyStripProps = {
  data: CatalogData;
  matrix: CoverageMatrix;
  character: Character;
  onChoose: (id: string) => void;
  onNewVariation: (base: Character) => void;
};

export function FamilyStrip({ data, matrix, character, onChoose, onNewVariation }: FamilyStripProps): JSX.Element | null {
  const { byId } = useLibrary();
  const { base, variations } = familyOf(data, character);
  if (!variations.length && !character.variant_of) return null;
  return (
    <div class="var-strip row gap-8" role="group" aria-label={t("{name} and its variations", { name: base.name })}>
      <VariationChip name={baseLabel(base)} hint={base.variation_label ? t("the base") : base.name} src={linkThumb(base.portrait, byId, 96)}
        isOn={base.id === character.id} onClick={() => onChoose(base.id)} />
      {variations.map((variation) => <VariationChip key={variation.id} name={variation.name} hint={ownText(variationRowOf(matrix, variation.id))}
        src={linkThumb(variation.portrait, byId, 96)} isOn={variation.id === character.id} onClick={() => onChoose(variation.id)} />)}
      <button type="button" class="btn text small" onClick={() => onNewVariation(base)}><IconPlus size="sm" /> {t("a variation…")}</button>
    </div>
  );
}
