// A character's details view: the portrait and what can be made from it, its identity, size,
// description, variant, artist and tags, its notes, and what it requires, its references and the
// boards it came from (a new character only picks its template).

import type { JSX } from "preact";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { MenuButton } from "../../ui/menus.js";
import { useBanner } from "../../ui/banner.js";
import { makeItems, runMake } from "../../shared/make_list.js";
import type { MakeContext, MakeSubject } from "../../shared/make_list.js";
import { ROLE_OPTIONS } from "../../shared/catalog_status.js";
import { countsFor } from "../../shared/game_view.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { LinkField } from "./link_field.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { Field, NotesField, TagsField } from "./fields.js";
import { NO_TEMPLATE } from "./character_model.js";
import { missingCells } from "./cell_drawer.js";
import { openDirections } from "./directions.js";
import type { CharacterDraft } from "./character_model.js";
import { Requirements, SpriteSize, templateOptions } from "./character_requires.js";
import { FromBoard, References } from "./character_links.js";
import type { Act, CatalogData, Character, OpenBoard, OpenSet } from "./state.js";

type MoveResult = { name: string };

const roleOf = (value: string): Character["role"] => value as Character["role"]; // the role box offers ROLES, the schema's roles

type PortraitMakeProps = { data: CatalogData; live: Character; owed: string[]; act: Act; onOpenSet?: OpenSet };

// The portrait as the make list reads it; one that is not a picture in assets has nothing to start from.
function portraitSubject(live: Character, byId: ReturnType<typeof useLibrary>["byId"]): MakeSubject {
  const ref = live.portrait ? live.portrait.ref : "";
  return { key: "library:" + ref, name: live.name, library: ref, step: "portrait", isPicture: true,
    seed: byId.get(ref)?.seed ?? null, thumb: linkThumb(live.portrait, byId, 320) };
}

// make ▾ under a saved portrait: the make list (shared/make_list.tsx), the same entries as a
// tile's menu, with the catalog's own lines under change view and make moves. A portrait that is
// not a picture in assets keeps the entries, disabled, with the why.
function PortraitMake({ data, live, owed, act, onOpenSet }: PortraitMakeProps): JSX.Element {
  const showBanner = useBanner();
  const { byId } = useLibrary();
  const isInAssets = !!live.portrait && live.portrait.kind === "library" && live.portrait.ok !== false;
  // The sheet a move set made, opened in the build half of the open project.
  const openSheet = (result: MoveResult, stage: string) => api.projects.list()
    .then((d) => {
      const here = (d.entries || []).find((e) => e.is_active);
      if (here && onOpenSet) onOpenSet({ project_path: here.path, set: result.name }, stage);
    })
    .catch(() => null);
  const refresh = () => { act(Promise.resolve(), null); };
  // The moves with sides to make from one they have; a character facing one way has none.
  const cells = live.directions > 1 ? missingCells(data, live) : null;
  const context: MakeContext = {
    directions: cells && { open: cells.length ? () => openDirections(cells[0].open) : null },
    character: { id: live.id, name: live.name, directions: live.directions, owed },
    blocked: isInAssets ? null : t("the portrait is not a picture in assets; link one from assets first"),
    hints: { ...(cells && cells.length ? { directions: cells.map((cell) => tn(cell.count, "{type}: {n} side", "{type}: {n} sides", { type: cell.type })).join(" · ") } : {}),
      rotate: t("the other sides of the portrait, as references"),
      moves: owed.length ? tn(owed.length, "{n} owed: {names}", "{n} owed: {names}", { names: owed.join(", ") }) : t("a clip per move, onto one sheet") },
    rotate: { onAdded: refresh },
    moves: { onOpen: openSheet, onClosed: refresh },
    recolour: { onMade: refresh },
  };
  const subjects = [portraitSubject(live, byId)];
  return <MenuButton caret className="grow" label={t("make")} title={t("make more from the portrait")} items={makeItems(subjects, context)}
    onPick={(id) => { runMake(id, subjects, context).catch((error) => showBanner.error(error)); }} />;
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
  onGallery?: () => void;
};

