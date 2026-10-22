"use strict";

// The log dock: the audit trail along the bottom of the stage, like a terminal. What changed
// (every POST/PUT/DELETE), what was sent to ComfyUI and the writer's model, the renders and
// refine steps, and the server's warnings and errors, live as they are written (server-sent
// events) and paged back from audit.sqlite3 on scroll. Filters: level, source, this project or
// all, and text. Scrolling up (or ❚❚) holds the tail; what arrives meanwhile is counted on a pill.
// A row opens in place to its detail. The dock is resized from its top edge and collapses to one
// line. Its button in the title bar is off until settings › log turns it on. The bar also counts
// the tokens the writer's model used today (audit.sqlite3's token_counts), added to as calls end.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { Segmented, TextField } from "../ui/components.js";
import { ChipGroup } from "../ui/chip.js";
import { IconChevronDown, IconCopy, IconPause, IconPlay, IconX } from "../ui/icons.js";

const SOURCES = ["request", "comfy", "llm", "job", "server"];
const LEVELS = [["info", "all"], ["warn", "warn"], ["error", "error"]];
const RANK = { info: 0, warn: 1, error: 2 };
const PAGE = 200;
// The dock keeps this many rows; older ones come back by scrolling up.
const KEEP = 2000;
const MIN_HEIGHT = 140;

const folderName = (path) => (path ? path.split(/[\\/]/).filter(Boolean).pop() : "");
const clock = (at) => {
  const d = new Date(at);
  if (Number.isNaN(d.getTime())) return at;
  const pad = (n, w = 2) => String(n).padStart(w, "0");
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}.${pad(d.getMilliseconds(), 3)}`;
};
const many = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e4 ? `${Math.round(n / 1e3)}k` : n >= 1e3 ? `${(n / 1e3).toFixed(1)}k` : String(n));
const took = (ms) => (ms == null ? "" : ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${ms} ms`);

// Whether a live entry passes the filters the history was asked for with.
function passes(entry, { level, sources, project, q }) {
  if (RANK[entry.level] < RANK[level]) return false;
  if (sources.length && !sources.includes(entry.source)) return false;
  if (project && entry.project !== project) return false;
  if (q) {
    const text = [entry.action, entry.target, entry.status, entry.request_id, entry.job_id, JSON.stringify(entry.detail)]
      .join(" ").toLowerCase();
    if (!text.includes(q.toLowerCase())) return false;
  }
  return true;
}

function query({ level, sources, project, q }) {
  return {
    level: level === "info" ? null : level,
    source: sources.length && sources.length < SOURCES.length ? sources.join(",") : null,
    project: project || null,
    q: q || null,
  };
}

// The title bar's count of errors written while the dock is closed. Tails the trail only while
// the button is shown and the dock is shut; opening the dock clears it.
export function useLogErrors(enabled, open) {
  const [errors, setErrors] = useState(0);
  useEffect(() => { if (open) setErrors(0); }, [open]);
  useEffect(() => {
    if (!enabled || open || typeof EventSource === "undefined") return undefined;
    const source = api.audit.stream();
    source.addEventListener("entry", (e) => {
      try {
        if (JSON.parse(e.data).level === "error") setErrors((n) => n + 1);
      } catch (error) {
        /* a line that is not an entry */
      }
    });
    return () => source.close();
  }, [enabled, open]);
  return errors;
}

function Detail({ entry, onFind }) {
  const d = entry.detail || {};
  const copy = () => navigator.clipboard?.writeText(JSON.stringify(entry, null, 2)).catch(() => {});
  return html`<div class=${"log-detail " + entry.level}>
    <dl>
      ${entry.project && html`<dt>project</dt><dd title=${entry.project}>${folderName(entry.project)}</dd>`}
      ${entry.request_id && html`<dt>request</dt><dd>${entry.request_id}</dd>`}
      ${entry.job_id && html`<dt>job</dt><dd>${entry.job_id}</dd>`}
      ${d.path && html`<dt>path</dt><dd>${d.path}</dd>`}
      ${d.body && html`<dt>body</dt><dd class="dim">${d.body}</dd>`}
      ${d.model && html`<dt>model</dt><dd>${d.model}</dd>`}
      ${d.tokens_in != null && html`<dt>tokens</dt><dd>${d.tokens_in} in · ${d.tokens_out} out</dd>`}
      ${d.error && html`<dt>error</dt><dd>${d.error}</dd>`}
      ${d.logger && html`<dt>logger</dt><dd>${d.logger}</dd>`}
      <dt>when</dt><dd>${entry.at}</dd>
    </dl>
    ${d.traceback && html`<pre class="log-trace">${d.traceback}</pre>`}
    <div class="log-links">
      ${entry.request_id && html`<button type="button" class="btn text small" onClick=${() => onFind(entry.request_id)}>all of ${entry.request_id}</button>`}
      ${entry.job_id && html`<button type="button" class="btn text small" onClick=${() => onFind(entry.job_id)}>all of job ${entry.job_id}</button>`}
      <button type="button" class="btn text small" onClick=${copy}><${IconCopy} size=${12} /> copy</button>
    </div>
  </div>`;
}

