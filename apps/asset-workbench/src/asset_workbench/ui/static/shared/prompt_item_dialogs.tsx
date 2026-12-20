// What a saved prompt's ⋯ opens over the prompt library (prompt_panes.tsx): its versions with
// what changed, and the prompt to file it under as a variation.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import type { AnswerState } from "../lib/hooks.js";
import { useAction } from "../ui/action.js";
import { TextField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { DialogError } from "../ui/dialog_error.js";
import { PaneScroll, TwoPane } from "../ui/two_pane.js";
import { CouldNotLoad, Loading, NoMatch } from "../ui/empty.js";
import { PromptDiff, SEARCH_DELAY, VersionList, usePromptVersions } from "./prompt_parts.js";
import type { LibraryPrompt } from "./prompt_parts.js";
import { PromptRow } from "./prompt_row.js";
import { t } from "../lib/i18n.js";

type VersionsDialogProps = { entry: LibraryPrompt; onChanged: () => void; onClose: () => void };

// The texts a saved prompt has had, newest first, and what changed between the one picked and the
// text it has now. Restoring keeps the text it replaces, so it can be undone by restoring that.
export function VersionsDialog({ entry, onChanged, onClose }: VersionsDialogProps): JSX.Element {
  const versionPick = usePromptVersions(entry, { deps: [entry.versions], inline: true, onRestored: () => { onChanged(); onClose(); } });
  const { versions, chosen, now, busy } = versionPick;
  return <Dialog label={t("versions of a saved prompt")} onClose={onClose} size="chooser" locked={busy}>
    <DialogHeader title={t("versions")} onClose={onClose} />
    <TwoPane
      main={<PaneScroll>
        {!versions && (versionPick.unread
          ? <CouldNotLoad inline title={t("could not read the versions")} error={versionPick.unread} onRetry={versionPick.reread} />
          : <Loading inline>{t("reading the versions…")}</Loading>)}
        {chosen && <div class="plib-diff stack gap-10">
          {chosen.current
            ? <div class="plib-text">{chosen.prompt}</div>
            : <PromptDiff before={chosen.prompt} after={now ? now.prompt : ""} />}
        </div>}
        <DialogError error={versionPick.problem} />
      </PaneScroll>}
      side={versions && chosen && <VersionList versionPick={versionPick} />} />
    <DialogFoot outcome={t("the text it replaces is kept as a version")} onCancel={onClose} cancelLabel={t("close")}
      commit={t("restore this version")} disabled={!versions || !chosen || chosen.current} busy={busy} onCommit={versionPick.restore} />
  </Dialog>;
}

type ParentPickerProps = { entry: LibraryPrompt; onFiled: () => void; onClose: () => void };

// Choosing the prompt to file another one under: a search over the library, minus the prompt itself.
// A pick files it at once; one of its own variations is refused by the server, said in the side.
export function ParentPicker({ entry, onFiled, onClose }: ParentPickerProps): JSX.Element {
  const [text, setText] = useState("");
  const search = useAnswer(() => api.promptLibrary.search(text, { limit: 30 }), [text], { delay: SEARCH_DELAY });
  const filing = useAction({ inline: true });
  const pick = (parent: LibraryPrompt) => filing.run(() => api.promptLibrary.setParent(entry.id, parent.id),
    { say: t("filed as a variation"), onDone: onFiled });
  return <Dialog label={t("file under another prompt")} onClose={onClose} size="chooser" locked={filing.busy}>
    <DialogHeader title={t("make this a variation of…")} onClose={onClose} />
    <TwoPane
      main={<>
        <TextField label={t("search saved prompts")} value={text} placeholder={t("search")}
          onInput={(event) => setText(event.currentTarget.value)} />
        <PaneScroll><ParentOptions search={search} entry={entry} typed={text.trim()} onClear={() => setText("")} onPick={pick} /></PaneScroll>
      </>}
      side={<><div class="plib-text">{entry.prompt}</div><DialogError error={filing.problem} /></>} />
    <DialogFoot outcome={t("filed under the prompt picked")} onCancel={onClose} />
  </Dialog>;
}

type ParentOptionsProps = {
  search: AnswerState<Answer<"listLibraryPrompts">>;
  entry: LibraryPrompt;
  typed: string;
  onClear: () => void;
  onPick: (parent: LibraryPrompt) => void;
};

// The prompts found: reading, a failed read with a retry, none, or the rows to pick from.
function ParentOptions({ search, entry, typed, onClear, onPick }: ParentOptionsProps): JSX.Element {
  if (search.error && !search.answer) {
    return <CouldNotLoad inline title={t("could not search the saved prompts")} error={search.error} onRetry={search.reload} />;
  }
  if (!search.answer) return <Loading inline>{t("searching…")}</Loading>;
  const options = search.answer.entries.filter((option) => option.id !== entry.id);
  if (options.length === 0) {
    return <NoMatch inline title={typed ? t("no saved prompt matches “{query}”", { query: typed }) : t("no saved prompt matches")}
      onClear={typed ? onClear : null}>{typed ? t("The search hides every saved prompt.") : t("There is no other saved prompt to file this under.")}</NoMatch>;
  }
  return <div class="plib-list">
    {options.map((option) => <PromptRow key={option.id} role={null} render={option.render} text={option.prompt}
      onPick={() => onPick(option)} />)}
  </div>;
}
