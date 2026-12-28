// The jobs page's pane (TODO canvas 2026-12-19, JG): the picked job beside the table, a
// `DetailsPane`. Its state's dot and its title; the pictures it has made so far (the line entry's
// `pictures`, the first seven, and how many of how many while it runs), or a voice job's lines; its bar and count; what
// kind it is, where it was asked, its line, when it began, which ComfyUI it runs on and where it is
// at (a render asked again, its pipeline and prompt too); its buttons in words.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { joined, timeText } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { Thumb } from "../../shared/thumb.js";
import { DetailsPane, useDetailsPane } from "../../ui/details_pane.js";
import type { Fact } from "../../ui/facts.js";
import { HowFarCell, RowButtons } from "./cells.js";
import { LINE_WORDS, beganOf, entryOf, fromOf, hostOf, kindOf, picturesOf } from "./facts.js";
import type { PageRow } from "./facts.js";
import { stateOf } from "./states.js";
import { isVoiceWork, whyFailed } from "../../state/progress_model.js";
import type { RenderEntry } from "../../state/progress_model.js";
import { useSavedServices } from "../../state/saved_services.js";
import type { SavedServices } from "../../state/saved_services.js";

const SHOWN = 7;

// Its pictures so far; while it runs with a known count, a last square says how many of how many.
function PanePictures({ page }: { page: PageRow }): JSX.Element | null {
  const pictures = picturesOf(page);
  const job = page.row.job;
  const counted = job?.running && job.total ? `${pictures.length}/${job.total}` : null;
  if (!pictures.length && !counted) return null;
  return (
    <div class="jobs-pane-pictures">
      {pictures.slice(0, SHOWN).map((id) => <Thumb key={id} src={api.generate.thumbUrl(id, 160)} className="jobs-pane-picture" />)}
      {counted && <span class="jobs-pane-count hint mono">{counted}</span>}
    </div>
  );
}

type JobPaneProps = { page: PageRow | null; isEnded: boolean };
type Item = NonNullable<RenderEntry["items"]>[number];

// How many of a line's takes are made, as a state: all, some while it is recorded, none.
function lineMark(items: Item[], isEnded: boolean): JSX.Element {
  const made = items.filter((item) => item.take).length;
  if (made === items.length) return <span class="st done">{t("recorded")}</span>;
  if (made > 0) return <span class="st wip">{t("{n} of {count}", { n: made, count: items.length })}</span>;
  return <span class="st planned">{isEnded || items.every((item) => item.status === "skipped") ? t("left out") : t("waiting")}</span>;
}

// The lines a recording is of, the words voices to choose say or what is heard in the sounds, each with how it stands.
function PaneLines({ page, isEnded }: JobPaneProps & { page: PageRow }): JSX.Element | null {
  const items = page.row.job?.items.length ? page.row.job.items as Item[] : entryOf(page)?.items ?? [];
  const ids = [...new Set(items.map((item) => item.line))];
  const lines = ids.map((id) => items.filter((item) => item.line === id));
  if (!lines.length) return null;
  return (
    <div class="stack gap-4">
      {lines.slice(0, SHOWN).map((own) => <div key={own[0].line ?? "voice"} class="row gap-8 jobs-pane-line">{lineMark(own, isEnded)}<span class="hint one-line" title={own[0].words ?? undefined}>{own[0].words}</span></div>)}
      {lines.length > SHOWN && <span class="hint">{tn(lines.length - SHOWN, "and {n} more line", "and {n} more lines")}</span>}
    </div>
  );
}

// What it is, as facts; one with nothing to say is left out.
function factsOf(page: PageRow, isEnded: boolean, saved: SavedServices): (Fact | false)[] {
  const host = hostOf(page, saved);
  const from = fromOf(page);
  const began = timeText(beganOf(page));
  return [
    [t("kind"), kindOf(page)],
    !!from && [t("from"), from],
    [t("line"), LINE_WORDS[isEnded ? "ended" : page.row.kind]()],
    !!began && [t("began"), began],
    !!host && [t("runs on"), joined(host.name, host.url), { wide: true }],
    !!page.row.line && [t("where it is"), page.row.line, { wide: true }],
    // A render asked again: what it renders.
    !!page.again?.pipeline && [t("pipeline"), page.again.pipeline, { wide: true }],
    !!page.again?.words && [t("prompt"), page.again.words, { wide: true }],
  ];
}

export function JobPane({ page, isEnded }: JobPaneProps): JSX.Element {
  const [isOpen, toggle] = useDetailsPane("jobs.pane");
  const saved = useSavedServices();
  const entry = page && entryOf(page);
  const title = page && <span class={"jobs-pane-title jobs-state " + stateOf(page.row)}><span class="jdot"></span>{page.row.title}</span>;
  return (
    <DetailsPane label={t("job")} open={isOpen} onFold={toggle} className="jobs-pane" title={title}
      more={page && <>
        {isVoiceWork(entry) ? <PaneLines page={page} isEnded={isEnded || entry?.state === "failed"} /> : <PanePictures page={page} />}
        {entry?.state === "failed" && <p class="hint warn">{whyFailed(entry)}</p>}
        {page.row.bar !== null && <HowFarCell row={page.row} />}
      </>}
      facts={page ? factsOf(page, isEnded, saved) : []}
      actions={page && <RowButtons buttons={[...page.row.buttons, ...page.more]} />}
      empty={<p class="hint">{t("pick a job to see it here")}</p>} />
  );
}
