// The log dock's rows (log.tsx): an entry's line, its detail opened in place, and the one line
// the dock collapses to.

import type { JSX } from "preact";
import { IconChevronDown, IconCopy } from "../../ui/icons.js";
import { folderName, msText } from "../../lib/format.js";
import { copyText } from "../../lib/download.js";
import { Facts } from "../../ui/facts.js";
import type { Fact } from "../../ui/facts.js";
import { detailOf, logTime } from "./log_model.js";
import type { AuditEntry } from "./log_model.js";

// The facts an entry's detail lists, those it has.
function factsOf(entry: AuditEntry): (Fact | null | false | "" | undefined)[] {
  const detail = detailOf(entry);
  return [
    entry.project && ["project", folderName(entry.project), { title: entry.project }],
    entry.request_id && ["request", entry.request_id],
    entry.job_id && ["job", entry.job_id],
    detail.model && ["model", detail.model],
    detail.tokens_in != null && ["tokens", `${detail.tokens_in} in · ${detail.tokens_out} out`],
    detail.logger && ["logger", detail.logger],
    ["when", entry.at],
    detail.path && ["path", detail.path, { wide: true }],
    detail.body && ["body", detail.body, { wide: true, dim: true }],
    detail.error && ["error", detail.error, { wide: true }],
  ];
}

function Detail({ entry, onFind }: { entry: AuditEntry; onFind: (text: string) => void }): JSX.Element {
  const { traceback } = detailOf(entry);
  const { request_id: requestId, job_id: jobId } = entry;
  const copy = () => copyText(JSON.stringify(entry, null, 2));
  return (
    <div class={"log-detail " + entry.level}>
      <Facts columns="auto" items={factsOf(entry)} />
      {traceback && <pre class="log-trace">{traceback}</pre>}
      <div class="log-links">
        {requestId && <button type="button" class="btn text small" onClick={() => onFind(requestId)}>all of {requestId}</button>}
        {jobId && <button type="button" class="btn text small" onClick={() => onFind(jobId)}>all of job {jobId}</button>}
        <button type="button" class="btn text small" onClick={copy}><IconCopy size="sm" /> copy</button>
      </div>
    </div>
  );
}

type LogRowProps = { entry: AuditEntry; isOpen: boolean; onToggle: () => void; onFind: (text: string) => void };

export function LogRow({ entry, isOpen, onToggle, onFind }: LogRowProps): JSX.Element {
  return (
    <div class={"log-entry " + entry.level + (isOpen ? " open" : "")} data-id={entry.id}>
      <button type="button" class="log-row" aria-expanded={isOpen} onClick={onToggle}>
        <span class="log-at">{logTime(entry.at)}</span>
        <span class="log-level">{entry.level}</span>
        <span class={"log-source log-src-" + entry.source}>{entry.source}</span>
        <span class="log-job" title={entry.job_id || ""}>{entry.job_id ? "#" + entry.job_id.slice(-6) : ""}</span>
        <span class="log-action">{entry.action}</span>
        <span class="log-target" title={entry.target || ""}>{entry.target || ""}</span>
        <span class="log-status">{entry.status || ""}</span>
        <span class="log-ms">{msText(entry.duration_ms)}</span>
      </button>
      {isOpen && <Detail entry={entry} onFind={onFind} />}
    </div>
  );
}

type CollapsedLogProps = { rows: AuditEntry[]; isLive: boolean; className: string; onOpen: () => void };

// The dock as one line: the newest entry, and how many warnings and errors it holds.
export function CollapsedLog({ rows, isLive, className, onOpen }: CollapsedLogProps): JSX.Element {
  const errors = rows.filter((row) => row.level === "error").length;
  const warns = rows.filter((row) => row.level === "warn").length;
  const newest = rows[rows.length - 1];
  return (
    <section class={"log-dock collapsed" + className} aria-label="log">
      <button type="button" class="log-strip" aria-label="open the log" onClick={onOpen}>
        <span class="log-title">log</span>
        <span class={"log-live" + (isLive ? " on" : "")}></span>
        {newest
          ? <><span class="log-at">{logTime(newest.at)}</span>
            <span class={"log-source log-src-" + newest.source}>{newest.source}</span>
            <span class="log-strip-text">{newest.action}{newest.status ? " · " + newest.status : ""}{newest.duration_ms != null ? " · " + msText(newest.duration_ms) : ""}</span></>
          : <span class="log-strip-text">nothing yet</span>}
        {warns > 0 && <span class="log-count warn">{warns} warn</span>}
        {errors > 0 && <span class="log-count error">{errors} error</span>}
        <span class="log-chevron up"><IconChevronDown size="md" /></span>
      </button>
    </section>
  );
}
