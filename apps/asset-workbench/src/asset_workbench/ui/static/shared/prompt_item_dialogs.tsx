// What a saved prompt's ⋯ opens over the prompt library (prompt_panes.tsx): its versions with
// what changed, and the prompt to file it under as a variation.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { useBanner } from "../ui/banner.js";
import { TextField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { Loading, NoMatch } from "../ui/empty.js";
import { PromptDiff, SEARCH_DELAY, VersionList, usePromptVersions } from "./prompt_parts.js";
import type { LibraryPrompt } from "./prompt_parts.js";

type VersionsDialogProps = { entry: LibraryPrompt; onChanged: () => void; onClose: () => void };

// The texts a saved prompt has had, newest first, and what changed between the one picked and the
// text it has now. Restoring keeps the text it replaces, so it can be undone by restoring that.
export function VersionsDialog({ entry, onChanged, onClose }: VersionsDialogProps): JSX.Element {
  const versionPick = usePromptVersions(entry, { deps: [entry.versions], onRestored: () => { onChanged(); onClose(); } });
  const { versions, chosen, now } = versionPick;
  return <Dialog label="versions of a saved prompt" onClose={onClose} size="medium">
    <DialogHeader title="versions" onClose={onClose} />
    <div class="dialog-body">
      {!versions && <Loading inline>reading the versions…</Loading>}
      {versions && chosen && <div class="plib-versions">
        <div class="plib-timeline-box"><VersionList versionPick={versionPick} /></div>
        <div class="plib-diff">
          {chosen.current
            ? <div class="plib-text">{chosen.prompt}</div>
            : <PromptDiff before={chosen.prompt} after={now ? now.prompt : ""} />}
        </div>
      </div>}
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" onClick={onClose}>close</button>
      <button type="button" class="btn filled" disabled={!versions || !chosen || chosen.current} onClick={versionPick.restore}>restore this version</button>
    </div>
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
  return <Dialog label="file under another prompt" onClose={onClose} size="medium">
    <DialogHeader title="make this a variation of…" onClose={onClose} />
    <div class="dialog-body plib-parent">
      <div class="plib-text">{entry.prompt}</div>
      <TextField label="search saved prompts" value={text} placeholder="search"
        onInput={(event) => setText(event.currentTarget.value)} />
      <div class="plib-list">
        {options.length === 0 && <NoMatch inline title={typed ? `no saved prompt matches “${typed}”` : "no saved prompt matches"}
          onClear={typed ? () => setText("") : null}>{typed ? "The search hides every saved prompt." : "There is no other saved prompt to file this under."}</NoMatch>}
        {options.map((option) => <button type="button" class="plib-pick" key={option.id}
          onClick={() => onPick(entry, option)}>{option.prompt}</button>)}
      </div>
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" onClick={onClose}>cancel</button>
    </div>
  </Dialog>;
}
