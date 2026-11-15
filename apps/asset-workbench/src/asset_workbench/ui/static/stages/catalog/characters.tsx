// The characters the game needs: a list, and a form for the one chosen. What a character requires
// is its template's animations, plus the ones added and minus the ones removed here; a template is
// live, so editing it in Setup changes every character that uses it. Template and requirement
// changes are written at once; the other fields are written by save. The details view is
// character_details.tsx (its parts character_requires.tsx and character_links.tsx); the draft and
// the body a save sends are character_model.ts's.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { IconChecklist, IconPlay, IconPlus } from "../../ui/icons.js";
import { EmptyState } from "../../ui/empty.js";
import { Avatar, Ring } from "../../shared/catalog_status.js";
import { linkThumb, useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { SheetsView } from "./sheets.js";
import { ScenesView } from "./scenes.js";
import { ReelView } from "./reel.js";
import { SidesView } from "./sides.js";
import { SoundsView } from "./sounds_view.js";
import { StoryView, useCharacterStory } from "./story_view.js";
import type { CharacterStory } from "./story_view.js";
import * as api from "../../lib/api.js";
import { ConfirmButton, counted, usedBy } from "./fields.js";
import { blank, bodyOf, castOrder, draftOf, owedOf } from "./character_model.js";
import type { CharacterDraft } from "./character_model.js";
import { CharacterDetails } from "./character_details.js";
import type { Act, CatalogData, CatalogDrawer, Character, CoverageMatrix, OpenBoard, OpenSet, OpenSoundTab } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type CoverageRow = CoverageMatrix["rows"][number];
type View = "details" | "sheets" | "scenes" | "story" | "reel" | "sides" | "sounds";

// Set by the gallery's "make character", so the catalog opens on the character just made.
let wanted: string | null = null;
export const showCharacter = (id: string): void => { wanted = id; };

// A character is seen seven ways: its details (this form), its sheets, its scenes, where the
// story names it (story_view.tsx; the count is its quests and dialogs, once read), its reel
// (every animation playing), its sides (every direction it faces, laid out as the game is seen)
// and its sounds (sounds_view.tsx).
function views(data: CatalogData, character: Character, row: CoverageRow | undefined, story: CharacterStory | null): Segment[] {
  const slots = data.animations.filter((a) => a.character_id === character.id && (a.sheet_ref || a.anim_ref)).length;
  const scenes = data.scenes.filter((s) => s.character_id === character.id).length;
  const inStory: Segment = ["story", <>{t("story")} {story && <span class="n">{story.counts.places}</span>}</>];
  return [["details", t("details")], ["sheets", <>{t("sheets")} <span class="n">{slots}{row && row.total ? "/" + row.total : ""}</span></>],
    ["scenes", <>{t("scenes")} <span class="n">{scenes}</span></>], inStory, ["reel", <><IconPlay size="sm" /> {t("reel")}</>], ["sides", t("sides")],
    ["sounds", <>{t("sounds")} <span class="n">{character.sounds.length}</span></>]];
}

type CatalogWays = { open: (drawer: CatalogDrawer) => void; onOpenSet?: OpenSet; onOpenBoard?: OpenBoard; onSoundTab?: OpenSoundTab };

// The draft, its save and its removal. Busy from the click until the catalog is read again: that
// read can make the form afresh (its key holds the character's `updated`), and what was typed
// meanwhile would go with it.
function useCharacterForm(start: CharacterDraft, act: Act, onSaved: (id: string | null) => void) {
  const [draft, setDraft] = useState(start);
  const set = (change: Partial<CharacterDraft>) => setDraft((now) => ({ ...now, ...change }));
  const isFresh = !draft.id;
  const [isSaving, setSaving] = useState(false);
  const save = () => {
    setSaving(true);
    return act(api.catalog.characters.save(bodyOf(draft)), isFresh ? t("added {name}", { name: draft.name }) : t("saved {name}", { name: draft.name }))
      .then((saved) => saved && onSaved(saved.id))
      .finally(() => setSaving(false));
  };
  const remove = () => {
    if (!draft.id) return;
    return act(api.catalog.characters.remove(draft.id), t("removed {name}", { name: draft.name })).then((ok) => ok && onSaved(null));
  };
  return { draft, set, isFresh, isSaving, save, remove };
}

type CharacterFormProps = CatalogWays & {
  data: CatalogData;
  matrix: CoverageMatrix;
  start: CharacterDraft;
  act: Act;
  onSaved: (id: string | null) => void;
  onVariant: (id: string) => void;
  view: View;
  onView: (view: View) => void;
};

function CharacterForm({ data, matrix, start, act, open, onOpenSet, onOpenBoard, onSoundTab, onSaved, onVariant, view, onView }: CharacterFormProps): JSX.Element {
  const form = useCharacterForm(start, act, onSaved);
  const { draft, set } = form;
  const live = draft.id ? data.characters.find((c) => c.id === draft.id) : undefined;
  const row = matrix.rows.find((r) => r.character_id === draft.id);
  const story = useCharacterStory(live?.id);
  const shown = live && view !== "details" ? { character: live, view } : null;
  return (
    <div class="panel cat-form" aria-busy={form.isSaving ? "true" : undefined}>
      <CharacterHead data={data} draft={draft} live={live} row={row} story={story} view={view} onView={onView} onVariant={onVariant}
        isSaving={form.isSaving} onSave={form.save} onRemove={form.remove} />
      {shown
        ? <CharacterView data={data} matrix={matrix} character={shown.character} story={story} view={shown.view} act={act} open={open} onOpenSet={onOpenSet} onSoundTab={onSoundTab} />
        : <CharacterDetails data={data} draft={draft} set={set} live={live} owed={owedOf(data, row)} act={act}
            onOpenSet={onOpenSet} onOpenBoard={onOpenBoard} />}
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
  isSaving: boolean;
  onSave: () => unknown;
  onRemove: () => unknown;
};

// The form's head: its name and facts, the views, make a variant, remove, and add or save.
function CharacterHead({ data, draft, live, row, story, view, onView, onVariant, isSaving, onSave, onRemove }: CharacterHeadProps): JSX.Element {
  const isFresh = !draft.id;
  const used = usedBy([
    counted(data.animations.filter((a) => a.character_id === draft.id).length, (n) => tn(n, "{n} animation", "{n} animations")),
    counted(data.characters.filter((c) => c.variant_of === draft.id).length, (n) => tn(n, "{n} variant", "{n} variants")),
  ]);
  return (
    <div class="cat-row head">
      <div class="grow"><h2>{isFresh ? (draft.variant_of ? t("New variant") : t("New character")) : draft.name || t("Character")}</h2>
        {!isFresh && <div class="hint">{draft.role} · {tn(draft.directions, "{n} direction", "{n} directions")}{row && row.total ? " · " + t("{n} of {count} approved", { n: row.done, count: row.total }) : ""}</div>}</div>
      {live && <Segmented label={t("show")} className="cat-views" value={view} onChange={onView} options={views(data, live, row, story)} />}
      {draft.id && !draft.variant_of && <button type="button" class="btn tonal" onClick={() => { if (draft.id) onVariant(draft.id); }}>{t("make a variant")}</button>}
      {!isFresh && <ConfirmButton what={t("this character")} kind={t("character")} also={t("Its animations go with it")} onConfirm={onRemove} used={used} />}
      <button type="button" class="btn filled" disabled={!draft.name.trim() || isSaving} onClick={onSave}>{isFresh ? "add" : "save"}</button>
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
};

// A saved character's other views: its sheets, scenes, story, reel, sides or sounds.
function CharacterView({ data, matrix, character, story, view, act, open, onOpenSet, onSoundTab }: CharacterViewProps): JSX.Element {
  if (view === "story") return <StoryView story={story} />;
  if (view === "sounds") return <SoundsView data={data} matrix={matrix} character={character} act={act} onSoundTab={onSoundTab} />;
  if (view === "sheets") return <SheetsView data={data} matrix={matrix} character={character} act={act} />;
  if (view === "scenes") return <ScenesView data={data} character={character} act={act} onOpenSet={onOpenSet} />;
  if (view === "reel") return <ReelView data={data} matrix={matrix} character={character} act={act} open={open} onOpenSet={onOpenSet} />;
  return <SidesView data={data} matrix={matrix} character={character} act={act} open={open} onOpenSet={onOpenSet} />;
}

type CharactersTabProps = CatalogWays & { data: CatalogData; matrix: CoverageMatrix; act: Act };

export function CharactersTab({ data, matrix, act, open, onOpenSet, onOpenBoard, onSoundTab }: CharactersTabProps): JSX.Element {
  const [chosen, setChosen] = useState<string>(() => {
    const asked = wanted;
    const first = asked !== null && data.characters.some((c) => c.id === asked) ? asked : data.characters[0]?.id ?? "new";
    wanted = null;
    return first;
  });
  const [variantOf, setVariantOf] = useState("");
  const [view, setView] = useState<View>("details");
  const selected = data.characters.find((c) => c.id === chosen);
  const start = selected ? draftOf(selected) : blank(variantOf);
  const choose = (id: string) => { setVariantOf(""); setChosen(id); };

  return (
    <div class="cat-page cat-split">
      <CharacterList data={data} matrix={matrix} chosen={chosen} onChoose={choose} />
      <CharacterForm key={chosen + variantOf + (selected ? selected.updated : "")} data={data} matrix={matrix} start={start} act={act}
        open={open} onOpenSet={onOpenSet} onOpenBoard={onOpenBoard} onSoundTab={onSoundTab}
        view={view} onView={setView}
        onSaved={(id) => choose(id || data.characters.find((c) => c.id !== chosen)?.id || "new")}
        onVariant={(id) => { setVariantOf(id); setChosen("new"); }} />
    </div>
  );
}

type CharacterListProps = { data: CatalogData; matrix: CoverageMatrix; chosen: string; onChoose: (id: string) => void };

// The cast, each original followed by its variants, and + character.
function CharacterList({ data, matrix, chosen, onChoose }: CharacterListProps): JSX.Element {
  const { byId } = useLibrary();
  const order = castOrder(data.characters);
  return (
    <div class="cat-list">
      <div class="cat-row"><h2>{t("characters")}</h2><span class="grow"></span>
        <button type="button" class="btn tonal" onClick={() => onChoose("new")}><IconPlus size="md" /> {t("character")}</button></div>
      {order.length === 0 ? <EmptyState inline icon={IconChecklist} title={t("no characters yet")}>{t("Fill in the form and add the first.")}</EmptyState> : <div class="panel">
        {order.map((c) => <CharacterItem key={c.id} data={data} character={c} byId={byId} isOn={c.id === chosen}
          percent={matrix.rows.find((r) => r.character_id === c.id)?.percent ?? 0} onChoose={() => onChoose(c.id)} />)}</div>}
    </div>
  );
}

type CharacterItemProps = { data: CatalogData; character: Character; byId: LibraryById; isOn: boolean; percent: number; onChoose: () => void };

function CharacterItem({ data, character: c, byId, isOn, percent, onChoose }: CharacterItemProps): JSX.Element {
  const isStarred = !!(c.portrait && c.portrait.kind === "library" && byId.get(c.portrait.ref)?.starred);
  const template = c.template_id ? " · " + (data.templates.find((one) => one.id === c.template_id)?.name || "") : "";
  return (
    <button type="button" class={"cat-item" + (isOn ? " on" : "") + (c.variant_of ? " variant" : "")}
      aria-pressed={isOn} onClick={onChoose}>
      <Avatar name={c.name} src={linkThumb(c.portrait, byId, 96)} starred={isStarred} />
      <span class="grow"><b>{c.name}</b><span class="hint">{c.variant_of ? t("variant") : c.role} · {tn(c.directions, "{n} direction", "{n} directions")}{template}</span></span>
      <Ring percent={percent} />
    </button>
  );
}
