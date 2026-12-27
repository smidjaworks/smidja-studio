// The characters the game needs: a list, and a form for the one chosen. What a character requires
// is its template's animations, plus the ones added and minus the ones removed here; a template is
// live, so editing it in Setup changes every character that uses it. Template and requirement
// changes are written at once; the other fields are written by save, and until then the form says
// *not saved* and keeps what was typed (character_model.ts) while another character, tab or place
// is looked at; *revert* puts it back as saved. The list is character_list.tsx, the head (name,
// make ▾, the family strip, the views) character_head.tsx, the details view
// character_details.tsx (its parts character_requires.tsx and character_links.tsx); the draft and
// the body a save sends are character_model.ts's. A variation is a character of its own, opened
// from the list or the strip like any other (variations canvas 2026-11-17).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAction } from "../../ui/action.js";
import { SheetsView } from "./sheets.js";
import { ScenesView, forgetScenes } from "./scenes.js";
import { forgetCells } from "./cell_drawer.js";
import { forgetNewVariation } from "./new_variation.js";
import { ReelView } from "./reel.js";
import { SidesTab } from "./sides_tab.js";
import { MovesTab } from "./moves_tab.js";
import { SoundsView } from "./sounds_view.js";
import { GalleryView } from "./gallery.js";
import { StoryView, useCharacterStory } from "./story_view.js";
import { RelationsView } from "./relations_view.js";
import type { CharacterStory } from "./story_view.js";
import * as api from "../../lib/api.js";
import { useDraft } from "../../lib/unsaved.js";
import { blank, bodyOf, characterDrafts, draftOf, owedOf } from "./character_model.js";
import type { CharacterDraft } from "./character_model.js";
import { CharacterDetails } from "./character_details.js";
import { CharacterHead } from "./character_head.js";
import type { View } from "./character_head.js";
import { CharacterList } from "./character_list.js";
import { CatAdd, CatFrame, CatSearch, RoleFilter, matches } from "./frame.js";
import { rowOf } from "./variation_model.js";
import type { Act, CatalogData, CatalogDrawer, Character, CoverageMatrix, OpenBoard, OpenSet, OpenSoundTab, VariationAsk } from "./state.js";
import { t } from "../../lib/i18n.js";

// Set by the gallery's "make character", so the catalog opens on the character just made; `view`,
// by the board's card (sides…, moves…), the view it opens on.
let wanted: string | null = null;
let wantedView: View | null = null;
export const showCharacter = (id: string, view: View | null = null): void => { wanted = id; wantedView = view; };

type CatalogWays = { open: (drawer: CatalogDrawer) => void; onOpenSet?: OpenSet; onOpenBoard?: OpenBoard; onSoundTab?: OpenSoundTab; onGo: (tab: string) => void };

// What a character's form is kept by while it is new: a variation's by its base.
const newKey = (variantOf: string): string => "new" + variantOf;

type FormStart = { start: CharacterDraft; draftKey: string };

// What was typed for a character removed goes with it: into its cells, its scenes and the forms of a
// new variation of it (the dialog's and the list's).
function forgetWithCharacter(data: CatalogData, id: string): void {
  forgetCells({ ownerId: id });
  forgetScenes(data, id);
  forgetNewVariation(id);
  characterDrafts.forget(newKey(id));
}

// The draft (the character as saved with what was typed since laid over it, kept under `draftKey`
// so it outlives this form), its save, its removal and its revert. Busy from the click until the
// catalog is read again: that read makes the form afresh (its key holds the character's `updated`).
function useCharacterForm({ start, draftKey, data }: FormStart & { data: CatalogData }, act: Act, onSaved: (id: string | null) => void) {
  const { draft, set, isUnsaved, forget } = useDraft(characterDrafts, draftKey, start);
  const isFresh = !draft.id;
  const saving = useAction();
  const save = () => saving.run(() => act(api.catalog.characters.save(bodyOf(draft)), isFresh ? t("added {name}", { name: draft.name }) : t("saved {name}", { name: draft.name }))
    .then((saved) => { if (saved) { forget(); onSaved(saved.id); } }));
  const remove = () => {
    const { id } = draft;
    if (!id) return;
    return act(api.catalog.characters.remove(id), t("removed {name}", { name: draft.name }))
      .then((ok) => { if (ok) { forget(); forgetWithCharacter(data, id); onSaved(null); } });
  };
  return { draft, set, isFresh, isSaving: saving.busy, save, remove, isUnsaved, revert: forget };
}

type CharacterFormProps = CatalogWays & FormStart & {
  data: CatalogData;
  matrix: CoverageMatrix;
  act: Act;
  onSaved: (id: string | null) => void;
  onFillIn: (id: string) => void;
  onNewVariation: (base: Character) => void;
  view: View;
  onView: (view: View) => void;
  onChoose: (id: string) => void;
  onCancel: (() => void) | null;
};

