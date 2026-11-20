// The target models prompts are written for: the forges the server has (GET /forges.json,
// forges.py), prompt-forge's built-in ones and those imported in settings › LLM. Held here so the
// prompts stage's writer and the setting offer the same list, and both hear an import or a remove
// at once. No list is spelled here: an empty one until the first read.

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "./api.js";
import { base64Of } from "./base64.js";
import { tw } from "./i18n.js";

export type Forge = Schema<"Forge">;
export type ForgePreview = Schema<"ForgePreview">;

let held: Forge[] = [];
const listeners = new Set<(forges: Forge[]) => void>();

const keep = (forges: Forge[]): Forge[] => {
  held = forges;
  listeners.forEach((listener) => listener(held));
  return held;
};

// The server's list, read again; a failed read keeps what was held.
export function loadForges(): Promise<Forge[]> {
  return api.forges.list().then((answer) => keep(answer.forges)).catch(() => held);
}

// The list for a component: read once as it mounts, then kept up with every change.
export function useForges(): Forge[] {
  const [forges, setForges] = useState<Forge[]>(held);
  useEffect(() => {
    listeners.add(setForges);
    loadForges();
    return () => { listeners.delete(setForges); };
  }, []);
  return forges;
}

// The forges as a SelectBox's options: [id, name, what it writes]. A built-in forge's words are
// translated (its description is a sentence the catalogs know); an imported one's read as written.
export const targetOptions = (forges: Forge[]): [string, string, string][] =>
  forges.map((forge) => [forge.id, forge.name, tw(forge.description)]);

// Whether the target writes songs, a caption and lyrics each: a forge of kind song.
export const writesSongs = (forges: Forge[], id: string): boolean =>
  forges.some((forge) => forge.id === id && forge.kind === "song");

const changed = <T>(answer: T): Promise<T> => loadForges().then(() => answer);

// A forge file read as it would be added, nothing kept: the preview before "add forge".
export const checkForge = (file: File): Promise<ForgePreview> =>
  base64Of(file).then((data) => api.forges.check(file.name, data));

// A forge file kept, offered as a target model from now on.
export const addForge = (file: File): Promise<Forge> =>
  base64Of(file).then((data) => api.forges.import(file.name, data)).then(changed);

export const removeForge = (id: string): Promise<unknown> => api.forges.remove(id).then(changed);