export function CharacterDetails({ data, draft, set, live, owed, act, onOpenSet, onOpenBoard, onGallery }: CharacterDetailsProps): JSX.Element {
  const original = data.characters.find((c) => c.id === draft.variant_of);
  const inherited = original ? original.standing_height : null;
  return (
    <div class="cat-details">
      <div class="cat-portrait-row">
        <LinkField portrait={true} label={t("portrait")} subject={draft.name.trim()} value={draft.portrait} onChange={(portrait) => set({ portrait })}
          actions={live && live.portrait && <PortraitMake data={data} live={live} owed={owed} act={act} onOpenSet={onOpenSet} />} />
        <div class="cat-portrait-fields">
          <IdentityFields data={data} draft={draft} set={set} directions={(live ?? draft).directions} />
          <SpriteSize draft={draft} set={set} character={live} inherited={inherited} />
          <NotesField label={t("description")} rows={2} value={draft.description} onChange={(description) => set({ description })} />
          <VariantFields data={data} draft={draft} set={set} />
          <TagsField tags={draft.tags} onChange={(tags) => set({ tags })} clean={(tag) => tag.toLowerCase()} />
        </div>
      </div>
      <NotesField rows={2} value={draft.notes} onChange={(notes) => set({ notes })} />
      {!live
        ? <NewRequires data={data} draft={draft} set={set} />
        : <><Requirements data={data} character={live} act={act} />
          <References character={live} act={act} onGallery={onGallery} />
          <FromBoard character={live} act={act} onOpenBoard={onOpenBoard} /></>}
    </div>
  );
}

type DraftFieldsProps = { data: CatalogData; draft: CharacterDraft; set: (change: Partial<CharacterDraft>) => void };

// Name, role and how many directions it faces (as the game's view allows).
function IdentityFields({ data, draft, set, directions }: DraftFieldsProps & { directions: number }): JSX.Element {
  return (
    <div class="cat-grid3 identity">
      <TextField label={t("name")} value={draft.name} placeholder={t("Fox Girl")} onInput={(e) => set({ name: e.currentTarget.value })} />
      <Field label={t("role")}>
        <SelectBox label={t("role")} value={draft.role} options={ROLE_OPTIONS}
          onChange={(e) => set({ role: roleOf(e.currentTarget.value) })} /></Field>
      <Field label={t("directions")}>
        <Segmented wide label={t("directions")} value={draft.directions} onChange={(n) => set({ directions: n })}
          options={countsFor(data.game && data.game.view, directions).map((n): Segment => [n, n])} /></Field>
    </div>
  );
}

// What it is a variant of, its artist and its license.
function VariantFields({ data, draft, set }: DraftFieldsProps): JSX.Element {
  const originals = data.characters.filter((c) => !c.variant_of && c.id !== draft.id);
  return (
    <div class="cat-grid3">
      <Field label={t("variant of")}>
        <SelectBox label={t("variant of")} value={draft.variant_of || ""} placeholder={t("not a variant")}
          options={[{ value: "", label: t("not a variant") }, ...originals.map((c) => ({ value: c.id, label: c.name }))]}
          onChange={(e) => set({ variant_of: e.currentTarget.value })} /></Field>
      <TextField label={t("artist")} value={draft.artist} onInput={(e) => set({ artist: e.currentTarget.value })} />
      <TextField label={t("license")} value={draft.license} onInput={(e) => set({ license: e.currentTarget.value })} />
    </div>
  );
}

// A new character only picks its template; what it requires can change once it is added.
function NewRequires({ data, draft, set }: DraftFieldsProps): JSX.Element {
  return (
    <div class="cat-section"><div class="cat-row"><h3>{t("requires")}</h3>
      <SelectBox label={t("template")} value={draft.template_id || NO_TEMPLATE} placeholder={t("no template")} options={templateOptions(data)}
        onChange={(e) => set({ template_id: e.currentTarget.value })} />
      <span class="hint">{draft.variant_of ? t("a variant starts with its original's template unless you pick one") : t("you can change what it requires once it is added")}</span></div></div>
  );
}
