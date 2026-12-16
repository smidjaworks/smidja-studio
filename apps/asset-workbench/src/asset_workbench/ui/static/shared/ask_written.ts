// The prompt a pipeline writes from the change in the ask bar, read before it renders (canvas *the
// prompt in the bar* 2026-12-16, A: *write it with my change*). Only the pipeline's enhancer runs
// (`POST /generate/written-prompt`); the render then sends exactly what it wrote.
//
// A written prompt belongs to what it was written from: the words, the pipeline, the pictures it
// takes and their size. Anything of that changed, it is not what is sent, and one still being
// written is stopped. It stays with the picture, as the words do, until the change is rendered.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useAction } from "../ui/action.js";
import { useProgress } from "../state/progress.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import type { EditPicture } from "./edit_modes.js";
import { bodyOf, editKey } from "./edit_pictures.js";
import type { EditForm } from "./edit_pictures.js";

type Written = { from: string; text: string };
const kept = new Map<string, Written>();

// What the pipeline writes from, of the edit the bar would ask for.
function askOf(form: EditForm, image: string): BodyOf<"writePromptFromChange"> {
  const { workflow, instruction, slots, max_side } = bodyOf(form, [image]);
  return { workflow, image, instruction, slots, max_side } as BodyOf<"writePromptFromChange">;
}

// The picture as the server holds it: one that is no render here is copied into the project first.
export const heldId = async (picture: EditPicture): Promise<string> =>
  picture.render ?? (await api.generate.keepSource({ library_id: picture.library })).id;

const isGivenUp = (error: unknown, signal: AbortSignal): boolean => signal.aborted || (error as { code?: string }).code === "line.taken_off";

// `text`: the written prompt that is sent as things stand, or "". `write(onDone)` asks for one.
export function useWritten(form: EditForm, pictures: ReadonlyArray<EditPicture>) {
  const track = useProgress();
  const action = useAction();
  const key = editKey(pictures);
  const [written, setWritten] = useState<Written | null>(() => kept.get(key) ?? null);
  const from = JSON.stringify(askOf(form, key));
  const going = useRef<AbortController | null>(null);
  const stop = () => going.current?.abort();
  useEffect(() => stop, [from]);
  const keep = (next: Written | null) => { if (next) kept.set(key, next); else kept.delete(key); setWritten(next); };
  const ask = async (picture: EditPicture, signal: AbortSignal): Promise<string> => {
    const body = askOf(form, await heldId(picture));
    const answer = await track(t("write a prompt"), (id) => api.generate.writePrompt(body, id, signal), { stage: "assets" });
    return answer.written;
  };
  const write = (onDone: () => void) => {
    const { one } = form;
    if (!one || action.busy) return;
    const { signal } = going.current = new AbortController();
    action.run(() => ask(one, signal).catch((error) => { throw isGivenUp(error, signal) ? { cancelled: true } : error; }),
      { onDone: (text) => { if (!signal.aborted) { keep({ from, text }); onDone(); } } });
  };
  return {
    canWrite: form.isEnhanced && !!form.one && form.isReady, isWriting: action.busy, write, stop,
    text: written?.from === from && form.isEnhanced ? written.text : "", drop: () => keep(null),
  };
}

export type WrittenState = ReturnType<typeof useWritten>;
