// The game place's licences tab (canvas 2026-11-21, C2): the files the game export put in the
// game's folder, a row each, with the pipelines they were made with and what those pipelines'
// models' licences let a studio where settings › appearance says it is do. It opens on the files
// to look at before the game is sold; the clear ones fold into a line. Under the table, the
// credits the models ask for and the store's AI disclosure, to copy. A second view (canvas
// 2026-11-21, D2) turns the rows into the models those files came from, each with the pipelines
// that ran it, how many files it is in, its page and its licence's text.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { Segmented, counted } from "../ui/toggles.js";
import { Facts } from "../ui/facts.js";
import { CouldNotLoad, EmptyState, Loading } from "../ui/empty.js";
import { IconChecklist } from "../ui/icons.js";
import { chipOf, clearLine, creditsText, disclosureText, exportBody, modelsLine, needsLook, setHref, trackHref } from "./licences_model.js";
import type { LicenceFile, Licences } from "./licences_model.js";
import { ModelLinks, ModelVerdict } from "./model_links.js";
import { whatWord } from "./godot_model.js";
import { useCopy } from "./use_copy.js";
import { t, tn } from "../lib/i18n.js";

type FileRowProps = { file: LicenceFile; region: string };

// What one file was made with: each pipeline's name and its verdict, its models in the title.
function MadeWith({ file, region }: FileRowProps): JSX.Element {
  if (!file.pipelines.length) return <span class="hint">{t("no model made it")}</span>;
  return <span class="lic-made">{file.pipelines.map((p) => {
    const chip = chipOf(p.verdict, region);
    return <span key={p.ref} class="pipes-name"><span>{p.name}</span>
      {chip && <span class={"chip " + chip.tone} title={modelsLine(p)}>{chip.word}</span>}</span>;
  })}</span>;
}

// How many renders of which set a sheet is of; of a sound or a line, only that it is one.
function MadeFrom({ file }: { file: LicenceFile }): JSX.Element {
  if (file.kind !== "sheet") return <span class="hint">{whatWord(file.kind)}</span>;
  return <>{file.renders ? tn(file.renders, "{n} render", "{n} renders") : <span class="hint">–</span>} · <span class="hint">{file.set}</span></>;
}

// The way to what the file was made from: a sheet's set, a sound's or a line's track.
function SourceLink({ file }: { file: LicenceFile }): JSX.Element | null {
  if (file.kind === "sheet") return <a class="btn text small" href={setHref(file.set)}>{t("show its set →")}</a>;
  return file.tracks.length ? <a class="btn text small" href={trackHref(file.tracks[0])}>{t("show its track →")}</a> : null;
}

// One file in the game's folder: where it is, what made it, how much of it, the way to its source.
function FileRow({ file, region }: FileRowProps): JSX.Element {
  return <tr>
    <th scope="row"><span class="mono">{file.path}</span></th>
    <td><MadeWith file={file} region={region} /></td>
    <td><MadeFrom file={file} /></td>
    <td class="pipes-actions"><SourceLink file={file} /></td>
  </tr>;
}

type FilesProps = { files: LicenceFile[]; region: string };

function FilesTable({ files, region }: FilesProps): JSX.Element {
  return <table class="disk-table" aria-label={t("files in the game's folder")}>
    <thead><tr>
      <th scope="col">{t("in the game's folder")}</th><th scope="col">{t("made with")}</th>
      <th scope="col">{t("made from")}</th><th scope="col"><span class="sr-only">{t("actions")}</span></th>
    </tr></thead>
    <tbody>{files.map((file) => <FileRow key={file.path} file={file} region={region} />)}</tbody>
  </table>;
}

// The credits and the store's AI disclosure, each with its copy button.
function CopyCard({ licences }: { licences: Licences }): JSX.Element {
  const copy = useCopy();
  const credits = creditsText(licences);
  const disclosure = disclosureText(licences);
  return <div class="card">
    <Facts columns={2} items={[[t("credits"), credits || null], [t("Steam AI disclosure"), disclosure]]} none={t("no model asks for a credit")} />
    <div class="game-tab-tools row gap-10"><span class="grow"></span>
      {credits && <button type="button" class="btn tonal small" onClick={() => copy(credits)}>{t("copy credits")}</button>}
      <button type="button" class="btn tonal small" onClick={() => copy(disclosure)}>{t("copy disclosure")}</button>
    </div>
  </div>;
}

type GameModel = Licences["uses"][number];

