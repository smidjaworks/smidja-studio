// The heading row every stage opens with. The rest of the page around the
// stages -- title bar, tabs, stepper -- is the host's.

import type { JSX } from "preact";
import { folderName } from "../../lib/format.js";

type StageHeadProps = { title: Children; count?: Children; folder?: string; actions?: Children; children?: Children };

// What it does, a word of status, the folder it reads (its last name, the
// whole path on hover), anything else the stage puts beside those, and its
// actions pushed to the right.
export function StageHead({ title, count, folder, actions, children }: StageHeadProps): JSX.Element {
  return (
    <div class="stage-head">
      <span class="stage-title">{title}</span>
      {count != null && <span class="count">{count}</span>}
      {folder && <span class="subtitle" title={folder}>{folderName(folder)}</span>}
      {children}
      {actions && <><span class="grow"></span><div class="actions">{actions}</div></>}
    </div>
  );
}
