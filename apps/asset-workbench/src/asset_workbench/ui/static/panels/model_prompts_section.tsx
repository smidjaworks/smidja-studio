// Settings › model prompts (canvas "TODO canvas 2026-11-06", P1): what the workbench says to a
// model, in its own words. A list of every prompt by group, an edited one dotted, beside the one
// picked: its text to edit, its variables (a click puts one at the cursor) and a preview with each
// variable's sample. An edit is kept when the box is left (or on ctrl+Enter), as every setting is;
// "reset to default" takes it back. A reply contract the app reads word for word is shown, locked.
// The server checks each text (docs/spec/model-prompts.md); after a change the page builds its own
// pieces from the new texts too (lib/model_prompts.ts takeModelPrompts).

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { fillPrompt, takeModelPrompts } from "../lib/model_prompts.js";
import { ConfirmDialog } from "../shared/confirm.js";
import { Chip } from "../ui/chip.js";
import { Loading } from "../ui/empty.js";
import { TextArea } from "../ui/fields.js";
import { IconLock } from "../ui/icons.js";
import { errorText, t, tn } from "../lib/i18n.js";

type ModelPrompt = Schema<"ModelPrompt">;
type Changes = Record<string, string | null>;

// The prompts by their group, the part of the id before its first dot, in the server's order.
export function groupsOf(prompts: ReadonlyArray<ModelPrompt>): [string, ModelPrompt[]][] {
  const groups = new Map<string, ModelPrompt[]>();
  for (const prompt of prompts) {
    const group = prompt.id.split(".")[0] ?? prompt.id;
    groups.set(group, [...(groups.get(group) ?? []), prompt]);
  }
  return [...groups];
}

type PromptEdits = {
  prompts: ModelPrompt[] | null;
  problem: unknown;
  picked: ModelPrompt | null;
  pick: (key: string) => void;
  change: (changes: Changes) => Promise<void>;
};

// The prompts as the server has them, the one picked, and changing some.
function usePromptEdits(): PromptEdits {
  const [prompts, setPrompts] = useState<ModelPrompt[] | null>(null);
  const [problem, setProblem] = useState<unknown>(null);
  const [pickedKey, setPickedKey] = useState<string | null>(null);
  useEffect(() => {
    api.modelPrompts().then((answer) => setPrompts(answer.prompts), setProblem);
  }, []);
  const change = async (changes: Changes): Promise<void> => {
    const answer = await api.changeModelPrompts(changes);
    setPrompts(answer.prompts);
    takeModelPrompts(answer.prompts);
  };
  const picked = prompts?.find((prompt) => prompt.key === pickedKey) ?? prompts?.find((prompt) => prompt.editable) ?? null;
  return { prompts, problem, picked, pick: setPickedKey, change };
}

// The section's body under its head.
export function ModelPromptsSection(): JSX.Element {
  const edits = usePromptEdits();
  const [isResetting, setResetting] = useState(false);
  if (edits.problem) return <div class="note-error" role="alert">{errorText(edits.problem)}</div>;
  if (!edits.prompts) return <Loading inline>{t("reading the model prompts…")}</Loading>;
  const edited = edits.prompts.filter((prompt) => prompt.edited);
  return (
    <>
      <div class="mp-top">
        <span class="set-quiet grow">{edited.length
          ? tn(edited.length, "{n} prompt edited; the rest are as the workbench ships them", "{n} prompts edited; the rest are as the workbench ships them")
          : t("every prompt is as the workbench ships it")}</span>
        {edited.length > 0 && <button type="button" class="btn small text" onClick={() => setResetting(true)}>
          {tn(edited.length, "reset {n}…", "reset all {n}…")}</button>}
      </div>
      <div class="mp-split">
        <PromptList prompts={edits.prompts} picked={edits.picked} onPick={edits.pick} />
        {edits.picked && <PromptEditor key={edits.picked.key} prompt={edits.picked} onChange={edits.change} />}
      </div>
      {isResetting && <ConfirmDialog title={tn(edited.length, "reset {n} prompt?", "reset {n} prompts?")}
        body={t("Each goes back to the text the workbench ships with.")} action={t("reset")}
        onConfirm={() => edits.change(Object.fromEntries(edited.map((prompt) => [prompt.key, null])))}
        onClose={() => setResetting(false)} />}
    </>
  );
}

type PromptListProps = { prompts: ModelPrompt[]; picked: ModelPrompt | null; onPick: (key: string) => void };

function PromptList({ prompts, picked, onPick }: PromptListProps): JSX.Element {
  return (
    <div class="mp-list" role="listbox" aria-label={t("model prompts")}>
      {groupsOf(prompts).map(([group, members]) => (
        <div key={group} role="group" aria-label={group}>
          <div class="mp-group">{group}</div>
          {members.map((prompt) => (
            <button type="button" key={prompt.key} role="option" aria-selected={prompt.key === picked?.key}
              class={"mp-row" + (prompt.key === picked?.key ? " on" : "") + (prompt.editable ? "" : " locked")}
              title={prompt.title} onClick={() => onPick(prompt.key)}>
              <span class="mp-row-name">{nameOf(prompt)}</span>
              {prompt.edited && <span class="mp-dot" aria-label={t("edited")}></span>}
              {!prompt.editable && <IconLock size="sm" />}
            </button>
          ))}
        </div>
      ))}
    </div>
  );
}