// One model the files came from: the pipelines that ran it, the files it is in, its links.
function ModelUseRow({ use, region }: { use: GameModel; region: string }): JSX.Element {
  return <tr>
    <th scope="row">{use.name}</th>
    <td><span class="mono">{use.pipelines.join(", ")}</span>
      <span class="hint lic-sub">{tn(use.files, "{n} file in the game's folder", "{n} files in the game's folder")}</span></td>
    <td><ModelVerdict verdict={use.verdict} region={region} terms={use.terms} credit={use.credit} /></td>
    <td>{use.licence ?? <span class="hint">{t("not a model the app knows")}</span>}</td>
    <td><ModelLinks name={use.name} page={use.page} url={use.url} /></td>
  </tr>;
}

function ModelsTable({ licences }: { licences: Licences }): JSX.Element {
  return <table class="disk-table lic-table" aria-label={t("models the game's files came from")}>
    <thead><tr>
      <th scope="col">{t("model")}</th><th scope="col">{t("in pipelines")}</th>
      <th scope="col">{t("for a game you sell")}</th><th scope="col">{t("licence")}</th>
      <th scope="col"><span class="sr-only">{t("links")}</span></th>
    </tr></thead>
    <tbody>{licences.uses.map((use) => <ModelUseRow key={use.name} use={use} region={licences.region} />)}</tbody>
  </table>;
}

type ToolsProps = { licences: Licences; view: string; onView: (view: string) => void; only: string; onOnly: (only: string) => void };

// The files or the models; which files are shown; where the studio is read as being.
function LicencesTools({ licences, view, onView, only, onOnly }: ToolsProps): JSX.Element {
  return <div class="game-tab-tools row gap-10">
    <Segmented label={t("view")} value={view} onChange={onView} options={[
      { value: "files", label: counted(t("the files"), licences.files.length) },
      { value: "models", label: counted(t("the models"), licences.uses.length) }]} />
    {view === "files" && <Segmented label={t("show")} value={only} onChange={onOnly} options={[
      { value: "look", label: counted(t("needs a look"), licences.counts.look) },
      { value: "all", label: counted(t("every file"), licences.files.length) }]} />}
    <span class="grow"></span>
    <span class="hint">{licences.region === "eu" ? t("read for a studio in the EU") : t("read for a studio outside the EU")} · <a href="#/settings/appearance">{t("change in settings")}</a></span>
  </div>;
}

// The tab once the check answered: the warning, the files, the clear ones in a line, the card.
function LicencesBody({ licences }: { licences: Licences }): JSX.Element {
  const [only, setOnly] = useState(licences.counts.look ? "look" : "all");
  const [view, setView] = useState("files");
  const files = only === "look" ? licences.files.filter(needsLook) : licences.files;
  const look = licences.counts.look;
  const tools = <LicencesTools licences={licences} view={view} onView={setView} only={only} onOnly={setOnly} />;
  if (view === "models") return <>
    {tools}
    <p class="hint">{t("The models the files in the game's folder came from, with what their licences let you do.")}</p>
    {licences.uses.length ? <ModelsTable licences={licences} /> : <p class="hint">{t("No file in the game's folder was made with a model.")}</p>}
    <p class="hint disk-note">{t("every model the workbench knows, supported or not: settings › models")} · <a href="#/settings/models">{t("open →")}</a></p>
  </>;
  return <>
    {tools}
    {look > 0 && <div class="note-warn" role="note">{tn(look, "{n} file in the game's folder was made with a model that is not licensed for a game you sell here, or that the app does not know. Redo it, or read that model's licence.", "{n} files in the game's folder were made with models that are not licensed for a game you sell here, or that the app does not know. Redo them, or read those models' licences.")}</div>}
    {files.length > 0 && <FilesTable files={files} region={licences.region} />}
    {only === "look" && licences.files.length > files.length && <p class="hint">{clearLine(licences.counts)}</p>}
    {licences.models.length > 0 && <CopyCard licences={licences} />}
    <p class="hint disk-note">{t("what each file was made from, by its history · licences read on {date}, a summary and not legal advice · the guide's Models and licences says more", { date: licences.read })}</p>
  </>;
}

export function LicencesTab(): JSX.Element {
  const body = exportBody();
  const asked = useAnswer<Licences>(() => (body ? api.catalog.gameLicences(body) : null), [JSON.stringify(body)]);
  if (!body) return <EmptyState icon={IconChecklist} title={t("nothing exported to the game yet")}>{t("This tab reads the game's folder the game export last wrote to. Export the catalog's sheets into the game first.")}</EmptyState>;
  if (asked.error) return <CouldNotLoad inline title={t("could not read the game's folder")} error={asked.error} onRetry={asked.reload} />;
  if (!asked.answer) return <Loading>{t("reading the game's folder…")}</Loading>;
  if (!asked.answer.files.length) return <EmptyState icon={IconChecklist} title={t("nothing of the export in the game's folder")}>{t("The game export has not written anything into {folder} yet.", { folder: body.folder ?? "" })}</EmptyState>;
  return <div class="game-tab stack"><LicencesBody licences={asked.answer} /></div>;
}
