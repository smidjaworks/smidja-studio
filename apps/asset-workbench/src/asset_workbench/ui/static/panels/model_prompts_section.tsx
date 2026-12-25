// Settings › model prompts (canvas "TODO canvas 2026-11-06", P1): what the workbench says to a
// model, in its own words. A list of every prompt by group, an edited one dotted, beside the one
// picked: its text to edit, its variables (a click puts one at the cursor) and a preview with each
// variable's sample. An edit is kept when the box is left (or on ctrl+Enter), as every setting is;
// "reset to default" takes it back; a refused one stays with its reason, marked in the list, until
// it is put right. A reply contract the app reads word for word is shown, locked.
// The server checks each text (docs/spec/model-prompts.md); after a change the page builds its own
// pieces from the new texts too (lib/model_prompts.ts takeModelPrompts).

import { useRef, useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { useAnswer, useInOrder } from "../lib/hooks.js";
import { fillPrompt, takeModelPrompts } from "../lib/model_prompts.js";
import { ConfirmDialog } from "../shared/confirm.js";
import { Chip } from "../ui/chip.js";
import { CouldNotLoad, Loading } from "../ui/empty.js";
import { TextArea } from "../ui/fields.js";
import { IconAlert, IconLock } from "../ui/icons.js";
import { errorText, t, tn } from "../lib/i18n.js";

type ModelPrompt = Schema<"ModelPrompt">;
type Changes = Record<string, string | null>;

// The prompts by their group, the part of the id before its first dot, in the server's order.
function groupsOf(prompts: ReadonlyArray<ModelPrompt>): [string, ModelPrompt[]][] {
  const groups = new Map<string, ModelPrompt[]>();
  for (const prompt of prompts) {
    const group = prompt.id.split(".")[0] ?? prompt.id;
    groups.set(group, [...(groups.get(group) ?? []), prompt]);
  }
  return [...groups];
}

// What is written of a prompt and not kept yet, and why the server refused it.
type Draft = { text: string; problem: unknown };
type Drafts = Record<string, Draft>;

type PromptEdits = {
  prompts: ModelPrompt[] | null;
  problem: unknown;
  reload: () => void;
  picked: ModelPrompt | null;
  pick: (key: string) => void;
  drafts: Drafts;
  write: (prompt: ModelPrompt, text: string) => void;
  keep: (prompt: ModelPrompt) => void;
  reset: (prompt: ModelPrompt) => void;
  resetAll: (prompts: ModelPrompt[]) => Promise<void>;
};

const without = (drafts: Drafts, keys: string[]): Drafts =>
  Object.fromEntries(Object.entries(drafts).filter(([key]) => !keys.includes(key)));

// The drafts by prompt, held over every pick, so a refusal that comes back once another prompt is
// shown still has its text. Asks go in the order made; only a prompt's newest says how it ended.
function useDrafts(change: (changes: Changes) => Promise<void>) {
  const [drafts, setDrafts] = useState<Drafts>({});
  const asked = useRef<Record<string, number>>({});
  const inOrder = useInOrder();
  const begin = (key: string): (() => boolean) => {
    const mine = (asked.current[key] ?? 0) + 1;
    asked.current[key] = mine;
    return () => asked.current[key] === mine;
  };
  const send = (key: string, text: string, sent: string | null): void => {
    const isNewest = begin(key);
    setDrafts((now) => ({ ...now, [key]: { text, problem: null } }));
    inOrder(() => change({ [key]: sent }))
      // Kept, unless more was written meanwhile.
      .then(() => { if (isNewest()) setDrafts((now) => (now[key]?.text === text ? without(now, [key]) : now)); })
      .catch((problem: unknown) => { if (isNewest()) setDrafts((now) => ({ ...now, [key]: { text: now[key]?.text ?? text, problem } })); });
  };
  const write = (prompt: ModelPrompt, text: string): void =>
    setDrafts((now) => ({ ...now, [prompt.key]: { text, problem: now[prompt.key]?.problem ?? null } }));
  const keep = (prompt: ModelPrompt): void => {
    const text = drafts[prompt.key]?.text;
    if (text === undefined) return;
    if (text !== prompt.text) send(prompt.key, text, text);
    else setDrafts((now) => without(now, [prompt.key]));
  };
  const reset = (prompt: ModelPrompt): void => send(prompt.key, prompt.default, null);
  const resetAll = async (prompts: ModelPrompt[]): Promise<void> => {
    const keys = prompts.map((prompt) => prompt.key);
    keys.forEach(begin);
    await inOrder(() => change(Object.fromEntries(keys.map((key) => [key, null]))));
    setDrafts((now) => without(now, keys));
  };
  return { drafts, write, keep, reset, resetAll };
}

// The prompts as the server has them, the one picked, and changing some.
function usePromptEdits(): PromptEdits {
  const { answer: prompts, setAnswer: setPrompts, error: problem, reload } = useAnswer<ModelPrompt[]>(() => api.modelPrompts().then((answer) => answer.prompts), []);
  const [pickedKey, setPickedKey] = useState<string | null>(null);
  const change = async (changes: Changes): Promise<void> => {
    const answer = await api.changeModelPrompts(changes);
    setPrompts(answer.prompts);
    takeModelPrompts(answer.prompts);
  };
  const picked = prompts?.find((prompt) => prompt.key === pickedKey) ?? prompts?.find((prompt) => prompt.editable) ?? null;
  return { prompts, problem, reload, picked, pick: setPickedKey, ...useDrafts(change) };
}

// The section's body under its head.
export function ModelPromptsSection(): JSX.Element {
  const edits = usePromptEdits();
  const [isResetting, setResetting] = useState(false);
  if (edits.problem && !edits.prompts) return <CouldNotLoad inline title={t("the model prompts could not be read")} error={edits.problem} onRetry={edits.reload} />;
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
        <PromptList prompts={edits.prompts} picked={edits.picked} drafts={edits.drafts} onPick={edits.pick} />
        {edits.picked && <PromptEditor key={edits.picked.key} prompt={edits.picked} edits={edits} />}
      </div>
      {isResetting && <ConfirmDialog title={tn(edited.length, "reset {n} prompt?", "reset {n} prompts?")}
        body={t("Each goes back to the text the workbench ships with.")} action={t("reset")}
        onConfirm={() => edits.resetAll(edited)}
        onClose={() => setResetting(false)} />}
    </>
  );
}