// A row's name: the id without its group, and the variant it is for.
const nameOf = (prompt: ModelPrompt): string =>
  prompt.id.split(".").slice(1).join(".") + (prompt.variant ? ` @${prompt.variant}` : "");

type PromptEditorProps = { prompt: ModelPrompt; onChange: (changes: Changes) => Promise<void> };

function PromptEditor({ prompt, onChange }: PromptEditorProps): JSX.Element {
  const box = useRef<HTMLTextAreaElement | null>(null);
  const draft = useDraft(prompt, onChange);
  return (
    <div class="mp-editor">
      <div class="mp-editor-head">
        <span class="mp-title grow" title={prompt.title}>{prompt.title}</span>
        <span class="mp-key">{prompt.key}</span>
        {prompt.editable && <button type="button" class="btn small text" disabled={!prompt.edited && draft.text === prompt.default}
          onClick={draft.reset}>{t("reset to default")}</button>}
      </div>
      {prompt.hint && <span class="hint">{prompt.hint}</span>}
      {prompt.editable
        ? <TextArea bare className="mp-text" rows="9" label={t("prompt text")} value={draft.text} spellcheck={false} inputRef={box}
            onInput={(event) => draft.setText(event.currentTarget.value)} onBlur={draft.keep} onSubmit={draft.keep} />
        : <p class="mp-locked"><IconLock size="sm" /> {t("the app reads this reply word for word, so it cannot be edited")}</p>}
      {draft.problem && <p class="set-row-error" role="alert">{errorText(draft.problem)}</p>}
      {prompt.vars.length > 0 && <PromptVars prompt={prompt} onPut={(name) => putAtCursor(box.current, "$" + name, draft.setText)} />}
      <PromptPreview prompt={prompt} text={prompt.editable ? draft.text : prompt.text} />
    </div>
  );
}

type Draft = { text: string; problem: unknown; setText: (text: string) => void; keep: () => void; reset: () => void };

// The text being written, kept when it differs from what the server has.
function useDraft(prompt: ModelPrompt, onChange: (changes: Changes) => Promise<void>): Draft {
  const [text, setText] = useState(prompt.text);
  const [problem, setProblem] = useState<unknown>(null);
  const send = (changes: Changes): void => {
    setProblem(null);
    onChange(changes).catch(setProblem);
  };
  const keep = (): void => { if (text !== prompt.text) send({ [prompt.key]: text }); };
  const reset = (): void => { setText(prompt.default); send({ [prompt.key]: null }); };
  return { text, problem, setText, keep, reset };
}

// Put `words` where the box's cursor is, and leave the cursor after them.
function putAtCursor(area: HTMLTextAreaElement | null, words: string, setText: (text: string) => void): void {
  if (!area) return;
  const at = area.selectionStart ?? area.value.length;
  const text = area.value.slice(0, at) + words + area.value.slice(area.selectionEnd ?? at);
  setText(text);
  requestAnimationFrame(() => { area.focus(); area.setSelectionRange(at + words.length, at + words.length); });
}

type PromptVarsProps = { prompt: ModelPrompt; onPut: (name: string) => void };

function PromptVars({ prompt, onPut }: PromptVarsProps): JSX.Element {
  return (
    // A click on a chip keeps the focus in the box (no blur, so a half-written text is not kept).
    <div class="mp-vars row gap-6" onMouseDown={(event) => event.preventDefault()}>
      <span class="cap">{t("variables")}</span>
      {prompt.vars.map((one) => (
        <Chip key={one.name} className="mp-var" disabled={!prompt.editable} onClick={() => onPut(one.name)}
          title={t("sample: {sample}", { sample: sampleText(one) }) + (one.required ? "" : " · " + t("may be left out"))}>
          ${one.name}
        </Chip>
      ))}
      {prompt.editable && <span class="hint grow mp-vars-hint">{t("a click puts it at the cursor")}</span>}
    </div>
  );
}

const sampleText = (one: Schema<"PromptVar">): string =>
  Array.isArray(one.sample) ? one.sample.join(one.separator || ", ") : String(one.sample ?? "");

// The text with every variable's sample put in, or what stops it rendering.
function PromptPreview({ prompt, text }: { prompt: ModelPrompt; text: string }): JSX.Element {
  const samples = Object.fromEntries(prompt.vars.map((one) => [one.name, one.sample as string]));
  let shown: string;
  try {
    shown = fillPrompt(text, prompt.vars, samples, prompt.key);
  } catch {
    shown = t("a variable it needs is missing");
  }
  return <div class="mp-preview" aria-label={t("preview with the samples")}><span class="cap">{t("preview")}</span>{shown}</div>;
}
