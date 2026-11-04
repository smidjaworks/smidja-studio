// A character's details view: the portrait and what can be made from it, its identity, size,
// description, variant, artist and tags, its notes, and what it requires, its references and the
// boards it came from (a new character only picks its template).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { IconCompass, IconFilm } from "../../ui/icons.js";
import { MenuButton } from "../../ui/menus.js";
import { RotateDialog } from "../../shared/rotate_dialog.js";
import type { RotateSource } from "../../shared/rotate_model.js";
import { MovesDialog } from "../build/moves.js";
import { ROLES } from "../../shared/catalog_status.js";
import { countsFor } from "../../shared/game_view.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { LinkField } from "./link_field.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { Field, NotesField, TagsField } from "./fields.js";
import { NO_TEMPLATE } from "./character_model.js";
import type { CharacterDraft } from "./character_model.js";
import { Requirements, SpriteSize, templateOptions } from "./character_requires.js";
import { FromBoard, References } from "./character_links.js";
import type { Act, CatalogData, Character, OpenBoard, OpenSet } from "./state.js";

type MoveResult = { name: string };
type MovesCharacter = { id: string; name: string; directions: number; owed: string[] };
type MovesDialogProps = { source: RotateSource; character: MovesCharacter; onClose: () => void; onOpen: (result: MoveResult, stage: string) => unknown };
// build/moves.js is still JavaScript: its defaults (`character = null`) read as null, so its props are named here.
const Moves = MovesDialog as unknown as (props: MovesDialogProps) => JSX.Element;

const roleOf = (value: string): Character["role"] => value as Character["role"]; // the role box offers ROLES, the schema's roles

type PortraitMakeProps = { live: Character; owed: string[]; act: Act; onOpenSet?: OpenSet };

// make ▾ under a saved portrait: its other views (rotate), or a clip per move onto one sheet.
function PortraitMake({ live, owed, act, onOpenSet }: PortraitMakeProps): JSX.Element {
  const [isRotating, setRotating] = useState(false);
  const [isMoving, setMoving] = useState(false);
  const { byId } = useLibrary();
  const ref = live.portrait ? live.portrait.ref : "";
  const source: RotateSource = { key: "library:" + ref, name: live.name, library: ref, step: "portrait",
    seed: byId.get(ref)?.seed ?? null, thumb: linkThumb(live.portrait, byId, 320) };
  // The sheet a move set made, opened in the build half of the open project.
  const openSheet = (result: MoveResult, stage: string) => api.projects.list()
    .then((d) => {
      const here = (d.entries || []).find((e) => e.is_active);
      if (here && onOpenSet) onOpenSet({ project_path: here.path, set: result.name }, stage);
    })
    .catch(() => null);
  const items: MenuItem[] = [
    { id: "views", label: t("other views…"), icon: <IconCompass size="md" />, desc: t("the other sides of the portrait, as references") },
    { id: "moves", label: t("moves…"), icon: <IconFilm size="md" />,
      desc: owed.length ? tn(owed.length, "{n} owed: {names}", "{n} owed: {names}", { names: owed.join(", ") }) : t("a clip per move, onto one sheet") },
  ];
  return (
    <>
      <MenuButton caret className="grow" label={t("make")} title={t("make more from the portrait")} items={items}
        onPick={(id) => (id === "views" ? setRotating(true) : setMoving(true))} />
      {isRotating && <RotateDialog character={{ id: live.id, name: live.name }} onClose={() => setRotating(false)}
        source={source} onAdded={() => act(Promise.resolve(), null)} />}
      {isMoving && <Moves onClose={() => { setMoving(false); act(Promise.resolve(), null); }}
        character={{ id: live.id, name: live.name, directions: live.directions, owed }}
        onOpen={openSheet} source={source} />}
    </>
  );
}

export type CharacterDetailsProps = {
  data: CatalogData;
  draft: CharacterDraft;
  set: (change: Partial<CharacterDraft>) => void;
  live: Character | undefined;
  owed: string[];
  act: Act;
  onOpenSet?: OpenSet;
  onOpenBoard?: OpenBoard;
};

