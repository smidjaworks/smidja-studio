// A character's details view (TODO canvas 2026-12-19, ok-k1): its fields as FormRows (the
// dialogs' rows), the portrait and what can be made from it in a column beside them, its identity, size,
// description, variant (on a base with variations, what the family calls it), artist and tags, its
// notes, and what it requires, its references, its items and the boards it came from (a new
// character only picks its template). A variation's is variation_details.tsx.

import type { JSX } from "preact";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { FormRow, FormRows } from "../../ui/form_rows.js";
import { ROLE_OPTIONS } from "../../shared/catalog_status.js";
import { countsFor } from "../../shared/game_view.js";
import { t, tc } from "../../lib/i18n.js";
import { hasSide } from "../../lib/sound_sides.js";
import { LinkField } from "./link_field.js";
import { TagsField } from "./fields.js";
import { NO_TEMPLATE } from "./character_model.js";
import { PortraitMake } from "./portrait_make.js";
import type { CharacterDraft } from "./character_model.js";
import { Requirements, SpriteSize, templateOptions } from "./character_requires.js";
import { FromBoard, References } from "./character_links.js";
import { ItemsSection } from "./items_section.js";
import { CharacterSets } from "./character_sets.js";
import { CharacterVoice } from "./character_voice.js";
import { VariationDetails } from "./variation_details.js";
import type { Act, CatalogData, Character, OpenBoard, OpenSet } from "./state.js";

const roleOf = (value: string): Character["role"] => value as Character["role"]; // the role box offers ROLES, the schema's roles

export type CharacterDetailsProps = {
  data: CatalogData;
  draft: CharacterDraft;
  set: (change: Partial<CharacterDraft>) => void;
  live: Character | undefined;
  owed: string[];
  act: Act;
  onOpenSet?: OpenSet;
  onOpenBoard?: OpenBoard;
  onGallery?: () => void;
};

export function CharacterDetails(props: CharacterDetailsProps): JSX.Element {
  const { data, draft, set, live, owed, act, onOpenSet, onOpenBoard, onGallery } = props;
  if (live && live.variant_of) return <VariationDetails {...props} live={live} />;
  const original = data.characters.find((c) => c.id === draft.variant_of);
  const inherited = original ? original.standing_height : null;
  return (
    <div class="cat-details">
      <div class="cat-detail-cols">
        <FormRows label={t("details")}>
          <IdentityFields data={data} draft={draft} set={set} directions={(live ?? draft).directions} />
          <FormRow label={t("standing height")} wide><SpriteSize draft={draft} set={set} character={live} inherited={inherited} hideLabel /></FormRow>
          <VariantFields data={data} draft={draft} set={set} />
          <FormRow label={t("tags")} wide><TagsField tags={draft.tags} onChange={(tags) => set({ tags })} clean={(tag) => tag.toLowerCase()} /></FormRow>
          <FormRow label={t("description")} wide><TextArea bare className="notes-box" rows={2} label={t("description")} placeholder={t("what it is, for whoever draws it")}
            value={draft.description} onInput={(e) => set({ description: e.currentTarget.value })} /></FormRow>
          <FormRow label={t("notes")} wide><TextArea bare className="notes-box" rows={2} label={t("notes")} value={draft.notes}
            onInput={(e) => set({ notes: e.currentTarget.value })} /></FormRow>
        </FormRows>
        <LinkField portrait={true} label={t("portrait")} subject={draft.name.trim()} value={draft.portrait} onChange={(portrait) => set({ portrait })}
          actions={live && live.portrait && <PortraitMake data={data} live={live} owed={owed} act={act} onOpenSet={onOpenSet} />} />
      </div>
      {!live
        ? <NewRequires data={data} draft={draft} set={set} />
        : <><Requirements data={data} character={live} act={act} />
          <References character={live} act={act} onGallery={onGallery} />
          <ItemsSection data={data} character={live} act={act} />
          <CharacterSets data={data} character={live} onOpenSet={onOpenSet} />
          {hasSide("voices") && <CharacterVoice character={live} />}
          <FromBoard character={live} act={act} onOpenBoard={onOpenBoard} /></>}
    </div>
  );
}

type DraftFieldsProps = { data: CatalogData; draft: CharacterDraft; set: (change: Partial<CharacterDraft>) => void };

// Name, role and how many directions it faces (as the game's view allows).
function IdentityFields({ data, draft, set, directions }: DraftFieldsProps & { directions: number }): JSX.Element {
  return (
    <>
      <FormRow label={t("name")}><TextField bare label={t("name")} value={draft.name} placeholder={t("Fox Girl")} onInput={(e) => set({ name: e.currentTarget.value })} /></FormRow>
      <FormRow label={t("role")}><SelectBox label={t("role")} value={draft.role} options={ROLE_OPTIONS}
        onChange={(e) => set({ role: roleOf(e.currentTarget.value) })} /></FormRow>
      <FormRow label={t("directions")} hint={t("how many sides its sheets are drawn from")}>
        <Segmented label={t("directions")} value={draft.directions} onChange={(n) => set({ directions: n })}
          options={countsFor(data.game && data.game.view, directions).map((n): Segment => [n, n])} /></FormRow>
    </>
  );
}

// What it is a variation of (a base with variations: what the family strip calls it), its artist and its license.
function VariantFields({ data, draft, set }: DraftFieldsProps): JSX.Element {
  const originals = data.characters.filter((c) => !c.variant_of && c.id !== draft.id);
  const hasVariations = !!draft.id && data.characters.some((c) => c.variant_of === draft.id);
  return (
    <>
      {hasVariations
        ? <FormRow label={t("called among its variations")}><TextField bare label={t("called among its variations")} value={draft.variation_label}
            placeholder={t("the base")} maxLength={64} onInput={(e) => set({ variation_label: e.currentTarget.value })} /></FormRow>
        : <FormRow label={t("variation of")}><SelectBox label={t("variation of")} value={draft.variant_of || ""} placeholder={tc("catalog", "none")}
            options={[{ value: "", label: tc("catalog", "none") }, ...originals.map((c) => ({ value: c.id, label: c.name }))]}
            onChange={(e) => set({ variant_of: e.currentTarget.value })} /></FormRow>}
      <FormRow label={t("artist")}><TextField bare label={t("artist")} placeholder={t("who drew it")} value={draft.artist}
        onInput={(e) => set({ artist: e.currentTarget.value })} /></FormRow>
      <FormRow label={t("licence")}><TextField bare label={t("licence")} placeholder={t("CC0, own work…")} value={draft.license}
        onInput={(e) => set({ license: e.currentTarget.value })} /></FormRow>
    </>
  );
}

// A new character only picks its template; what it requires can change once it is added.
function NewRequires({ data, draft, set }: DraftFieldsProps): JSX.Element {
  return (
    <div class="cat-section"><div class="cat-row"><h3>{t("requires")}</h3>
      <SelectBox label={t("template")} value={draft.template_id || NO_TEMPLATE} placeholder={t("no template")} options={templateOptions(data)}
        onChange={(e) => set({ template_id: e.currentTarget.value })} />
      <span class="hint">{draft.variant_of ? t("a variation starts with its base's template unless you pick one") : t("you can change what it requires once it is added")}</span></div></div>
  );
}
