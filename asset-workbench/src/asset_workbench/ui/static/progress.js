"use strict";

// One thin bar for the things that take a while: writing prompts (one LLM
// call) and rendering (many ComfyUI generations). There is one, held by the
// provider at the root, reached through useProgress(). A tracked request
// carries an id the server files its counts under, and the bar polls those
// counts until the request settles.

import { createContext } from "./vendor/preact.module.js";
import { useCallback, useContext, useRef, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import * as api from "./api.js";

const POLL_MS = 250;

// Without a provider, tracking is just running.
const ProgressContext = createContext((label, run) => run(undefined));

function newId() {
  return typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : Date.now().toString(36) + Math.random().toString(36).slice(2);
}

export function ProgressProvider({ children }) {
  const [job, setJob] = useState(null);
  const shown = useRef(null);

  const track = useCallback((label, run) => {
    const id = newId();
    shown.current = id;
    setJob({ id, label, done: 0, total: null });

    const timer = setInterval(() => {
      api
        .progress(id)
        .then((data) => {
          if (shown.current !== id) return;
          setJob((current) =>
            current && current.id === id
              ? { ...current, label: data.label || current.label, done: data.done, total: data.total }
              : current
          );
        })
        .catch(() => {});
    }, POLL_MS);

    const settle = () => {
      clearInterval(timer);
      if (shown.current === id) {
        shown.current = null;
        setJob(null);
      }
    };

    let promise;
    try {
      promise = Promise.resolve(run(id));
    } catch (error) {
      settle();
      throw error;
    }
    promise.then(settle, settle);
    return promise;
  }, []);

  return html`<${ProgressContext.Provider} value=${track}>
    ${children}
    ${job && html`<${Bar} job=${job} />`}
  <//>`;
}

function Bar({ job }) {
  const known = job.total != null && job.total > 0;
  const percent = known ? Math.min(100, Math.round((100 * job.done) / job.total)) : 0;
  const count = known ? `${job.done} / ${job.total}` : "";
  return html`<div class="progress" role="progressbar" aria-label=${job.label}
      aria-valuemin="0" aria-valuemax="100" aria-valuenow=${known ? percent : null}>
      <span class=${"progress-fill" + (known ? "" : " indeterminate")}
            style=${known ? `width: ${percent}%` : null}></span>
    </div>
    <div class="progress-label">${job.label}${count ? " · " + count : ""}</div>`;
}

export function useProgress() {
  return useContext(ProgressContext);
}
