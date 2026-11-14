// The settings dialog's right side (settings.tsx): a section's page (a head saying what it is for,
// then its settings in rows), or what a search found, gathered from every section, live controls
// and all.

import type { JSX } from "preact";
import { useBanner } from "../../ui/banner.js";
import { SettingGroup } from "../../ui/setting_row.js";
import { resetAllShown } from "../../lib/show_parts.js";
import { UpdatesSection } from "../updates.js";
import { FeatureRow, FeaturesSection } from "../features_section.js";
import { ModelPromptsSection } from "../model_prompts_section.js";
import { DetectAll, ProgramsSection } from "../editors.js";
import { t, tw } from "../../lib/i18n.js";
import { dayText } from "../../lib/format.js";
import { shownForProvider } from "./services.js";
import type { Test } from "./services.js";
import { ProviderCards, SettingLine, Status } from "./controls.js";
import { KeyRow, KnobRow } from "./key_rows.js";
import { sectionName } from "./sections.js";
import type { FoundRow, Section } from "./sections.js";
import type { SettingsState } from "./state.js";

type SectionHeadProps = { section: Section; tools?: Children };

function SectionHead({ section, tools = null }: SectionHeadProps): JSX.Element {
  const Icon = section.icon;
  return (
    <div class="set-head">
      <span class="set-head-icon" aria-hidden="true"><Icon size="lg" /></span>
      <span class="set-head-words"><h3>{tw(section.name)}</h3><span>{tw(section.about)}</span></span>
      {tools && <span class="set-head-tools">{tools}</span>}
    </div>
  );
}

type PageProps = { state: SettingsState; section: Section };

// A section's own settings in rows (the provider cards and programs are drawn their own way, and
// of the web search's rows only the chosen provider's).
function SectionRows({ state, section }: PageProps): JSX.Element {
  const rows = state.rows.filter((row) => row.section === section.id && !(section.id === "llm" && row.id === "llm_provider") && section.id !== "programs"
    && shownForProvider(row.id, state.search.provider));
  return <SettingGroup label={tw(section.name)}>{rows.map((row) => <SettingLine key={row.id} state={state} id={row.id} />)}</SettingGroup>;
}

function GalleryPage({ state, section }: PageProps): JSX.Element {
  const showBanner = useBanner();
  const reset = (
    <button type="button" class="btn small text" title={t("each place's show… choice is forgotten, so it shows what is ticked here")}
      onClick={() => { resetAllShown(); showBanner.done(t("every place shows these defaults again")); }}>{t("reset every place to these")}</button>
  );
  return <><SectionHead section={section} tools={reset} /><SectionRows state={state} section={section} /></>;
}

function KeysPage({ state, section }: PageProps): JSX.Element {
  const { scopes } = state;
  return (
    <>
      <SectionHead section={section} tools={<button type="button" class="btn small text" onClick={() => state.setResetting("keys")}>{t("reset all…")}</button>} />
      <p class="set-quiet">{t("Escape, Enter, the arrows and a held key stay as they are")}</p>
      {scopes.map((scope) => <SettingGroup key={scope.id} label={tw(scope.name)} title={tw(scope.name)}>
        {Object.entries(scope.actions).map(([id, binding]) => <KeyRow key={scope.id + "." + id} scope={scope} scopes={scopes} id={id} binding={binding} />)}
      </SettingGroup>)}
    </>
  );
}

function BehaviourPage({ state, section }: PageProps): JSX.Element {
  return (
    <>
      <SectionHead section={section} tools={<button type="button" class="btn small text" onClick={() => state.setResetting("knobs")}>{t("reset all…")}</button>} />
      {state.knobScopes.map((scope) => <SettingGroup key={scope.id} label={tw(scope.name)} title={tw(scope.name)}>
        {Object.entries(scope.knobs).map(([id, knob]) => <KnobRow key={scope.id + "." + id} scope={scope} id={id} knob={knob} />)}
      </SettingGroup>)}
    </>
  );
}

