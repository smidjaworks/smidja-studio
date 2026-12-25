// What a render always needs, always on screen (generate.tsx, canvas D3 A2): the pipeline, the
// character, its picture slots, the clip's or track's own knobs, and the count, size, seed, seed
// strategy and scope.

import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";
import { Combo, Select } from "../../ui/select.js";
import { Knob, NumberField } from "../../ui/fields.js";
import { IconDice } from "../../ui/icons.js";
import { CouldNotLoad } from "../../ui/empty.js";
import type { Unread } from "../../lib/hooks.js";
import { HelpTip } from "../../ui/help_tip.js";
import { BackdropField } from "../../shared/backdrop_field.js";
import { KindTag, PipelineIcon, isPicture } from "../../shared/pipeline_kind.js";
import type { Unit } from "../../shared/pipeline_kind.js";
import { SourceField } from "../generate_sources.js";
import type { Prompt } from "../generate_sources.js";
import { CharacterBar } from "../generate_character.js";
import { ClipKnobs, VIDEO_SIZES } from "../generate_knobs.js";
import { TrackKnobs } from "../generate_track.js";
import type { Workflow } from "../generate_tabs.js";
import { SIZES, STRATEGIES } from "../../shared/render_params.js";
import { PER_PROMPT_MOST, SCOPES } from "./generate_model.js";
import { randomSeed } from "../../lib/seeds.js";
import type { Render } from "./generate_model.js";
import type { Settings } from "./use_settings.js";
import type { Sources } from "./use_sources.js";

type SourcesProps = { sources: Sources; prompts: Prompt[]; images: Render[]; blocking: Set<string> };

// The hints under the slots: a reference that can be added, what is still to choose, and why the
// prompts' own pictures are not filled in.
function SourceHints({ sources, prompts, missing }: { sources: Sources; prompts: Prompt[]; missing: Sources["sources"] }): JSX.Element {
  const { hiddenRefs, promptPictures, toEdit } = sources;
  return <>
    {hiddenRefs.length > 0 && <p class="hint">
      <button type="button" class="btn text small" onClick={() => sources.setAdded((now) => [...now, hiddenRefs[0].node])}>
        {t("+ add a reference picture")}</button>
      {" " + tn(hiddenRefs.length, "this pipeline takes {n} more · without it the render uses only the picture to edit",
        "this pipeline takes {n} more · without them the render uses only the picture to edit")}</p>}
    {missing.length > 0 && <p class="hint">{missing.some((source) => sources.slot(source.node).mode === "each")
      ? t("this workflow starts from a picture; choose an image for every prompt: from the assets, or drop or paste a picture")
      : t("this workflow starts from a picture; choose one: from the assets, or drop or paste a picture")}{promptPictures > 0 && promptPictures < prompts.length
        ? " · " + t("the prompts written from words have no picture of their own") : ""}</p>}
    {toEdit.length > 1 && promptPictures > 0 && <p class="hint">{t("the prompts' own pictures are not filled in: this pipeline takes {n} pictures, and which one each is for cannot be told",
      { n: toEdit.length })}</p>}
  </>;
}

function SourceSlots({ sources, prompts, images, blocking, missing }: SourcesProps & { missing: Sources["sources"] }): JSX.Element {
  const { toEdit, picking, promptPictures, fromPrompts } = sources;
  const pictures = images.filter(isPicture);
  return <div class="sources">
    {sources.shownSources.map((source) => <SourceField key={source.node} source={source} slot={sources.slot(source.node)}
      prompts={prompts} images={pictures} imageOf={sources.imageOf} disabled={false}
      keep={sources.keep} onOne={(id) => sources.setOne(source.node, id)} onToGallery={sources.toGallery} onError={sources.showError}
      pasteHere={source.node === toEdit[0]?.node && !picking} warn={blocking.has(source.node)}
      fromPrompts={toEdit.length === 1 && source.node === toEdit[0].node && promptPictures ? fromPrompts : null}
      onMode={(mode) => sources.setMode(source.node, mode)}
      onChoose={(index, onChosen) => sources.setPicking({ node: source.node, index: index ?? null, onChosen })}
      onMany={(many) => sources.setMany(source.node, many)}
      onTakeOut={sources.isReference(source) ? () => sources.takeOut(source.node) : null} />)}
    <SourceHints sources={sources} prompts={prompts} missing={missing} />
  </div>;
}

type KnobFieldsProps = { settings: Settings; unit: Unit; prompts: Prompt[] };

