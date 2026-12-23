// The prompts step's saved prompts and styles (prompts.tsx, the library drawer): how many there
// are and their tags, the styles, and what the step does with them. And the texts of the renders
// kept in assets, so a row whose render was kept says so.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { SEARCH_MOST } from "../../shared/assets_search_model.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { folded, tagsOf } from "./prompts_model.js";
import type { BatchRow, Undo } from "./prompts_model.js";
import { withSaved, withStyleOnAll } from "./rows_model.js";
import type { BatchRows } from "./use_batch.js";
import { t, tn } from "../../lib/i18n.js";

type Style = Schema<"PromptStyle">;
type LibraryPrompt = Schema<"LibraryPrompt">;

// The library's count and tags, its styles, and the kept renders' texts, each read again on demand.
function useLibraryCounts() {
  const showBanner = useBanner();
  // The drawer searches the library itself; the stage keeps how many there are and their tags.
  const [saved, setSaved] = useState<{ total: number; tags: string[] }>({ total: 0, tags: [] });
  const [revision, setRevision] = useState(0); // up whenever the library changed, so the drawer asks again
  const [styles, setStyles] = useState<Style[]>([]);
  // The texts of the renders kept in assets, folded, so a row whose render was kept says so.
  const [keptTexts, setKeptTexts] = useState<Set<string>>(() => new Set());
  const loadSaved = () => {
    setRevision((n) => n + 1);
    return Promise.all([api.promptLibrary.search("", { limit: 1 }), api.promptLibrary.facets()])
      .then(([found, facets]) => setSaved({ total: found.total, tags: facets.tags.map(([tag]) => tag) }))
      .catch((error) => showBanner.error(error));
  };
  const loadStyles = () => api.promptLibrary.styles().then((answer) => setStyles(answer.styles)).catch((error) => showBanner.error(error));
  const loadKept = () => api.assets.search("state:kept", { limit: SEARCH_MOST })
    .then((answer) => setKeptTexts(new Set((answer.entries || []).map((entry) => folded(entry.prompt)).filter(Boolean))))
    .catch(() => {}); // unread, no row is marked as kept; nothing else depends on it
  useEffect(() => { loadSaved(); loadStyles(); loadKept(); }, []);
  return { saved, revision, styles, keptTexts, loadSaved, loadStyles, loadKept };
}

type UseSavedOptions = { batch: BatchRows; rules: string; setRules: (change: (rules: string) => string) => void; setUndo: (undo: Undo) => void };

export function useSaved({ batch, rules, setRules, setUndo }: UseSavedOptions) {
  const showBanner = useBanner();
  const library = useLibraryCounts();
  const { rows, setRows } = batch;
  const fail = (error: Error) => showBanner.error(error);
  const saveToLibrary = (chosen: ReadonlyArray<BatchRow>) => api.promptLibrary
    .add(chosen.map((row) => ({ label: row.label, prompt: row.prompt, lyrics: row.lyrics || undefined, tags: tagsOf(row),
      parent_id: row.from_library || null })))
    .then((answer) => {
      showBanner.done(tn(answer.added.length, "added {n} prompt to saved prompts", "added {n} prompts to saved prompts")
        + (answer.already ? " · " + t("{n} already there", { n: answer.already }) : ""));
      return library.loadSaved();
    })
    .catch(fail);
  const saveStyle = (name: string) => api.promptLibrary.saveStyle(name, rules)
    .then((answer) => {
      showBanner(answer.replaced ? t("replaced the style “{name}”", { name: answer.style.name }) : t("saved the style “{name}”", { name: answer.style.name }));
      return library.loadStyles().then(() => true);
    })
    .catch((error) => { showBanner.error(error); return false; });
  const addToRules = (style: Style) => {
    setRules((now) => (now.includes(style.line) ? now : now.trim() ? `${now.trimEnd()}\n${style.line}` : style.line));
    showBanner.done(t("added “{name}” to the rules; the next prompts written follow it", { name: style.name }));
  };
  // Every prompt not culled gets the style's line after it, with an undo.
  const appendToAll = (style: Style) => {
    const next = withStyleOnAll(rows, style.line);
    const changed = next.filter((row, i) => row.prompt !== rows[i].prompt).length;
    if (changed === 0) { showBanner(t("every prompt already says “{line}”", { line: style.line })); return; }
    setRows(next);
    setUndo({ rows, sync: false, message: tn(changed, "Added “{name}” to {n} prompt", "Added “{name}” to {n} prompts", { name: style.name }) });
  };
  return {
    ...library, saveToLibrary, saveStyle, addToRules, appendToAll,
    insertSaved: (entry: LibraryPrompt) => setRows((now) => withSaved(now, entry)),
    untagSaved: (entry: LibraryPrompt, tag: string) => api.promptLibrary.tag(entry.id, { remove_tags: [tag] }).then(library.loadSaved).catch(fail),
    removeStyle: (style: Style) => api.promptLibrary.removeStyle(style.id).then(library.loadStyles).catch(fail),
    removeSaved: (entry: LibraryPrompt) => api.promptLibrary.remove(entry.id).then(library.loadSaved).catch(fail),
  };
}

export type Saved = ReturnType<typeof useSaved>;
