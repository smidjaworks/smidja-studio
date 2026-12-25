// The generate step's knobs (generate.tsx): the size, seed, its strategy and scope, how many per
// prompt and the character, kept per tab; the clip's or track's own knobs; and the workflow's
// optional parameters, read once their fold is first opened.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { isChoiceOf, ownPref, pref, setPref, tabKey, usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { kindOf } from "../../shared/pipeline_kind.js";
import { useCharacters } from "../generate_character.js";
import type { CharacterUse } from "../generate_character.js";
import { PALETTE_OFF, validPalette } from "../generate_palette.js";
import type { Palette } from "../generate_palette.js";
import { clipLength, initialValues, knobKeys, knobOverrides, useKnobs } from "../generate_knobs.js";
import type { KnobValues } from "../generate_knobs.js";
import type { Workflow } from "../generate_tabs.js";
import { STRATEGIES, useRenderParams } from "../../shared/render_params.js";
import type { RenderParams } from "../../shared/render_params.js";
import { useBackdropDefault } from "../../state/backdrop_default.js";
import { NO_BACKDROP } from "../../shared/backdrop.js";
import type { BackdropChoice } from "../../shared/backdrop.js";
import { SCOPES, sizeName } from "./generate_model.js";

const NONE_HIDDEN: ReadonlySet<string> = new Set<string>();

type Recipe = NonNullable<Answer<"getCoverage">["recipe"]>;

// The recipe when the tab took it from an asset ("more like this") and is still on its pipeline.
export const assetRecipe = (recipe: Recipe | null, pipeline: string | null | undefined): Recipe | null =>
  (recipe?.from_asset && recipe.workflow === pipeline ? recipe : null);

const isBackdrop = (value: unknown): boolean => value === null || typeof value === "string";

const isCharacter = (value: unknown): boolean =>
  value === null || (typeof value === "object" && typeof (value as { id?: unknown }).id === "string");

// A tab keeps its knobs under its own keys; one that never chose one starts on the first tab's.
function useTabPrefs(tab: string) {
  const tk = (name: string) => tabKey(tab, name);
  const mainPref = <T>(name: string, fallback: T, valid: (value: unknown) => boolean): T => pref(tabKey("1", name), fallback, valid);
  const [strategy, setStrategy] = usePref(tk("strategy"), mainPref("strategy", "increment", isChoiceOf(STRATEGIES)), { valid: isChoiceOf(STRATEGIES) });
  const [scope, setScope] = usePref(tk("scope"), mainPref("scope", "image", isChoiceOf(SCOPES)), { valid: isChoiceOf(SCOPES) });
  // A catalog character to render for: its description before every prompt, its references as the
  // source pictures. Kept per tab, so a batch of renders for one character is one pick.
  const [asked, setAsked] = usePref<CharacterUse | null>(tk("character"), mainPref("character", null, isCharacter), { valid: isCharacter });
  // Off until switched on; the colours and where they go are the project's, kept between visits.
  const [palette, setPalette] = usePref<Palette>(tk("palette"), mainPref("palette", PALETTE_OFF, validPalette), { valid: validPalette });
  // A background chosen for this tab's renders; null follows the setting.
  const [chosenBackdrop, setBackdrop] = usePref<string | null>(tk("backdrop"), null, { valid: isBackdrop });
  return { tk, chosenBackdrop, setBackdrop, strategy, setStrategy, scope, setScope, asked, setAsked, palette, setPalette };
}

