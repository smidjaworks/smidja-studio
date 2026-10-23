"use strict";

// Editing one prompt by talking to the writer: say what to change, see the prompt with only that
// changed (a word diff against the text it started from), and keep going. Each answer is the whole
// prompt, so "use this" takes the latest as it is. The thread is the page's; every ask sends it.
// Used under a batch row's rewrite ("edit this one") and under a saved prompt's text box.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useProgress } from "../state/progress.js";
import { useBanner } from "../ui/banner.js";
import { diffWords } from "../lib/diff.js";

// `prompt` is the text the thread starts from; `onUse(text)` takes the latest answer.
// `quick` are nudges to ask with one click; `children` go in the foot, before "use this".
export function PromptChat({ prompt, target, rules = "", quick = [], useLabel = "use this", onUse, children }) {
  const track = useProgress();
  const showBanner = useBanner();
  const [turns, setTurns] = useState([]); // [{ ask, prompt, note, unchanged }], oldest first
  const [ask, setAsk] = useState("");
  const [asking, setAsking] = useState(false);
  const latest = turns.length ? turns[turns.length - 1] : null;

  const send = (text) => {
    const wanted = (text ?? ask).trim();
    if (!wanted || asking) return;
    setAsking(true);
    const body = { prompt, ask: wanted, turns: turns.map((t) => ({ ask: t.ask, prompt: t.prompt })), target_model: target || null, rules };
    track("editing a prompt", (id) => api.prompts.chatEdit(body, id))
      .then((answer) => {
        setTurns((now) => [...now, { ask: wanted, prompt: answer.prompt, note: answer.note || answer.format_note, unchanged: answer.unchanged }]);
        setAsk("");
      })
      .catch((e) => showBanner(e, true))
      .finally(() => setAsking(false));
  };

  return html`<div class="pchat">
    ${turns.length > 0 && html`<ol class="pchat-thread" aria-label="what you asked and what the writer changed">
      ${turns.map((t, i) => html`<li key=${i}>
        <div class="pchat-turn"><span class="pchat-who">you</span><span>${t.ask}</span></div>
        <div class="pchat-turn"><span class="pchat-who">writer</span>
          ${t === latest
            ? html`<div class="pchat-answer">
                <div class="pdiff" aria-label="the prompt with the changes asked for">
                  ${diffWords(prompt, t.prompt).map((part, k) => part.kind === "same"
                    ? html`<span key=${k}>${part.text} </span>`
                    : part.kind === "add" ? html`<ins key=${k}>${part.text} </ins>` : html`<del key=${k}>${part.text} </del>`)}
                </div>
                ${(t.note || t.unchanged) && html`<span class="hint">${t.unchanged ? "nothing changed" + (t.note ? ": " : "") : ""}${t.note}</span>`}
              </div>`
            : html`<span class="hint">${t.note || "changed the prompt"} · superseded</span>`}</div>
      </li>`)}
    </ol>`}
    <label class="field"><span>${turns.length ? "what else should change?" : "what should change?"}</span>
      <input type="text" class="select text" value=${ask} disabled=${asking}
        placeholder=${turns.length ? "and only three tails" : "the crown becomes small antlers"}
        onInput=${(e) => setAsk(e.currentTarget.value)}
        onKeyDown=${(e) => { if (e.key === "Enter") { e.preventDefault(); send(); } }} /></label>
    <div class="regen-foot">
      ${quick.length > 0 && html`<span class="hint">quick:</span>`}
      ${quick.map((q) => html`<button type="button" key=${q} class="chip pick" disabled=${asking} onClick=${() => send(q)}>${q}</button>`)}
      <span class="grow"></span>
      ${children}
      <button type="button" class="btn tonal small" disabled=${asking || !ask.trim()} onClick=${() => send()}>
        ${asking ? "asking…" : turns.length ? "ask again" : "ask"}</button>
      <button type="button" class="btn filled small" disabled=${!latest || latest.unchanged || asking}
        onClick=${() => onUse(latest.prompt)}>${useLabel}</button>
    </div>
  </div>`;
}
