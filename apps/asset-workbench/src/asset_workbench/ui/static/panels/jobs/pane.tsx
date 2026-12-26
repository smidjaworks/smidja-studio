// The jobs page's pane (TODO canvas 2026-12-19, JG): the picked job beside the table, a
// `DetailsPane`. Its state's dot and its title; the pictures it has made so far (the line entry's
// `pictures`, the first seven, and how many of how many while it runs); its bar and count; what
// kind it is, where it was asked, its line, when it began, which ComfyUI it runs on and where it is
// at (a render asked again, its pipeline and prompt too); its buttons in words.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { joined, timeText } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { Thumb } from "../../shared/thumb.js";
import { DetailsPane, useDetailsPane } from "../../ui/details_pane.js";
import type { Fact } from "../../ui/facts.js";
import { HowFarCell, RowButtons } from "./cells.js";
import { KIND_WORD, LINE_WORDS, beganOf, fromOf, hostOf, picturesOf } from "./facts.js";
import type { PageRow } from "./facts.js";
import { stateOf } from "./states.js";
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

// What it is, as facts; one with nothing to say is left out.
function factsOf(page: PageRow, isEnded: boolean, saved: SavedServices): (Fact | false)[] {
  const host = hostOf(page, saved);
  const from = fromOf(page);
  const began = timeText(beganOf(page));
  return [
    [t("kind"), KIND_WORD[page.row.kind]()],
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

type JobPaneProps = { page: PageRow | null; isEnded: boolean };

export function JobPane({ page, isEnded }: JobPaneProps): JSX.Element {
  const [isOpen, toggle] = useDetailsPane("jobs.pane");
  const saved = useSavedServices();
  const title = page && <span class={"jobs-pane-title jobs-state " + stateOf(page.row)}><span class="jdot"></span>{page.row.title}</span>;
  return (
    <DetailsPane label={t("job")} open={isOpen} onFold={toggle} className="jobs-pane" title={title}
      more={page && <>
        <PanePictures page={page} />
        {page.row.bar !== null && <HowFarCell row={page.row} />}
      </>}
      facts={page ? factsOf(page, isEnded, saved) : []}
      actions={page && <RowButtons buttons={[...page.row.buttons, ...page.more]} />}
      empty={<p class="hint">{t("pick a job to see it here")}</p>} />
  );
}
