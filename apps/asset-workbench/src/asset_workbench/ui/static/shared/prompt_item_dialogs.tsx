// What a saved prompt's ⋯ opens over the prompt library (prompt_panes.tsx): its versions with
// what changed, and the prompt to file it under as a variation.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { useBanner } from "../ui/banner.js";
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

type ParentPickerProps = { entry: LibraryPrompt; onPick: (entry: LibraryPrompt, parent: LibraryPrompt) => void; onClose: () => void };

// Choosing the prompt to file another one under: a search over the library, minus the prompt itself.
// One of its own variations is refused by the server, which says so in the banner.
export function ParentPicker({ entry, onPick, onClose }: ParentPickerProps): JSX.Element {
  const showBanner = useBanner();
  const [text, setText] = useState("");
  const [found] = useAnswer(() => api.promptLibrary.search(text, { limit: 30 }), [text],
    { delay: SEARCH_DELAY, onError: (error) => showBanner.error(error) });
  const options = found ? found.entries.filter((option) => option.id !== entry.id) : [];
  const typed = text.trim();
  return <Dialog label={t("file under another prompt")} onClose={onClose} size="chooser">
    <DialogHeader title={t("make this a variation of…")} onClose={onClose} />
    <TwoPane
      main={<>
        <TextField label={t("search saved prompts")} value={text} placeholder={t("search")}
          onInput={(event) => setText(event.currentTarget.value)} />
        <PaneScroll>
          {options.length === 0 && <NoMatch inline title={typed ? t("no saved prompt matches “{query}”", { query: typed }) : t("no saved prompt matches")}
            onClear={typed ? () => setText("") : null}>{typed ? t("The search hides every saved prompt.") : t("There is no other saved prompt to file this under.")}</NoMatch>}
          <div class="plib-list">
            {options.map((option) => <PromptRow key={option.id} role={null} render={option.render} text={option.prompt}
              onPick={() => onPick(entry, option)} />)}
          </div>
        </PaneScroll>
      </>}
      side={<div class="plib-text">{entry.prompt}</div>} />
    <DialogFoot outcome={t("a pick files it at once")} onCancel={onClose} />
  </Dialog>;
}
