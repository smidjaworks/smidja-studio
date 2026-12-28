// The settings' right side (settings.tsx): a section's page (a head saying what it is for, then
// its settings in rows; the services' own are service_pages.tsx), or what a search found,
// gathered from every section, live controls and all.

import type { JSX } from "preact";
import { useBanner } from "../../ui/banner.js";
import { SettingGroup } from "../../ui/setting_row.js";
import { resetAllShown } from "../../lib/show_parts.js";
import { UpdatesSection } from "../updates.js";
import { AboutSection } from "../about_section.js";
import { FeatureRow, FeaturesSection } from "../features_section.js";
import { ModelPromptsSection } from "../model_prompts_section.js";
import { PalettesSection } from "../palettes_section.js";
import { DetectAll, ProgramsSection } from "../editors.js";
import { t, tw } from "../../lib/i18n.js";
import { SettingLine } from "./controls.js";
import { KeyRow, KnobRow } from "./key_rows.js";
import { SOUND_KNOBS, knobSection, playersOf, sectionName } from "./sections.js";
import type { FoundRow } from "./sections.js";
import { RowGroup, SectionHead, rowsOf } from "./section_parts.js";
import type { PageProps } from "./section_parts.js";
import { ComfyPage, LlmPage, WebSearchPage } from "./service_pages.js";
import { VoicePage } from "./voice_page.js";
import { ConnectionsPage } from "./connections_page.js";
import { ModelsPage } from "./models_page.js";
import type { Resettable, SettingsState } from "./state.js";

// A section's own settings in rows: those of no group first, then each group under its name
// (the registry's `group`), in the order the groups first appear.
function SectionRows({ state, section }: PageProps): JSX.Element | null {
  const rows = rowsOf(state, section.id);
  const groups = [...new Set(rows.map((row) => row.group).filter((group): group is string => !!group))];
  return (
    <>
      <RowGroup state={state} label={tw(section.name)} rows={rows.filter((row) => !row.group)} />
      {groups.map((group) => <RowGroup key={group} state={state} label={tw(group)} titled rows={rows.filter((row) => row.group === group)} />)}
    </>
  );
}

function GalleryPage({ state, section }: PageProps): JSX.Element {
  const showBanner = useBanner();
  const reset = (
    <button type="button" class="btn small text" title={t("each place's show… choice is forgotten, so it shows what is ticked here")}
      onClick={() => { resetAllShown(); showBanner.done(t("every place shows these defaults again")); }}>{t("reset every place to these")}</button>
  );
  return <><SectionHead section={section} tools={reset} /><SectionRows state={state} section={section} /></>;
}

// The head's *reset all…*, which asks first (settings.tsx).
function ResetAll({ state, what }: { state: SettingsState; what: Resettable }): JSX.Element {
  return <button type="button" class="btn small text" onClick={() => state.setResetting(what)}>{t("reset all…")}</button>;
}

function KeysPage({ state, section }: PageProps): JSX.Element {
  const { scopes } = state;
  return (
    <>
      <SectionHead section={section} tools={<ResetAll state={state} what="keys" />} />
      <p class="set-quiet">{t("esc, enter, the arrows and a held key stay as they are")}</p>
      {scopes.map((scope) => <SettingGroup key={scope.id} label={tw(scope.name)} title={tw(scope.name)}>
        {Object.entries(scope.actions).map(([id, binding]) => <KeyRow key={scope.id + "." + id} scope={scope} scopes={scopes} id={id} binding={binding} />)}
      </SettingGroup>)}
    </>
  );
}

function BehaviourPage({ state, section }: PageProps): JSX.Element {
  return (
    <>
      <SectionHead section={section} tools={<ResetAll state={state} what="knobs" />} />
      {state.knobScopes.filter((scope) => scope.id !== SOUND_KNOBS).map((scope) => <SettingGroup key={scope.id} label={tw(scope.name)} title={tw(scope.name)}>
        {Object.entries(scope.knobs).map(([id, knob]) => <KnobRow key={scope.id + "." + id} scope={scope} id={id} knob={knob} />)}
      </SettingGroup>)}
    </>
  );
}