function Row({ entry, open, onToggle, onFind }) {
  return html`<div class=${"log-entry " + entry.level + (open ? " open" : "")} data-id=${entry.id}>
    <button type="button" class="log-row" aria-expanded=${open} onClick=${onToggle}>
      <span class="log-at">${clock(entry.at)}</span>
      <span class="log-level">${entry.level}</span>
      <span class=${"log-source log-src-" + entry.source}>${entry.source}</span>
      <span class="log-job" title=${entry.job_id || ""}>${entry.job_id ? "#" + entry.job_id.slice(-6) : ""}</span>
      <span class="log-action">${entry.action}</span>
      <span class="log-target" title=${entry.target || ""}>${entry.target || ""}</span>
      <span class="log-status">${entry.status || ""}</span>
      <span class="log-ms">${took(entry.duration_ms)}</span>
    </button>
    ${open && html`<${Detail} entry=${entry} onFind=${onFind} />`}
  </div>`;
}

export function LogDock({ project, onClose }) {
  const [height, setHeight] = usePref("log.height", 300, { scope: "global", valid: (v) => typeof v === "number" });
  const [collapsed, setCollapsed] = usePref("log.collapsed", false, { scope: "global" });
  const [level, setLevel] = usePref("log.level", "info", { scope: "global", valid: (v) => v in RANK });
  const [sources, setSources] = usePref("log.sources", SOURCES, { scope: "global", valid: Array.isArray });
  const [scope, setScope] = usePref("log.scope", "project", { scope: "global" });
  const [typed, setTyped] = useState("");
  const [q, setQ] = useState("");
  const [rows, setRows] = useState([]);
  const [more, setMore] = useState(true);
  const [held, setHeld] = useState(false);
  const [waiting, setWaiting] = useState(0);
  const [live, setLive] = useState(false);
  const [openId, setOpenId] = useState(null);
  const [today, setToday] = useState(null);
  const listRef = useRef(null);
  const heldRef = useRef(false);
  heldRef.current = held;
  const filters = { level, sources, project: scope === "project" ? project : null, q };
  const key = JSON.stringify(filters);

  useEffect(() => {
    const t = setTimeout(() => setQ(typed.trim()), 250);
    return () => clearTimeout(t);
  }, [typed]);

  // The history for these filters, then the live tail from where it ends.
  useEffect(() => {
    let source = null;
    let gone = false;
    setRows([]);
    setWaiting(0);
    setLive(false);
    api.audit.list({ ...query(filters), limit: PAGE }).then((page) => {
      if (gone) return;
      setRows(page.entries.slice().reverse());
      setMore(page.entries.length === PAGE);
      if (typeof EventSource === "undefined") return;
      source = api.audit.stream(page.last_id);
      source.onopen = () => setLive(true);
      source.onerror = () => setLive(false);
      source.addEventListener("entry", (e) => {
        let entry;
        try {
          entry = JSON.parse(e.data);
        } catch (error) {
          return;
        }
        if (!passes(entry, filters)) return;
        if (heldRef.current) setWaiting((n) => n + 1);
        setRows((now) => (now.length >= KEEP ? [...now.slice(now.length - KEEP + 1), entry] : [...now, entry]));
      });
    }).catch(() => {});
    return () => { gone = true; if (source) source.close(); };
  }, [key]);

  // Today's tokens for the project (or all): counted on the server, then added to as calls end.
  // A new day starts again from what the server counts.
  const counted = filters.project || "";
  useEffect(() => {
    let gone = false;
    setToday(null);
    api.audit.tokens({ days: 1, project: counted || null }).then((t) => { if (!gone) setToday(t.today); }).catch(() => {});
    if (typeof EventSource === "undefined") return () => { gone = true; };
    const source = api.audit.stream();
    source.addEventListener("entry", (e) => {
      let entry;
      try {
        entry = JSON.parse(e.data);
      } catch (error) {
        return;
      }
      const d = entry.detail || {};
      if (entry.source !== "llm" || d.tokens_in == null || (counted && entry.project !== counted)) return;
      setToday((t) => t && {
        ...t, calls: t.calls + 1, tokens_in: t.tokens_in + d.tokens_in, tokens_out: t.tokens_out + d.tokens_out,
      });
    });
    return () => { gone = true; source.close(); };
  }, [counted]);

  // Following the tail: new rows scroll into view unless the tail is held.
  useEffect(() => {
    const list = listRef.current;
    if (list && !held) list.scrollTop = list.scrollHeight;
  }, [rows, held, collapsed]);

  // A row opened at the foot of the list brings its detail into view.
  useEffect(() => {
    if (openId == null) return;
    listRef.current?.querySelector(`[data-id="${openId}"]`)?.scrollIntoView({ block: "nearest" });
  }, [openId]);

  const older = () => {
    if (!more || !rows.length) return;
    const list = listRef.current;
    const before = list ? list.scrollHeight : 0;
    api.audit.list({ ...query(filters), limit: PAGE, before_id: rows[0].id }).then((page) => {
      setMore(page.entries.length === PAGE);
      setRows((now) => [...page.entries.slice().reverse(), ...now]);
      requestAnimationFrame(() => { if (list) list.scrollTop += list.scrollHeight - before; });
    }).catch(() => {});
  };

  const onScroll = (e) => {
    const list = e.currentTarget;
    const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 24;
    if (atEnd && held) { setHeld(false); setWaiting(0); } else if (!atEnd && !held) setHeld(true);
    if (list.scrollTop < 40) older();
  };
  const resume = () => { setHeld(false); setWaiting(0); };

  // Dragging the top edge sets the height, kept for next time.
  const drag = (down) => {
    down.preventDefault();
    const startY = down.clientY;
    const startH = height;
    const max = Math.round(window.innerHeight * 0.75);
    const move = (e) => setHeight(Math.max(MIN_HEIGHT, Math.min(max, startH + startY - e.clientY)));
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  const errors = rows.filter((r) => r.level === "error").length;
  const warns = rows.filter((r) => r.level === "warn").length;
  const newest = rows[rows.length - 1];

  if (collapsed) {
    return html`<section class="log-dock collapsed" aria-label="log">
      <button type="button" class="log-strip" aria-label="open the log" onClick=${() => setCollapsed(false)}>
        <span class="log-title">log</span>
        <span class=${"log-live" + (live ? " on" : "")}></span>
        ${newest
          ? html`<span class="log-at">${clock(newest.at)}</span>
              <span class=${"log-source log-src-" + newest.source}>${newest.source}</span>
              <span class="log-strip-text">${newest.action}${newest.status ? " · " + newest.status : ""}${newest.duration_ms != null ? " · " + took(newest.duration_ms) : ""}</span>`
          : html`<span class="log-strip-text">nothing yet</span>`}
        ${warns > 0 && html`<span class="log-count warn">${warns} warn</span>`}
        ${errors > 0 && html`<span class="log-count error">${errors} error</span>`}
        <span class="log-chevron up"><${IconChevronDown} size=${14} /></span>
      </button>
    </section>`;
  }

  return html`<section class="log-dock" aria-label="log" style=${{ height: height + "px" }}>
    <div class="log-grip" role="separator" aria-orientation="horizontal" aria-label="resize the log" onPointerDown=${drag}></div>
    <div class="log-bar">
      <span class="log-title">log</span>
      <span class=${"log-live" + (held ? " held" : live ? " on" : "")}>${held ? "held" : live ? "live" : "…"}</span>
      <${Segmented} label="level" value=${level} onChange=${setLevel}
        options=${LEVELS.map(([value, label]) => ({ value, label }))} />
      <${ChipGroup} label="sources" className="log-sources" value=${sources}
        options=${SOURCES.map((s) => ({ value: s, label: s, className: "log-chip log-src-" + s }))}
        onChange=${(next) => setSources(next.length ? next : SOURCES)} />
      <${Segmented} label="which project" value=${scope} onChange=${setScope}
        options=${[{ value: "project", label: "this project", disabled: !project }, { value: "all", label: "all" }]} />
      <span class="log-search">
        <${TextField} label="" title="search the log" value=${typed} placeholder="search action, target, error, id"
          onInput=${(e) => setTyped(e.currentTarget.value)} />
      </span>
      ${today && html`<span class="log-tokens" title=${`tokens the writer's model used today${counted ? " on this project" : ""}: ${today.calls} calls`}>
        ${many(today.tokens_in)} in · ${many(today.tokens_out)} out <span class="dim">tokens today</span>
      </span>`}
      <button type="button" class="btn tonal small" aria-pressed=${held}
        title=${held ? "follow the newest again" : "hold the tail where it is"}
        onClick=${() => (held ? resume() : setHeld(true))}>
        ${held ? html`<${IconPlay} size=${12} /> follow` : html`<${IconPause} size=${12} /> hold`}
      </button>
      <button type="button" class="icon-btn" title="collapse to one line" aria-label="collapse the log" onClick=${() => setCollapsed(true)}>
        <${IconChevronDown} size=${14} />
      </button>
      <button type="button" class="icon-btn" title="close the log" aria-label="close the log" onClick=${onClose}>
        <${IconX} size=${14} />
      </button>
    </div>
    <div class="log-list mono" ref=${listRef} onScroll=${onScroll} role="log" aria-live="off">
      ${rows.length === 0
        ? html`<div class="log-empty">
            <b>Nothing logged${filters.project ? " for this project" : ""}${q || level !== "info" || sources.length < SOURCES.length ? " that matches" : ""} yet.</b>
            <span>Saves, renders, ComfyUI and LLM calls show here as they happen. Reads are not logged.</span>
            ${filters.project && html`<button type="button" class="btn tonal small" onClick=${() => setScope("all")}>show all projects</button>`}
          </div>`
        : rows.map((entry) => html`<${Row} key=${entry.id} entry=${entry} open=${openId === entry.id}
            onToggle=${() => setOpenId(openId === entry.id ? null : entry.id)}
            onFind=${(text) => { setTyped(text); setQ(text); }} />`)}
    </div>
    ${held && waiting > 0 && html`<button type="button" class="log-more" onClick=${resume}>${waiting} new ↓</button>`}
  </section>`;
}
