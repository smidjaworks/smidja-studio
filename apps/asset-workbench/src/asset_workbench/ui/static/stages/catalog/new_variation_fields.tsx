// The new-variation dialog's own fields (new_variation.tsx), a tool (approved 2026-12-19, D24):
// how it starts heads the left, because it decides which pictures go in; its name (with the line
// that says a different person is a character of their own), the item (from items) and what it
// owns from the start stand in the column beside the edit dialog's prompt, pipeline and options.

import type { JSX } from "preact";
import { Segmented } from "../../ui/toggles.js";
import { Captioned, TextField } from "../../ui/fields.js";
import { SelectBox } from "../../ui/select.js";
import { ChipGroup } from "../../ui/chip.js";
import { PaneBar } from "../../ui/two_pane.js";
import { t, tw } from "../../lib/i18n.js";
import { STARTS, requiredTypes } from "./new_variation_model.js";
import type { Start } from "./new_variation_model.js";
import type { Choices } from "./new_variation.js";
import type { CatalogData, Character } from "./state.js";

// What each way of starting does, said under the switch.
function startHint(start: Start): string {
  if (start === "her") return t("her picture goes in as picture 1; the words say what is different");
  if (start === "have") return t("a picture already kept becomes its portrait; nothing is rendered");
  if (start === "items") return t("her picture and the item's go in; the first result becomes its portrait");
  return t("recolour opens on her picture, with “a variation in the catalog” ticked");
}

// The head of the left pane: how the variation starts.
export function StartBar({ choices }: { choices: Choices }): JSX.Element {
  return (
    <PaneBar>
      <span class="field-cap">{t("start from")}</span>
      <Segmented label={t("start from")} value={choices.start} onChange={choices.setStart}
        options={STARTS.map(([value, label]) => [value, tw(label)])} />
      <span class="hint nv-start-hint">{startHint(choices.start)}</span>
    </PaneBar>
  );
}

type VariationFieldsProps = { base: Character; data: CatalogData; choices: Choices };

// Its name, and that another person is a character of their own.
export function NameField({ base, choices }: Omit<VariationFieldsProps, "data">): JSX.Element | null {
  if (choices.start === "recolour") return null;
  return (
    <Captioned label={t("name")}>
      <TextField bare label={t("name")} value={choices.name} placeholder={t("Fire form")}
        onInput={(event) => choices.setName(event.currentTarget.value)} />
      <span class="hint">{t("a form of {name} · another person (a sister, a rival) is a character of their own, made with + character", { name: base.name })}</span>
    </Captioned>
  );
}

// The item whose picture goes in as picture 2; only items with a picture are offered.
export function ItemField({ choices }: { choices: Choices }): JSX.Element | null {
  if (choices.start !== "items") return null;
  if (!choices.items.length) return <span class="hint">{t("no item has a picture yet; give one a source in the catalog's assets")}</span>;
  return (
    <Captioned label={t("item")}>
      <SelectBox label={t("item")} value={choices.item?.asset.id ?? ""} onChange={(event) => choices.setItemId(event.currentTarget.value)}
        options={choices.items.map((one) => ({ value: one.asset.id, label: one.asset.name, detail: one.slot }))} />
    </Captioned>
  );
}

// The base's required types as chips: a ticked one gets planned rows for the variation now.
export function OwnTypes({ base, data, choices }: VariationFieldsProps): JSX.Element | null {
  if (choices.start === "recolour") return null;
  const types = requiredTypes(data, base);
  return (
    <Captioned label={t("its own from the start")}>
      {types.length > 0 && <ChipGroup label={t("its own from the start")} className="cat-chips row gap-8" value={choices.own} onChange={choices.setOwn}
        options={types.map((type) => [type.id, type.name])} />}
      <span class="hint">{types.length
        ? t("ticked ones are planned for it now; the rest follows {name} until you make them its own", { name: base.name })
        : t("{name} requires no animations yet; the variation follows her in all she gets", { name: base.name })}</span>
    </Captioned>
  );
}
