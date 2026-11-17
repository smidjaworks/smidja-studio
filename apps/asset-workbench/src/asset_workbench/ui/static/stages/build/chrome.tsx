// The heading row every stage opens with. The rest of the page around the
// stages -- title bar, tabs, stepper -- is the host's.

import type { JSX } from "preact";
import { folderLabel } from "../../lib/format.js";
import { PlaceHelp } from "../../ui/place_help.js";

type StageHeadProps = { title: Children; count?: Children; folder?: string; actions?: Children; children?: Children };

// What it does with its "?" (the guide on the step, canvas 2026-11-17, T2), a word of status, the folder it reads (its last name, the
// whole path on hover), anything else the stage puts beside those, and its
// actions pushed to the right.
export function StageHead({ title, count, folder, actions, children }: StageHeadProps): JSX.Element {
  return (
    <div class="stage-head">
      <span class="stage-title">{title}</span><PlaceHelp />
      {count != null && <span class="count">{count}</span>}
      {folder && <span class="subtitle" title={folder}>{folderLabel(folder)}</span>}
      {children}
      {actions && <><span class="grow"></span><div class="actions">{actions}</div></>}
    </div>
  );
}
