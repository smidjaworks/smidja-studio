// A character form's head (variations canvas 2026-11-17, S1): on the first line its portrait, its
// name and facts, make ▾ (a variation, described or by hand), ⋯ (remove…, ok-a3), *not saved* and add or save; under it the family strip
// (family_strip.tsx) when it has variations or is one; then the view switch on a line of its own,
// so a long name never wraps a word a line beside ten views. A variation's name reads under its
// base's ("Snow Fox Noble · Fire form").

import type { JSX } from "preact";
import { Segmented } from "../../ui/toggles.js";
import { IconPencil, IconPlay, IconSparkles } from "../../ui/icons.js";
import { MenuButton } from "../../ui/menus.js";
import { Thumb } from "../../shared/thumb.js";
import { Avatar } from "../../shared/catalog_status.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { tiesOf } from "./relation_model.js";
import type { CharacterStory } from "./story_view.js";
import { CatalogRemoveDialog } from "../../shared/catalog_removal.js";
import { RemoveInMore } from "./fields.js";
import { neededOf } from "./character_model.js";
import type { CharacterDraft } from "./character_model.js";
import { FamilyStrip } from "./family_strip.js";
import { familyOf, ownText, rowOf, variationRowOf } from "./variation_model.js";
import type { CatalogData, Character, CoverageMatrix } from "./state.js";
import { t, tc, tn, tw } from "../../lib/i18n.js";

export type View = "details" | "gallery" | "sheets" | "scenes" | "story" | "reel" | "sides" | "moves" | "sounds" | "relations";

// A view's name and how many it holds.
const counted = (label: string, n: number | string): JSX.Element => <>{label} <span class="n">{n}</span></>;

// A character is seen several ways: its details, its gallery (gallery.tsx), its sheets, its scenes,
// where the story names it (story_view.tsx; the count is its quests and dialogs, once read), its
// reel, its sides, its sounds (sounds_view.tsx) and its ties to the others (relations_view.tsx).
function views(data: CatalogData, matrix: CoverageMatrix, character: Character, story: CharacterStory | null): Segment[] {
  const row = rowOf(matrix, character.id);
  const slots = data.animations.filter((a) => a.character_id === character.id && (a.sheet_ref || a.anim_ref)).length;
  const scenes = data.scenes.filter((s) => s.character_id === character.id).length;
  const inStory: Segment = ["story", <>{t("story")} {story && <span class="n">{story.counts.places}</span>}</>];
  const related: Segment = ["relations", counted(t("relations"), tiesOf(data.character_relations, character.id).length)];
  const inGallery: Segment = ["gallery", counted(t("gallery"), (character.references || []).length)];
  const sheets = `${slots}${row && row.total ? "/" + row.total : ""}`;
  // The moves the game needs of it, and how many of those are made.
  const needed = neededOf(data, row);
  const made = needed.filter((need) => need.status === "approved").length;
  const moves: Segment = ["moves", needed.length ? counted(t("moves"), `${made}/${needed.length}`) : t("moves")];
  return [["details", t("details")], inGallery,
    ["sheets", counted(t("sheets"), sheets)], ["scenes", counted(t("scenes"), scenes)], inStory,
    ["reel", <><IconPlay size="sm" /> {t("reel")}</>], ["sides", t("sides")], moves, ["sounds", counted(t("sounds"), character.sounds.length)], related];
}

type CharacterHeadProps = {
  data: CatalogData;
  matrix: CoverageMatrix;
  draft: CharacterDraft;
  live: Character | undefined;
  story: CharacterStory | null;
  view: View;
  onView: (view: View) => void;
  onFillIn: (id: string) => void;
  onNewVariation: (base: Character) => void;
  onChoose: (id: string) => void;
  isSaving: boolean;
  isUnsaved: boolean;
  onRevert: () => void;
  onSave: () => unknown;
  onRemove: () => unknown;
  onCancel: (() => void) | null;
};

// What the head says while the form holds something save has not written, and the way back.
function Unsaved({ onRevert }: { onRevert: () => void }): JSX.Element {
  return (
    <>
      <span class="hint" role="status"><span class="tabstrip-dot" aria-hidden="true"></span> {t("not saved")}</span>
      <button type="button" class="btn text small" title={t("put the form back as it is saved")} onClick={onRevert}>{t("revert")}</button>
    </>
  );
}

type MakeMenuProps = { data: CatalogData; live: Character; onFillIn: (id: string) => void; onNewVariation: (base: Character) => void };

