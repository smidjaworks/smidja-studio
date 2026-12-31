// Settings › models (canvas 2026-11-21, D1): the one list of models the workbench knows by
// licence (model_licences.json, GET /settings/models). It opens on the supported ones, those a
// starter pipeline runs; "every known model" adds the rest. Each row says what the model is for,
// what its licence lets a studio where appearance says it is do, and links its page and licence.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { Segmented, counted } from "../../ui/toggles.js";
import { CouldNotLoad, Loading } from "../../ui/empty.js";
import { LOOK } from "../../shared/licences_model.js";
import { ModelLinks, ModelVerdict } from "../../shared/model_links.js";
import { StarterCredit } from "../../shared/starter_credit.js";
import { t, tn } from "../../lib/i18n.js";
import { SectionHead } from "./section_parts.js";
import type { Section } from "./sections.js";

type Models = Answer<"listKnownModels">;
type Model = Models["models"][number];

function ModelRow({ model, region }: { model: Model; region: string }): JSX.Element {
  return <tr>
    <th scope="row">{model.name}
      <span class="hint lic-sub">{model.support === "starter" ? t("starter · {files}", { files: model.starters.join(", ") }) : t("works, not tested")}</span></th>
    <td>{model.used_for}</td>
    <td><ModelVerdict verdict={model.verdict} region={region} terms={model.terms} credit={model.credit} /></td>
    <td>{model.licence}{model.from_press && <span class="hint lic-sub">{t("known from press, not read in full")}</span>}</td>
    <td><ModelLinks name={model.name} page={model.page} url={model.url} /></td>
  </tr>;
}

function ModelsTable({ models, region }: { models: Model[]; region: string }): JSX.Element {
  return <table class="disk-table lic-table" aria-label={t("models")}>
    <thead><tr>
      <th scope="col">{t("model")}</th><th scope="col">{t("used for")}</th>
      <th scope="col">{t("for a game you sell")}</th><th scope="col">{t("licence")}</th>
      <th scope="col"><span class="sr-only">{t("links")}</span></th>
    </tr></thead>
    <tbody>{models.map((model) => <ModelRow key={model.name} model={model} region={region} />)}</tbody>
  </table>;
}

function ModelsBody({ answer }: { answer: Models }): JSX.Element {
  const [only, setOnly] = useState("supported");
  const supported = answer.models.filter((model) => model.support === "starter");
  const restricted = supported.filter((model) => LOOK.includes(model.verdict)).length;
  return <>
    <Segmented label={t("show")} value={only} onChange={setOnly} options={[
      { value: "supported", label: counted(t("supported"), supported.length) },
      { value: "all", label: counted(t("every known model"), answer.models.length) }]} />
    {restricted > 0 && <div class="note-warn" role="note">{tn(restricted, "{n} of the supported models is restricted for a game you sell here. Any pipeline you add runs as well: a model marked commercial ok under every known model is a safe choice.", "{n} of the supported models are restricted for a game you sell here. Any pipeline you add runs as well: a model marked commercial ok under every known model is a safe choice.")}</div>}
    <ModelsTable models={only === "supported" ? supported : answer.models} region={answer.region} />
    <p class="set-quiet">{t("Supported: a starter pipeline ships for it and the tests run that pipeline. Any other ComfyUI pipeline runs too; every known model lists the models whose licence was read.")} <StarterCredit /></p>
    <p class="set-quiet">{t("Licences read on {date}. This is a summary to help you choose, not legal advice: open the licence before you sell. The guide's Models and licences says more.", { date: answer.read })}</p>
  </>;
}

export function ModelsPage({ section }: { section: Section }): JSX.Element {
  const asked = useAnswer<Models>(() => api.knownModels(), []);
  const where = asked.answer && (asked.answer.region === "eu" ? t("read for a studio in the EU") : t("read for a studio outside the EU"));
  const tools = where && <span class="hint">{where} · <a href="#/settings/appearance">{t("change")}</a></span>;
  return <>
    <SectionHead section={section} tools={tools} />
    {asked.error ? <CouldNotLoad inline title={t("could not read the models")} error={asked.error} onRetry={asked.reload} />
      : asked.answer ? <ModelsBody answer={asked.answer} /> : <Loading>{t("reading the models…")}</Loading>}
  </>;
}
