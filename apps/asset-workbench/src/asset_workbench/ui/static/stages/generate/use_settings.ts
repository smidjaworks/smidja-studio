// The generate step's knobs (generate.tsx): the size, seed, its strategy and scope, how many per
// prompt and the character, kept per tab; the clip's or track's own knobs; and the workflow's
// optional parameters, read once their fold is first opened.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { ownPref, pref, setPref, tabKey, usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { kindOf } from "../../shared/pipeline_kind.js";
import { useCharacters } from "../generate_character.js";
import type { CharacterUse } from "../generate_character.js";
import { PALETTE_OFF, validPalette } from "../generate_palette.js";
import type { Palette } from "../generate_palette.js";
import { clipLength, initialValues, knobKeys, knobOverrides, useKnobs } from "../generate_knobs.js";
import type { KnobValues } from "../generate_knobs.js";
import type { Workflow } from "../generate_tabs.js";
import { SCOPES, STRATEGIES, among, isChanged, paramKey, sizeName } from "./generate_model.js";
import type { Field } from "./generate_model.js";

type Recipe = NonNullable<Answer<"getCoverage">["recipe"]>;

const isCharacter = (value: unknown): boolean =>
  value === null || (typeof value === "object" && typeof (value as { id?: unknown }).id === "string");

// A tab keeps its knobs under its own keys; one that never chose one starts on the first tab's.
function useTabPrefs(tab: string) {
  const tk = (name: string) => tabKey(tab, name);
  const mainPref = <T>(name: string, fallback: T, valid: (value: unknown) => boolean): T => pref(tabKey("1", name), fallback, valid);
  const [strategy, setStrategy] = usePref(tk("strategy"), mainPref("strategy", "increment", among(STRATEGIES)), { valid: among(STRATEGIES) });
  const [scope, setScope] = usePref(tk("scope"), mainPref("scope", "image", among(SCOPES)), { valid: among(SCOPES) });
  // A catalog character to render for: its description before every prompt, its references as the
  // source pictures. Kept per tab, so a batch of renders for one character is one pick.
  const [asked, setAsked] = usePref<CharacterUse | null>(tk("character"), mainPref("character", null, isCharacter), { valid: isCharacter });
  // Off until switched on; the colours and where they go are the project's, kept between visits.
  const [palette, setPalette] = usePref<Palette>(tk("palette"), mainPref("palette", PALETTE_OFF, validPalette), { valid: validPalette });
  return { tk, strategy, setStrategy, scope, setScope, asked, setAsked, palette, setPalette };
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
    }).catch(() => {}).finally(() => setRecipeRead(true));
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
  const knobs = useKnobs(pipeline, preset ? kind : null);
  const [knobValues, setKnobValues] = useState<KnobValues>({ aspect: "", megapixels: "", duration: "", frames: "", steps: "", track: {} });
  useEffect(() => {
    if (!knobs) return;
    const isSame = recipe && recipe.workflow === pipeline;
    setKnobValues(initialValues(knobs, isSame ? recipe.overrides : null));
  }, [knobs, recipe && recipe.workflow]);
  return { kind, isAudio: kind === "audio", knobs, knobValues, setKnobValues,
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
  return { ...prefs, ...remembered, ...media, characters, seed, setSeed,
    character: asked && characters.find((each) => each.id === asked.id) ? asked : null };
}

export type Settings = ReturnType<typeof useSettings>;

// The optional parameters: the fields come from the loaded workflow (and ComfyUI's node info), so
// they are specific to the pipeline. Read once their fold is first opened, and kept while it is
// folded again, so what was changed still goes with the render. They leave out what the card shows.
export function useParams(pipeline: string | null | undefined, isOpen: boolean, knobs: Settings["knobs"]) {
  const showBanner = useBanner();
  const [isWanted, setWanted] = useState(false);
  useEffect(() => { if (isOpen) setWanted(true); }, [isOpen]);
  const [fields, setFields] = useState<Field[]>([]);
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [isLive, setLive] = useState(true);
  const [isLoading, setLoading] = useState(false);
  useEffect(() => {
    if (!isWanted || !pipeline) { setFields([]); setValues({}); return undefined; }
    let isAlive = true;
    setLoading(true);
    api.generate.params(pipeline).then((answer) => {
      if (!isAlive) return;
      setFields(answer.fields);
      setLive(answer.live);
      setValues(Object.fromEntries(answer.fields.map((field) => [paramKey(field), field.value])));
    }).catch((error) => isAlive && showBanner.error(error)).finally(() => isAlive && setLoading(false));
    return () => { isAlive = false; };
  }, [pipeline, isWanted]);
  const shown = knobs ? knobKeys(knobs) : new Set<string>();
  const optional = fields.filter((field) => !shown.has(paramKey(field)));
  return { fields, values, isLive, isLoading, optional, changed: optional.filter((field) => isChanged(field, values)),
    setValue: (key: string, value: unknown) => setValues((now) => ({ ...now, [key]: value })) };
}

export type Params = ReturnType<typeof useParams>;