// What a remembered test says beside its state: when it was, and the model.
const testedWords = (test: Test): string => [test.at ? t("tested {day}", { day: dayText(test.at) }) : "", test.model].filter(Boolean).join(" · ");

// The LLM's test, in the head: where it stands (a fresh result, or the server's record of the
// last test of this provider) and the button.
function LlmTest({ state }: { state: SettingsState }): JSX.Element {
  const { test, isTesting, runTest } = state.llm;
  const model = (state.formState.form.llm_model as string | undefined) || t("the model"); // the form holds what the settings sent
  const okWords = test.remembered ? testedWords(test) : test.ms != null ? t("replied in {ms} ms", { ms: test.ms }) + (test.model ? ` · ${test.model}` : "") : "";
  return (
    <>
      <Status pill test={test} ok={okWords} testing={t("testing {model}…", { model })}
        err={test.remembered ? t("failed · {when}", { when: testedWords(test) }) : t("failed")} />
      <button type="button" class="btn small tonal" aria-label={t("test connection")} title={t("sends one tiny completion to this endpoint")}
        disabled={isTesting} onClick={runTest}>{isTesting ? t("testing…") : t("test")}</button>
    </>
  );
}

function LlmPage({ state, section }: PageProps): JSX.Element {
  const { test } = state.llm;
  return (
    <>
      <SectionHead section={section} tools={<LlmTest state={state} />} />
      {test.status === "err" && test.error && <p class="set-problem" role="alert">{test.error}{test.hint && <span>{test.hint}</span>}</p>}
      <ProviderCards state={state} />
      <SectionRows state={state} section={section} />
    </>
  );
}

export function SectionPage({ state, section }: PageProps): JSX.Element {
  switch (section.id) {
    case "updates": return <><SectionHead section={section} /><UpdatesSection /><SectionRows state={state} section={section} /></>;
    case "programs": return <><SectionHead section={section} tools={<DetectAll />} /><ProgramsSection /></>;
    case "gallery": return <GalleryPage state={state} section={section} />;
    case "features": return <><SectionHead section={section} /><FeaturesSection /></>;
    case "model_prompts": return <><SectionHead section={section} /><ModelPromptsSection /></>;
    case "keys": return <KeysPage state={state} section={section} />;
    case "behaviour": return <BehaviourPage state={state} section={section} />;
    case "llm": return <LlmPage state={state} section={section} />;
    default: return <><SectionHead section={section} /><SectionRows state={state} section={section} /></>;
  }
}

// One row a search found, drawn as its section draws it, under a crumb naming where it lives.
function FoundLine({ state, row }: { state: SettingsState; row: FoundRow }): JSX.Element {
  if ("scope" in row) return <KeyRow scope={row.scope} scopes={state.scopes} id={row.action} binding={row.binding} crumb={`${sectionName("keys")} › ${tw(row.scope.name)}`} />;
  if ("knobScope" in row) return <KnobRow scope={row.knobScope} id={row.knob} knob={row.def} crumb={`${sectionName("behaviour")} › ${tw(row.knobScope.name)}`} />;
  if ("feature" in row) return <FeatureRow feature={row.feature} crumb={sectionName("features")} />;
  return <SettingLine state={state} id={row.id} crumb={sectionName(row.section)} />;
}

export function SearchResults({ state, found }: { state: SettingsState; found: FoundRow[] }): JSX.Element {
  const query = state.query.trim();
  return (
    <>
      <div class="set-found-head">
        <h3>{found.length ? t("settings matching “{query}”", { query }) : t("nothing matches “{query}”", { query })}</h3>
        {found.length > 0 && <span>{t("Enter goes to the first · Esc clears")}</span>}
      </div>
      {found.length > 0 && <SettingGroup label={t("search results")}>
        {found.map((row) => <FoundLine key={row.id} state={state} row={row} />)}
      </SettingGroup>}
    </>
  );
}
