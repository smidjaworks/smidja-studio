// A variation's details view (variations canvas 2026-11-17, C1), in two halves. *Its own*: its
// portrait (and what can be made from it), its name, what is different, its gallery's references,
// its items, notes and tags, edited as a base's are. *Follows the base*: what it shares with the
// base, shown and not offered here (the server keeps role, directions and template equal to the
// base's): role, directions, template, its standing height (its own once typed; empty is the
// base's), its sounds and scenes, the ties (shared) and the story (the base's; its own lines later).

import type { JSX } from "preact";
import { TextField } from "../../ui/fields.js";
import { Facts } from "../../ui/facts.js";
import type { Fact } from "../../ui/facts.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { hasSide } from "../../lib/sound_sides.js";
import { LinkField } from "./link_field.js";
import { NotesField, TagsField } from "./fields.js";
import { SpriteSize } from "./character_requires.js";
import { FromBoard, References } from "./character_links.js";
import { ItemsSection } from "./items_section.js";
import { CharacterSets } from "./character_sets.js";
import { CharacterVoice } from "./character_voice.js";
import { tiesOf } from "./relation_model.js";
import { familyOf } from "./variation_model.js";
import { FollowsMark } from "../../shared/variation_parts.js";
import { PortraitMake } from "./portrait_make.js";
import type { CharacterDetailsProps } from "./character_details.js";
import type { CatalogData, Character } from "./state.js";

type VariationDetailsProps = CharacterDetailsProps & { live: Character };

export function VariationDetails({ data, draft, set, live, owed, act, onOpenSet, onOpenBoard, onGallery }: VariationDetailsProps): JSX.Element {
  const { base } = familyOf(data, live);
  return (
    <div class="var-details">
      <div class="var-own">
        <h3>{t("its own")}</h3>
        <div class="cat-portrait-row">
          <LinkField portrait={true} label={t("portrait")} subject={draft.name.trim()} value={draft.portrait} onChange={(portrait) => set({ portrait })}
            actions={live.portrait && <PortraitMake data={data} live={live} owed={owed} act={act} onOpenSet={onOpenSet} />} />
          <div class="cat-portrait-fields">
            <TextField label={t("name")} value={draft.name} placeholder={t("Fire form")} onInput={(e) => set({ name: e.currentTarget.value })} />
            <NotesField label={t("what is different")} rows={3} value={draft.description} onChange={(description) => set({ description })} />
            <TagsField tags={draft.tags} onChange={(tags) => set({ tags })} clean={(tag) => tag.toLowerCase()} />
          </div>
        </div>
        <References character={live} act={act} onGallery={onGallery} />
        <ItemsSection data={data} character={live} act={act} />
        <NotesField rows={2} value={draft.notes} onChange={(notes) => set({ notes })} />
        <CharacterSets data={data} character={live} onOpenSet={onOpenSet} />
        {hasSide("voices") && <CharacterVoice character={live} />}
        <FromBoard character={live} act={act} onOpenBoard={onOpenBoard} />
      </div>
      <div class="var-follows">
        <h3>{t("follows the base")}</h3>
        <span class="hint">{t("{name}'s, shared by every variation", { name: base.name })}</span>
        <Facts columns={1} items={followedFacts(data, live, base)} label={t("follows the base")} />
        <SpriteSize draft={draft} set={set} character={live} inherited={base.standing_height} />
      </div>
    </div>
  );
}

// What it shares with the base, and what it has of its own where it may have some.
function followedFacts(data: CatalogData, live: Character, base: Character): Fact[] {
  const template = data.templates.find((one) => one.id === base.template_id);
  const scenes = (id: string) => data.scenes.filter((s) => s.character_id === id).length;
  const ownOr = (own: number, ofBase: number, say: (n: number) => string) =>
    (own ? t("{what} · its own", { what: say(own) }) : <><FollowsMark /> {say(ofBase)}</>);
  return [
    [t("role"), tw(base.role)],
    [t("directions"), tn(base.directions, "{n} direction", "{n} directions")],
    [t("template"), template ? template.name : t("no template")],
    [t("sounds"), ownOr(live.sounds.length, base.sounds.length, (n) => tn(n, "{n} sound", "{n} sounds"))],
    [t("scenes"), ownOr(scenes(live.id), scenes(base.id), (n) => tn(n, "{n} scene", "{n} scenes"))],
    [t("relations"), t("{ties} · shared", { ties: tn(tiesOf(data.character_relations, base.id).length, "{n} tie", "{n} ties") })],
    [t("story"), t("{name}'s · its own lines later", { name: base.name }), { dim: true }],
  ];
}