// Come back to what this project last chose, else what its last render used, else the last
// choice made in any project, instead of the defaults. A size is remembered apart for picture and
// video pipelines, so it waits for the pipeline's kind.
function useRemembered(tk: (name: string) => string, preset: Workflow | null, kind: string) {
  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [isRecipeRead, setRecipeRead] = useState(false);
  const [size, setSize] = useState("");
  const [perPrompt, setPerPrompt] = useState<number | string>(1);
  useEffect(() => {
    api.generate.coverage().then((answer) => {
      setRecipe(answer.recipe || null);
      const count = ownPref<number>(tk("per_prompt")) ?? answer.recipe?.images_per_prompt ?? pref<number | null>(tabKey("1", "per_prompt"), null);
      if (count) setPerPrompt(count);
    }).catch(() => {}).finally(() => setRecipeRead(true)); // no recipe read: the knobs start from their own defaults
  }, []);
  useEffect(() => {
    if (!isRecipeRead || !preset) return;
    setSize(String(ownPref(tk(sizeName(kind))) ?? recipe?.size ?? pref(tabKey("1", sizeName(kind)), "")));
  }, [isRecipeRead, preset, kind]);
  const chooseSize = (value: string) => { setSize(value); setPref(tk(sizeName(kind)), value); };
  const choosePerPrompt = (value: string) => { setPerPrompt(value); setPref(tk("per_prompt"), value); };
  return { recipe, size, perPrompt, chooseSize, choosePerPrompt };
}

// A video pipeline's own knobs (size, length, steps), or a music one's (length cap, tiled decode),
// read from where its graph holds them, starting where the last render here left them.
function useMediaKnobs(pipeline: string | null | undefined, preset: Workflow | null, recipe: Recipe | null) {
  const kind = kindOf(preset?.type);
  const { knobs, unread } = useKnobs(pipeline, preset ? kind : null);
  const [knobValues, setKnobValues] = useState<KnobValues>({ aspect: "", megapixels: "", duration: "", frames: "", steps: "", track: {} });
  useEffect(() => {
    if (!knobs) return;
    const isSame = recipe && recipe.workflow === pipeline;
    setKnobValues(initialValues(knobs, isSame ? recipe.overrides : null));
  }, [knobs, recipe && recipe.workflow]);
  return { kind, isAudio: kind === "audio", knobs, unread, knobValues, setKnobValues,
    isAspectSized: !!(knobs && knobs.size && knobs.size.mode === "aspect"), length: clipLength(knobs, knobValues),
    knobOverrides: () => knobOverrides(knobs, knobValues) };
}

export function useSettings(tab: string, pipeline: string | null | undefined, preset: Workflow | null) {
  const prefs = useTabPrefs(tab);
  const characters = useCharacters();
  const kind = kindOf(preset?.type);
  const remembered = useRemembered(prefs.tk, preset, kind);
  const media = useMediaKnobs(pipeline, preset, remembered.recipe);
  const [seed, setSeed] = useState<number | string>(0);
  const { asked } = prefs;
  const setting = useBackdropDefault();
  // A choice that is the setting's own follows it from then on.
  const backdrop: BackdropChoice = { value: prefs.chosenBackdrop ?? setting, setting, follow: () => {},
    choose: (value) => prefs.setBackdrop(value === setting ? null : value) };
  return { ...prefs, ...remembered, ...media, characters, seed, setSeed, backdrop,
    // What is sent: a clip or a track is asked nothing of its background.
    sentBackdrop: kind === "image" ? backdrop.value : NO_BACKDROP,
    character: asked && characters.find((each) => each.id === asked.id) ? asked : null };
}

export type Settings = ReturnType<typeof useSettings>;

// The optional parameters: the fields come from the loaded workflow (and ComfyUI's node info), so
// they are specific to the pipeline. Read once their fold is first opened, and kept while it is
// folded again, so what was changed still goes with the render. They leave out what the card shows.
// A tab that took an asset's settings reads them at once and starts on the asset's.
export function useParams(pipeline: string | null | undefined, isOpen: boolean, { knobs, recipe }: Pick<Settings, "knobs" | "recipe">) {
  const [isWanted, setWanted] = useState(false);
  useEffect(() => { if (isOpen) setWanted(true); }, [isOpen]);
  const start = assetRecipe(recipe, pipeline)?.overrides ?? null;
  return useRenderParams(pipeline, isWanted || !!start, knobs ? knobKeys(knobs) : NONE_HIDDEN, start);
}

export type Params = RenderParams;