type PromptListProps = { prompts: ModelPrompt[]; picked: ModelPrompt | null; drafts: Drafts; onPick: (key: string) => void };

function PromptList({ prompts, picked, drafts, onPick }: PromptListProps): JSX.Element {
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
              {!!drafts[prompt.key]?.problem && <span class="mp-refused" role="img" aria-label={t("not saved")}><IconAlert size="sm" /></span>}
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

type PromptEditorProps = { prompt: ModelPrompt; edits: PromptEdits };

function PromptEditor({ prompt, edits }: PromptEditorProps): JSX.Element {
  const box = useRef<HTMLTextAreaElement | null>(null);
  const { text, problem } = edits.drafts[prompt.key] ?? { text: prompt.text, problem: null };
  const write = (next: string): void => edits.write(prompt, next);
  const keep = (): void => edits.keep(prompt);
  return (
    <div class="mp-editor">
      <div class="mp-editor-head">
        <span class="mp-title grow" title={prompt.title}>{prompt.title}</span>
        <span class="mp-key">{prompt.key}</span>
        {prompt.editable && <button type="button" class="btn small text" disabled={!prompt.edited && text === prompt.default}
          onClick={() => edits.reset(prompt)}>{t("reset to default")}</button>}
      </div>
      {prompt.hint && <span class="hint">{prompt.hint}</span>}
      {prompt.editable
        ? <TextArea bare className="mp-text" rows="9" label={t("prompt text")} value={text} spellcheck={false} inputRef={box}
            onInput={(event) => write(event.currentTarget.value)} onBlur={keep} onSubmit={keep} />
        : <p class="mp-locked"><IconLock size="sm" /> {t("the app reads this reply word for word, so it cannot be edited")}</p>}
      {!!problem && <p class="set-row-error" role="alert">{errorText(problem)}</p>}
      {prompt.vars.length > 0 && <PromptVars prompt={prompt} onPut={(name) => putAtCursor(box.current, "$" + name, write)} />}
      <PromptPreview prompt={prompt} text={text} />
    </div>
  );
}


// Put `words` where the box's cursor is, and leave the cursor after them; at once, so what is
// typed next goes in there.
function putAtCursor(area: HTMLTextAreaElement | null, words: string, setText: (text: string) => void): void {
  if (!area) return;
  area.setRangeText(words, area.selectionStart, area.selectionEnd, "end");
  area.focus();
  setText(area.value);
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
