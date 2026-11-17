// The characters the game needs: a list, and a form for the one chosen. What a character requires
// is its template's animations, plus the ones added and minus the ones removed here; a template is
// live, so editing it in Setup changes every character that uses it. Template and requirement
// changes are written at once; the other fields are written by save, and until then the form says
// *not saved* and keeps what was typed (character_model.ts) while another character, tab or place
// is looked at; *revert* puts it back as saved. The details view is
// character_details.tsx (its parts character_requires.tsx and character_links.tsx); the draft and
// the body a save sends are character_model.ts's. Her looks (the same body holding or wearing
// other things) are looks.tsx; the list names them under her, and "make ▾" makes a look or a variant.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { IconChecklist, IconPlay, IconPlus } from "../../ui/icons.js";
import { MenuButton } from "../../ui/menus.js";
import { EmptyState } from "../../ui/empty.js";
import { Avatar, Ring } from "../../shared/catalog_status.js";
import { linkThumb, useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { SheetsView } from "./sheets.js";
import { ScenesView } from "./scenes.js";
import { ReelView } from "./reel.js";
import { SidesView } from "./sides.js";
import { SoundsView } from "./sounds_view.js";
import { GalleryView } from "./gallery.js";
import { LooksView } from "./looks.js";
import { freshName, heldText, looksOf } from "./looks_model.js";
import { StoryView, useCharacterStory } from "./story_view.js";
import { RelationsView } from "./relations_view.js";
import { tiesOf } from "./relation_model.js";
import type { CharacterStory } from "./story_view.js";
import * as api from "../../lib/api.js";
import { ConfirmButton } from "./fields.js";
import { blank, bodyOf, castOrder, draftOf, hasUnsaved, keepUnsaved, owedOf, unsavedOf } from "./character_model.js";
import type { CharacterDraft } from "./character_model.js";
import { CharacterDetails } from "./character_details.js";
import type { Act, CatalogData, CatalogDrawer, Character, CoverageMatrix, OpenBoard, OpenSet, OpenSoundTab } from "./state.js";
import { t, tc, tn } from "../../lib/i18n.js";

type CoverageRow = CoverageMatrix["rows"][number];
type View = "details" | "gallery" | "looks" | "sheets" | "scenes" | "story" | "reel" | "sides" | "sounds" | "relations";

// Set by the gallery's "make character", so the catalog opens on the character just made.
let wanted: string | null = null;
export const showCharacter = (id: string): void => { wanted = id; };

// A character is seen ten ways: its details (this form), its gallery (gallery.tsx: its
// references, promotional and concept art), its looks (looks.tsx), its sheets, its scenes, where the
// story names it (story_view.tsx; the count is its quests and dialogs, once read), its reel
// (every animation playing), its sides (every direction it faces, laid out as the game is seen)
// its sounds (sounds_view.tsx) and its ties to the others (relations_view.tsx).
function views(data: CatalogData, character: Character, row: CoverageRow | undefined, story: CharacterStory | null): Segment[] {
  const slots = data.animations.filter((a) => a.character_id === character.id && (a.sheet_ref || a.anim_ref)).length;
  const scenes = data.scenes.filter((s) => s.character_id === character.id).length;
  const inStory: Segment = ["story", <>{t("story")} {story && <span class="n">{story.counts.places}</span>}</>];
  const related: Segment = ["relations", counted(t("relations"), tiesOf(data.character_relations, character.id).length)];
  const inGallery: Segment = ["gallery", counted(t("gallery"), (character.references || []).length)];
  const sheets = `${slots}${row && row.total ? "/" + row.total : ""}`;
  return [["details", t("details")], inGallery, ["looks", counted(t("looks"), looksOf(data, character.id).length)],
    ["sheets", counted(t("sheets"), sheets)], ["scenes", counted(t("scenes"), scenes)], inStory,
    ["reel", <><IconPlay size="sm" /> {t("reel")}</>], ["sides", t("sides")], ["sounds", counted(t("sounds"), character.sounds.length)], related];
}

// A view's name and how many it holds.
const counted = (label: string, n: number | string): JSX.Element => <>{label} <span class="n">{n}</span></>;

type CatalogWays = { open: (drawer: CatalogDrawer) => void; onOpenSet?: OpenSet; onOpenBoard?: OpenBoard; onSoundTab?: OpenSoundTab; onGo: (tab: string) => void };

type FormStart = { start: CharacterDraft; draftKey: string; onDraft: () => void };

// The draft (the character as saved with what was typed since laid over it, kept under `draftKey`
// so it outlives this form), its save, its removal and its revert. Busy from the click until the
// catalog is read again: that read makes the form afresh (its key holds the character's `updated`).
function useCharacterForm({ start, draftKey, onDraft }: FormStart, act: Act, onSaved: (id: string | null) => void) {
  const [changes, setChanges] = useState(() => unsavedOf(draftKey, start));
  const draft: CharacterDraft = { ...start, ...changes };
  const keep = (next: Partial<CharacterDraft>): void => { setChanges(keepUnsaved(draftKey, next, start)); onDraft(); };
  const set = (change: Partial<CharacterDraft>) => keep({ ...unsavedOf(draftKey, start), ...change });
  const isFresh = !draft.id;
  const [isSaving, setSaving] = useState(false);
  const save = () => {
    setSaving(true);
    return act(api.catalog.characters.save(bodyOf(draft)), isFresh ? t("added {name}", { name: draft.name }) : t("saved {name}", { name: draft.name }))
      .then((saved) => { if (saved) { keep({}); onSaved(saved.id); } })
      .finally(() => setSaving(false));
  };
  const remove = () => {
    if (!draft.id) return;
    return act(api.catalog.characters.remove(draft.id), t("removed {name}", { name: draft.name })).then((ok) => { if (ok) { keep({}); onSaved(null); } });
  };
  return { draft, set, isFresh, isSaving, save, remove, isUnsaved: Object.keys(changes).length > 0, revert: () => keep({}) };
}

type CharacterFormProps = CatalogWays & FormStart & {
  data: CatalogData;
  matrix: CoverageMatrix;
  act: Act;
  onSaved: (id: string | null) => void;
  onVariant: (id: string) => void;
  view: View;
  onView: (view: View) => void;
  onChoose: (id: string) => void;
};

function CharacterForm({ data, matrix, start, draftKey, onDraft, act, open, onOpenSet, onOpenBoard, onSoundTab, onGo, onChoose, onSaved, onVariant, view, onView }: CharacterFormProps): JSX.Element {
  const form = useCharacterForm({ start, draftKey, onDraft }, act, onSaved);
  const { draft, set } = form;
  const live = draft.id ? data.characters.find((c) => c.id === draft.id) : undefined;
  const row = matrix.rows.find((r) => r.character_id === draft.id);
  const story = useCharacterStory(live?.id);
  const shown = live && view !== "details" ? { character: live, view } : null;
  return (
    <div class="panel cat-form" aria-busy={form.isSaving ? "true" : undefined}>
      <CharacterHead data={data} draft={draft} live={live} row={row} story={story} view={view} onView={onView} onVariant={onVariant} act={act}
        isSaving={form.isSaving} isUnsaved={form.isUnsaved} onRevert={form.revert} onSave={form.save} onRemove={form.remove} />
      {shown
        ? <CharacterView data={data} matrix={matrix} character={shown.character} story={story} view={shown.view} act={act} open={open} onOpenSet={onOpenSet} onSoundTab={onSoundTab} onGo={onGo} onChoose={onChoose} />
        : <CharacterDetails data={data} draft={draft} set={set} live={live} owed={owedOf(data, row)} act={act}
            onOpenSet={onOpenSet} onOpenBoard={onOpenBoard} onGallery={() => onView("gallery")} />}
    </div>
  );
}

type CharacterHeadProps = {
  data: CatalogData;
  draft: CharacterDraft;
  live: Character | undefined;
  row: CoverageRow | undefined;
  story: CharacterStory | null;
  view: View;
  onView: (view: View) => void;
  onVariant: (id: string) => void;
  act: Act;
  isSaving: boolean;
  isUnsaved: boolean;
  onRevert: () => void;
  onSave: () => unknown;
  onRemove: () => unknown;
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

// make ▾ (looks canvas, L3): a new look of her (shown in her looks), or a variant, a character of its own.
function MakeMenu({ data, live, onView, onVariant, act }: Pick<CharacterHeadProps, "data" | "onView" | "onVariant" | "act"> & { live: Character }): JSX.Element {
  const newLook = () => act(api.catalog.looks.save({ character_id: live.id, name: freshName(looksOf(data, live.id)) }), t("added a look"))
    .then((saved) => { if (saved) onView("looks"); });
  const items = [{ id: "look", label: t("a new look…"), desc: t("the same character holding or wearing something else") },
    ...(live.variant_of ? [] : [{ id: "variant", label: t("a variant…"), desc: t("a different body or palette: a character of its own") }])];
  return <MenuButton label={tc("catalog", "make")} name={t("make a look or a variant")} caret items={items} onPick={(id) => (id === "look" ? newLook() : onVariant(live.id))} />;
}

// The form's head: its name and facts, the views, make ▾, remove, not saved, and add or save.
function CharacterHead({ data, draft, live, row, story, view, onView, onVariant, act, isSaving, isUnsaved, onRevert, onSave, onRemove }: CharacterHeadProps): JSX.Element {
  const isFresh = !draft.id;
  return (
    <div class="cat-row head">
      <div class="grow"><h2>{isFresh ? (draft.variant_of ? t("New variant") : t("New character")) : draft.name || t("Character")}</h2>
        {!isFresh && <div class="hint">{draft.role} · {tn(draft.directions, "{n} direction", "{n} directions")}{row && row.total ? " · " + t("{n} of {count} approved", { n: row.done, count: row.total }) : ""}</div>}</div>
      {live && <Segmented label={t("show")} className="cat-views" value={view} onChange={onView} options={views(data, live, row, story)} />}
      {live && <MakeMenu data={data} live={live} onView={onView} onVariant={onVariant} act={act} />}
      {draft.id && <ConfirmButton kind={t("character")} removal={{ kind: "character", id: draft.id, name: draft.name }} onConfirm={onRemove} />}
      {isUnsaved && <Unsaved onRevert={onRevert} />}
      <button type="button" class="btn filled" disabled={!draft.name.trim() || isSaving} onClick={onSave}>{isFresh ? t("add") : t("save")}</button>
    </div>
  );
}

type CharacterViewProps = Omit<CatalogWays, "onOpenBoard"> & {
  data: CatalogData;
  matrix: CoverageMatrix;
  character: Character;
  story: CharacterStory | null;
  view: Exclude<View, "details">;
  act: Act;
  onChoose: (id: string) => void;
};

// A saved character's other views: its gallery, looks, sheets, scenes, story, reel, sides, sounds or relations.
function CharacterView({ data, matrix, character, story, view, act, open, onOpenSet, onSoundTab, onGo, onChoose }: CharacterViewProps): JSX.Element {
  if (view === "relations") return <RelationsView data={data} character={character} act={act} onChoose={onChoose} onGo={onGo} />;
  if (view === "looks") return <LooksView data={data} matrix={matrix} character={character} act={act} />;
  if (view === "story") return <StoryView story={story} />;
  if (view === "gallery") return <GalleryView key={character.id} character={character} act={act} />;
  if (view === "sounds") return <SoundsView data={data} matrix={matrix} character={character} act={act} onSoundTab={onSoundTab} />;
  if (view === "sheets") return <SheetsView data={data} matrix={matrix} character={character} act={act} />;
  if (view === "scenes") return <ScenesView data={data} character={character} act={act} onOpenSet={onOpenSet} />;
  if (view === "reel") return <ReelView data={data} matrix={matrix} character={character} act={act} open={open} onOpenSet={onOpenSet} />;
  return <SidesView data={data} matrix={matrix} character={character} act={act} open={open} onOpenSet={onOpenSet} />;
}

type CharactersTabProps = CatalogWays & { data: CatalogData; matrix: CoverageMatrix; act: Act };

export function CharactersTab({ data, matrix, act, open, onOpenSet, onOpenBoard, onSoundTab, onGo }: CharactersTabProps): JSX.Element {
  const [chosen, setChosen] = useState<string>(() => {
    const asked = wanted;
    const first = asked !== null && data.characters.some((c) => c.id === asked) ? asked : data.characters[0]?.id ?? "new";
    wanted = null;
    return first;
  });
  const [variantOf, setVariantOf] = useState("");
  const [view, setView] = useState<View>("details");
  // The list marks a character whose form holds something unsaved: drawn again as that changes.
  const [, redraw] = useState(0);
  const selected = data.characters.find((c) => c.id === chosen);
  const start = selected ? draftOf(selected) : blank(variantOf);
  const choose = (id: string) => { setVariantOf(""); setChosen(id); };

  return (
    <div class="cat-page cat-split">
      <CharacterList data={data} matrix={matrix} chosen={chosen} onChoose={choose} onLooks={(id) => { choose(id); setView("looks"); }} />
      <CharacterForm key={chosen + variantOf + (selected ? selected.updated : "")} data={data} matrix={matrix} start={start} act={act}
        draftKey={chosen + variantOf} onDraft={() => redraw((count: number) => count + 1)}
        open={open} onOpenSet={onOpenSet} onOpenBoard={onOpenBoard} onSoundTab={onSoundTab} onGo={onGo} onChoose={choose}
        view={view} onView={setView}
        onSaved={(id) => choose(id || data.characters.find((c) => c.id !== chosen)?.id || "new")}
        onVariant={(id) => { setVariantOf(id); setChosen("new"); }} />
    </div>
  );
}

type CharacterListProps = { data: CatalogData; matrix: CoverageMatrix; chosen: string; onChoose: (id: string) => void; onLooks: (id: string) => void };

// The cast, each original followed by its looks and its variants (looks canvas, L3), and + character.
function CharacterList({ data, matrix, chosen, onChoose, onLooks }: CharacterListProps): JSX.Element {
  const { byId } = useLibrary();
  const order = castOrder(data.characters);
  return (
    <div class="cat-list">
      <div class="cat-row"><h2>{t("characters")}</h2><span class="grow"></span>
        <button type="button" class="btn tonal" onClick={() => onChoose("new")}><IconPlus size="md" /> {t("character")}</button></div>
      {order.length === 0 ? <EmptyState inline icon={IconChecklist} title={t("no characters yet")}>{t("Fill in the form and add the first.")}</EmptyState> : <div class="panel">
        {order.map((c) => <CharacterItem key={c.id} data={data} character={c} byId={byId} isOn={c.id === chosen} isUnsaved={hasUnsaved(c.id)}
          percent={matrix.rows.find((r) => r.character_id === c.id)?.percent ?? 0} onChoose={() => onChoose(c.id)} onLooks={() => onLooks(c.id)} />)}</div>}
    </div>
  );
}

type CharacterItemProps = { data: CatalogData; character: Character; byId: LibraryById; isOn: boolean; isUnsaved: boolean; percent: number; onChoose: () => void; onLooks: () => void };

// Her looks, under her: each its name and what it holds; picking one shows her looks.
function LookItems({ data, character, onLooks }: { data: CatalogData; character: Character; onLooks: () => void }): JSX.Element {
  return <>{looksOf(data, character.id).map((look) => (
    <button type="button" key={look.id} class="cat-item look" onClick={onLooks}>
      <span class="grow"><b>{look.name}</b><span class="hint">{t("look")} · {heldText(look)}</span></span>
    </button>
  ))}</>;
}

function CharacterItem(props: CharacterItemProps): JSX.Element {
  return <><CharacterRow {...props} /><LookItems data={props.data} character={props.character} onLooks={props.onLooks} /></>;
}

function CharacterRow({ data, character: c, byId, isOn, isUnsaved, percent, onChoose }: CharacterItemProps): JSX.Element {
  const isStarred = !!(c.portrait && c.portrait.kind === "library" && byId.get(c.portrait.ref)?.starred);
  const template = c.template_id ? " · " + (data.templates.find((one) => one.id === c.template_id)?.name || "") : "";
  return (
    <button type="button" class={"cat-item" + (isOn ? " on" : "") + (c.variant_of ? " variant" : "")}
      aria-pressed={isOn} onClick={onChoose}>
      <Avatar name={c.name} src={linkThumb(c.portrait, byId, 96)} starred={isStarred} />
      <span class="grow"><b>{c.name}{isUnsaved && <span class="tabstrip-dot" title={t("unsaved changes")} aria-label={t("unsaved changes")}></span>}</b><span class="hint">{c.variant_of ? t("variant · a character of its own") : c.role} · {tn(c.directions, "{n} direction", "{n} directions")}{template}</span></span>
      <Ring percent={percent} />
    </button>
  );
}