// The seed's two choices are not obvious from their names: each has a "?" (canvas 2026-11-16, TA).
const StrategyHelp = (): JSX.Element => <HelpTip title={t("seed strategy")} guide={{ page: "app-generate", anchor: "seed-strategy" }} />;

const BackdropHelp = (): JSX.Element => <HelpTip title={t("background")} guide={{ page: "app-generate", anchor: "background-colour" }} />;

const ScopeHelp = (): JSX.Element => <HelpTip title={t("seed scope")} guide={{ page: "app-generate", anchor: "seed-scope" }} />;

// How many per prompt, the size (unless the aspect ratio sets it, or a track has none), the seed and its use,
// and the background a picture is asked for.
function KnobFields({ settings, unit, prompts }: KnobFieldsProps): JSX.Element {
  const { knobs, kind, isAudio } = settings;
  return <div class="fields render-knobs">
    <NumberField label={unit.perPrompt} min="1" max={PER_PROMPT_MOST} unit={unit.many} value={settings.perPrompt}
      onInput={(event) => settings.choosePerPrompt(event.currentTarget.value)} />
    {isAudio ? null : settings.isAspectSized && knobs?.size
      ? <Knob label={t("size")}>
          <span class="hint">{t("set by the aspect ratio and megapixels above ({source})", { source: knobs.size.source })}</span></Knob>
      : <Combo label={t("size (optional, W×H)")} value={settings.size}
          placeholder={knobs && knobs.size && knobs.size.mode === "wh" ? `${knobs.size.width}×${knobs.size.height}` : kind === "video" ? "832×480" : "768×768"}
          options={kind === "video" ? VIDEO_SIZES : SIZES} onInput={(event) => settings.chooseSize(event.currentTarget.value)} />}
    <NumberField label={t("seed")} min="0" stepper={false} value={settings.seed}
      title={t("the seed the first image starts from; the dice picks a random one")}
      action={{ icon: IconDice, label: t("random seed"), disabled: false, onClick: () => settings.setSeed(String(randomSeed())) }}
      onInput={(event) => settings.setSeed(event.currentTarget.value)} />
    <Select label={t("seed strategy")} value={settings.strategy} options={STRATEGIES} help={<StrategyHelp />}
      onChange={(event) => settings.setStrategy(event.currentTarget.value)} />
    {!isAudio && <Select label={t("seed scope")} value={settings.scope} options={SCOPES} help={<ScopeHelp />}
      onChange={(event) => settings.setScope(event.currentTarget.value)} />}
    {kind === "image" && <Knob label={<>{t("background")}<BackdropHelp /></>}>
      <BackdropField backdrop={settings.backdrop} none={t("leave it to the prompt")} prompts={prompts.map((prompt) => prompt.prompt)} /></Knob>}
  </div>;
}

type RenderSetupProps = {
  pipeline: string; preset: Workflow | null; settings: Settings; sources: Sources; prompts: Prompt[]; images: Render[];
  blocking: Set<string>; missing: Sources["sources"]; unread: Unread | undefined; unit: Unit; goPipeline?: (() => void) | null;
};

export function RenderSetup({ pipeline, preset, settings, sources, prompts, images, blocking, missing, unread, unit, goPipeline }: RenderSetupProps): JSX.Element {
  const { knobs, isAudio, knobValues, setKnobValues } = settings;
  return <section class="render-setup" aria-label={t("what and how to render")}>
    <div class="render-pipe">
      <span class="p-icon"><PipelineIcon type={preset?.type} size="lg" /></span>
      <span class="render-pipe-name">{preset?.name || pipeline}</span>
      {preset && <KindTag type={preset.type} />}
      <span class="grow"></span>
      {goPipeline && <button type="button" class="btn text small" onClick={goPipeline}>
        {t("change in pipeline →")}</button>}
    </div>
    <CharacterBar characters={settings.characters} value={settings.character} takesPictures={sources.sources.length > 0}
      onChange={settings.setAsked} />
    {unread && <CouldNotLoad inline title={t("what the pipeline takes could not be read")} error={unread.error} onRetry={unread.retry} />}
    {sources.sources.length > 0 && <SourceSlots sources={sources} prompts={prompts} images={images} blocking={blocking} missing={missing} />}
    {knobs && !isAudio && <ClipKnobs knobs={knobs} values={knobValues} onChange={setKnobValues} />}
    {knobs && isAudio && <TrackKnobs track={knobs.track} values={knobValues.track || {}}
      onChange={(track) => setKnobValues((now) => ({ ...now, track }))} />}
    <KnobFields settings={settings} unit={unit} prompts={prompts} />
  </section>;
}