// make ▾: one thing, a variation of the base (of her base, on a variation), two ways in: described in
// a sentence (the bar at the catalog's foot), or filled in by hand (an empty form that follows the base).
function MakeMenu({ data, live, onFillIn, onNewVariation }: MakeMenuProps): JSX.Element {
  const { base } = familyOf(data, live);
  const group = t("a variation of {name}", { name: base.name });
  const items = [
    { id: "describe", group, label: t("describe it…"), icon: <IconSparkles size="md" />, desc: t("one sentence; its picture is rendered from the portrait") },
    { id: "by-hand", group, label: t("fill it in by hand…"), icon: <IconPencil size="md" />, desc: t("an empty form that follows {name}", { name: base.name }) },
  ];
  return <MenuButton label={tc("catalog", "make")} name={t("make a variation")} caret items={items}
    onPick={(id) => (id === "describe" ? onNewVariation(base) : onFillIn(base.id))} />;
}

// The line under the name: a variation's base and what it owns; a base's role, directions, how much
// is approved and how many variations it has.
function headHint(data: CatalogData, matrix: CoverageMatrix, draft: CharacterDraft, live: Character | undefined): string {
  if (!live) return "";
  const { base, variations } = familyOf(data, live);
  if (live.variant_of) return [t("a variation of {name}", { name: base.name }), ownText(variationRowOf(matrix, live.id))].join(" · ");
  const row = rowOf(matrix, live.id);
  const parts = [tw(draft.role), tn(draft.directions, "{n} direction", "{n} directions")];
  if (row && row.total) parts.push(t("{n} of {count} approved", { n: row.done, count: row.total }));
  if (variations.length) parts.push(tn(variations.length, "the base of {n} variation", "the base of {n} variations"));
  return parts.join(" · ");
}

// Its name; a variation's under its base's.
function HeadName({ data, draft, live }: Pick<CharacterHeadProps, "data" | "draft" | "live">): JSX.Element {
  if (!draft.id) return <h2>{draft.variant_of ? t("New variation") : t("New character")}</h2>;
  const base = live && live.variant_of ? familyOf(data, live).base : null;
  return <h2>{base && <span class="cat-head-base">{base.name} · </span>}{draft.name || t("Character")}</h2>;
}

// The portrait, 56px; its initials while there is none.
function HeadPicture({ draft }: { draft: CharacterDraft }): JSX.Element {
  const { byId } = useLibrary();
  const src = linkThumb(draft.portrait, byId, 112);
  return src ? <span class="cat-head-pic checker"><Thumb src={src} lazy={false} /></span> : <Avatar name={draft.name || "?"} size="l" />;
}

export function CharacterHead(props: CharacterHeadProps): JSX.Element {
  const { data, matrix, draft, live, story, view, onView, onFillIn, onNewVariation, onChoose, isSaving, isUnsaved, onRevert, onSave, onRemove, onCancel } = props;
  const isFresh = !draft.id;
  return (
    <div class="cat-head">
      <div class="cat-row head">
        {isFresh ? <span class="av l" aria-hidden="true">+</span> : <HeadPicture draft={draft} />}
        <div class="grow"><HeadName data={data} draft={draft} live={live} />
          <div class="hint">{isFresh ? t("not added yet") : headHint(data, matrix, draft, live)}</div></div>
        {live && <MakeMenu data={data} live={live} onFillIn={onFillIn} onNewVariation={onNewVariation} />}
        {live && <RemoveInMore name={draft.name}
          dialog={(onClose) => <CatalogRemoveDialog kind="character" id={live?.id ?? ""} name={draft.name} onConfirm={onRemove} onClose={onClose} />} />}
        {isUnsaved && !isFresh && <Unsaved onRevert={onRevert} />}
        {isFresh && onCancel && <button type="button" class="btn text" onClick={onCancel}>{t("cancel")}</button>}
        <button type="button" class="btn filled" disabled={!draft.name.trim() || isSaving} aria-busy={isSaving} onClick={onSave}>{isFresh ? t("add") : t("save")}</button>
      </div>
      {live && <FamilyStrip data={data} matrix={matrix} character={live} onChoose={onChoose} onNewVariation={onNewVariation} />}
      {live && <div class="cat-row"><Segmented label={t("show")} className="cat-views" value={view} onChange={onView} options={views(data, matrix, live, story)} /></div>}
    </div>
  );
}