function CharacterForm(props: CharacterFormProps): JSX.Element {
  const { data, matrix, start, draftKey, act, open, onOpenSet, onOpenBoard, onSoundTab, onGo, onChoose, onSaved, view, onView } = props;
  const form = useCharacterForm({ start, draftKey, data }, act, onSaved);
  const { draft, set } = form;
  const live = draft.id ? data.characters.find((c) => c.id === draft.id) : undefined;
  const story = useCharacterStory(live?.id);
  const shown = live && view !== "details" ? { character: live, view } : null;
  return (
    <div class="cat-detail cat-form" aria-busy={form.isSaving ? "true" : undefined}>
      <CharacterHead data={data} matrix={matrix} draft={draft} live={live} story={story} view={view} onView={onView} onFillIn={props.onFillIn}
        onNewVariation={props.onNewVariation} onChoose={onChoose} onCancel={props.onCancel}
        isSaving={form.isSaving} isUnsaved={form.isUnsaved} onRevert={form.revert} onSave={form.save} onRemove={form.remove} />
      {shown
        ? <CharacterView data={data} matrix={matrix} character={shown.character} story={story} view={shown.view} act={act} open={open} onOpenSet={onOpenSet} onSoundTab={onSoundTab} onGo={onGo} onChoose={onChoose}
            onDetails={() => onView("details")} />
        : <CharacterDetails data={data} draft={draft} set={set} live={live} owed={owedOf(data, rowOf(matrix, draft.id))} act={act}
            onOpenSet={onOpenSet} onOpenBoard={onOpenBoard} onGallery={() => onView("gallery")} />}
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
  onDetails: () => void;
};

// A saved character's other views: its gallery, sheets, scenes, story, reel, sides, moves, sounds or relations.
function CharacterView({ data, matrix, character, story, view, act, open, onOpenSet, onSoundTab, onGo, onChoose, onDetails }: CharacterViewProps): JSX.Element {
  if (view === "relations") return <RelationsView data={data} character={character} act={act} onChoose={onChoose} onGo={onGo} />;
  if (view === "story") return <StoryView story={story} />;
  if (view === "gallery") return <GalleryView key={character.id} character={character} act={act} />;
  if (view === "sounds") return <SoundsView data={data} matrix={matrix} character={character} act={act} onSoundTab={onSoundTab} />;
  if (view === "sheets") return <SheetsView data={data} matrix={matrix} character={character} act={act} open={open} onOpenSet={onOpenSet} onChoose={onChoose} />;
  if (view === "scenes") return <ScenesView data={data} character={character} act={act} onOpenSet={onOpenSet} />;
  if (view === "moves") return <MovesTab character={character} owed={owedOf(data, rowOf(matrix, character.id))} onOpenSet={onOpenSet} onDetails={onDetails} />;
  if (view === "reel") return <ReelView data={data} matrix={matrix} character={character} act={act} open={open} onOpenSet={onOpenSet} />;
  return <SidesTab data={data} matrix={matrix} character={character} act={act} open={open} onOpenSet={onOpenSet} onDetails={onDetails} />;
}

type CharactersTabProps = CatalogWays & { data: CatalogData; matrix: CoverageMatrix; act: Act; askVariation: (ask: VariationAsk | null) => void };

export function CharactersTab({ data, matrix, act, open, askVariation, onOpenSet, onOpenBoard, onSoundTab, onGo }: CharactersTabProps): JSX.Element {
  const [chosen, setChosen] = useState<string>(() => {
    const asked = wanted;
    const first = asked !== null && data.characters.some((c) => c.id === asked) ? asked : data.characters[0]?.id ?? "new";
    wanted = null;
    return first;
  });
  const [variantOf, setVariantOf] = useState("");
  const [view, setView] = useState<View>(() => { const asked = wantedView ?? "details"; wantedView = null; return asked; });
  const selected = data.characters.find((c) => c.id === chosen);
  const start = selected ? draftOf(selected) : blank(variantOf);
  const choose = (id: string) => { setVariantOf(""); setChosen(id); };
  // make ▾ › describe it…, the strip's and the list's "+ a variation…": the bar docked at the catalog's foot.
  const onNewVariation = (base: Character) => askVariation({ base, onMade: choose });

  const filter = useCharacterFilter(data);
  const tools = <><CatSearch label={t("find a character")} value={filter.query} onQuery={filter.setQuery} />
    <RoleFilter value={filter.role} onChange={filter.setRole} /><CatAdd noun={t("character")} onAdd={() => choose("new")} /></>;
  return (
    <CatFrame tools={tools}><div class="cat-split">
      <CharacterList data={data} matrix={matrix} chosen={chosen} onChoose={choose} onNewVariation={onNewVariation}
        isShown={filter.isShown} onClear={filter.clear} newName={variantOf ? t("New variation") : t("New character")} />
      <CharacterForm key={chosen + variantOf + (selected ? selected.updated : "")} data={data} matrix={matrix} start={start} act={act}
        draftKey={chosen === "new" ? newKey(variantOf) : chosen}
        open={open} onOpenSet={onOpenSet} onOpenBoard={onOpenBoard} onSoundTab={onSoundTab} onGo={onGo} onChoose={choose}
        view={view} onView={setView}
        onSaved={(id) => choose(id || data.characters.find((c) => c.id !== chosen)?.id || "new")}
        onFillIn={(id) => { setVariantOf(id); setChosen("new"); }} onNewVariation={onNewVariation}
        onCancel={data.characters.length ? () => choose(data.characters[0].id) : null} />
    </div></CatFrame>
  );
}

// The toolbar's search and role: a variation is listed when it or its base is.
function useCharacterFilter(data: CatalogData) {
  const [query, setQuery] = useState("");
  const [role, setRole] = useState("all");
  const fits = (c: Character) => matches(c.name, query) && (role === "all" || c.role === role);
  const baseOf = (c: Character) => data.characters.find((one) => one.id === c.variant_of);
  const isShown = (c: Character) => fits(c) || (!!c.variant_of && !!baseOf(c) && fits(baseOf(c) as Character));
  return { query, setQuery, role, setRole, isShown, clear: () => { setQuery(""); setRole("all"); } };
}