export function CharacterDetails({ data, draft, set, live, owed, act, onOpenSet, onOpenBoard }: CharacterDetailsProps): JSX.Element {
  const isRotatable = !!live && !!live.portrait && live.portrait.kind === "library" && live.portrait.ok !== false;
  const original = data.characters.find((c) => c.id === draft.variant_of);
  const inherited = original ? original.standing_height : null;
  return (
    <div class="cat-details">
      <div class="cat-portrait-row">
        <LinkField portrait={true} label="portrait" subject={draft.name.trim()} value={draft.portrait} onChange={(portrait) => set({ portrait })}
          actions={isRotatable && live && <PortraitMake live={live} owed={owed} act={act} onOpenSet={onOpenSet} />} />
        <div class="cat-portrait-fields">
          <IdentityFields data={data} draft={draft} set={set} directions={(live ?? draft).directions} />
          <SpriteSize draft={draft} set={set} character={live} inherited={inherited} />
          <NotesField label="description" rows={2} value={draft.description} onChange={(description) => set({ description })} />
          <VariantFields data={data} draft={draft} set={set} />
          <TagsField tags={draft.tags} onChange={(tags) => set({ tags })} clean={(tag) => tag.toLowerCase()} />
        </div>
      </div>
      <NotesField rows={2} value={draft.notes} onChange={(notes) => set({ notes })} />
      {!live
        ? <NewRequires data={data} draft={draft} set={set} />
        : <><Requirements data={data} character={live} act={act} />
          <References character={live} act={act} />
          <FromBoard character={live} act={act} onOpenBoard={onOpenBoard} /></>}
    </div>
  );
}

type DraftFieldsProps = { data: CatalogData; draft: CharacterDraft; set: (change: Partial<CharacterDraft>) => void };

// Name, role and how many directions it faces (as the game's view allows).
function IdentityFields({ data, draft, set, directions }: DraftFieldsProps & { directions: number }): JSX.Element {
  return (
    <div class="cat-grid3 identity">
      <TextField label="name" value={draft.name} placeholder="Fox Girl" onInput={(e) => set({ name: e.currentTarget.value })} />
      <Field label="role">
        <SelectBox label="role" value={draft.role} options={ROLES}
          onChange={(e) => set({ role: roleOf(e.currentTarget.value) })} /></Field>
      <Field label="directions">
        <Segmented wide label="directions" value={draft.directions} onChange={(n) => set({ directions: n })}
          options={countsFor(data.game && data.game.view, directions).map((n): Segment => [n, n])} /></Field>
    </div>
  );
}

// What it is a variant of, its artist and its license.
function VariantFields({ data, draft, set }: DraftFieldsProps): JSX.Element {
  const originals = data.characters.filter((c) => !c.variant_of && c.id !== draft.id);
  return (
    <div class="cat-grid3">
      <Field label="variant of">
        <SelectBox label="variant of" value={draft.variant_of || ""} placeholder="not a variant"
          options={[{ value: "", label: "not a variant" }, ...originals.map((c) => ({ value: c.id, label: c.name }))]}
          onChange={(e) => set({ variant_of: e.currentTarget.value })} /></Field>
      <TextField label="artist" value={draft.artist} onInput={(e) => set({ artist: e.currentTarget.value })} />
      <TextField label="license" value={draft.license} onInput={(e) => set({ license: e.currentTarget.value })} />
    </div>
  );
}

// A new character only picks its template; what it requires can change once it is added.
function NewRequires({ data, draft, set }: DraftFieldsProps): JSX.Element {
  return (
    <div class="cat-section"><div class="cat-row"><h3>requires</h3>
      <SelectBox label="template" value={draft.template_id || NO_TEMPLATE} placeholder="no template" options={templateOptions(data)}
        onChange={(e) => set({ template_id: e.currentTarget.value })} />
      <span class="hint">{draft.variant_of ? "a variant starts with its original's template unless you pick one" : "you can change what it requires once it is added"}</span></div></div>
  );
}