// Playback (TODO canvas 2026-12-19, t12c; its id is still "sound"): the players group (the volume, whether a clip opens muted,
// and the players' seek, a knob moved here from behaviour), then the previews group.
function SoundPage({ state, section }: PageProps): JSX.Element {
  const rows = rowsOf(state, section.id);
  const players = playersOf(state.knobScopes);
  return (
    <>
      <SectionHead section={section} tools={<ResetAll state={state} what="sound" />} />
      <SettingGroup label={t("players")} title={t("players")}>
        {rows.filter((row) => row.group === "players").map((row) => <SettingLine key={row.id} state={state} id={row.id} />)}
        {players && Object.entries(players.knobs).map(([id, knob]) => <KnobRow key={id} scope={players} id={id} knob={knob} />)}
      </SettingGroup>
      <RowGroup state={state} label={t("previews")} titled rows={rows.filter((row) => row.group === "previews")} />
    </>
  );
}

export function SectionPage({ state, section }: PageProps): JSX.Element {
  switch (section.id) {
    case "updates": return <><SectionHead section={section} /><UpdatesSection /><SectionRows state={state} section={section} /></>;
    case "about": return <AboutSection head={(tools) => <SectionHead section={section} tools={tools} />} onLicences={() => state.setTab("models")} />;
    case "programs": return <><SectionHead section={section} tools={<DetectAll />} /><ProgramsSection /></>;
    case "gallery": return <GalleryPage state={state} section={section} />;
    case "features": return <><SectionHead section={section} /><FeaturesSection /></>;
    case "model_prompts": return <><SectionHead section={section} /><ModelPromptsSection /></>;
    case "palettes": return <PalettesSection head={(tools) => <SectionHead section={section} tools={tools} />} />;
    case "keys": return <KeysPage state={state} section={section} />;
    case "behaviour": return <BehaviourPage state={state} section={section} />;
    case "sound": return <SoundPage state={state} section={section} />;
    case "connections": return <ConnectionsPage state={state} section={section} />;
    case "models": return <ModelsPage section={section} />;
    case "comfyui": return <ComfyPage state={state} section={section} />;
    case "llm": return <LlmPage state={state} section={section} />;
    case "web_search": return <WebSearchPage state={state} section={section} />;
    case "voice_server": return <VoicePage state={state} section={section} />;
    default: return <><SectionHead section={section} /><SectionRows state={state} section={section} /></>;
  }
}

// One row a search found, drawn as its section draws it, under a crumb naming where it lives.
function FoundLine({ state, row }: { state: SettingsState; row: FoundRow }): JSX.Element {
  if ("scope" in row) return <KeyRow scope={row.scope} scopes={state.scopes} id={row.action} binding={row.binding} crumb={`${sectionName("keys")} › ${tw(row.scope.name)}`} />;
  if ("knobScope" in row) return <KnobRow scope={row.knobScope} id={row.knob} knob={row.def} crumb={`${sectionName(knobSection(row.knobScope.id))} › ${tw(row.knobScope.name)}`} />;
  if ("feature" in row) return <FeatureRow feature={row.feature} crumb={sectionName("features")} />;
  return <SettingLine state={state} id={row.id} crumb={sectionName(row.section)} />;
}

export function SearchResults({ state, found }: { state: SettingsState; found: FoundRow[] }): JSX.Element {
  const query = state.query.trim();
  return (
    <>
      <div class="set-found-head">
        <h3>{found.length ? t("settings matching “{query}”", { query }) : t("nothing matches “{query}”", { query })}</h3>
        {found.length > 0 && <span>{t("enter goes to the first · esc clears")}</span>}
      </div>
      {found.length > 0 && <SettingGroup label={t("search results")}>
        {found.map((row) => <FoundLine key={row.id} state={state} row={row} />)}
      </SettingGroup>}
    </>
  );
}
