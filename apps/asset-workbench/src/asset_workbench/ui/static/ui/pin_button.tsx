// A pin: the control in a drawer's head that docks it beside its page as a column, and undocks
// it again (the activity rail, the board's chat). The words are the drawer's own: `title` says
// what a press does, `label` names the button.

import type { JSX } from "preact";
import { IconPin } from "./icons.js";

type PinButtonProps = { isPinned: boolean; onPin: () => void; title: string; label: string };

export function PinButton({ isPinned, onPin, title, label }: PinButtonProps): JSX.Element {
  return (
    <button type="button" class={"icon-btn rail-pin" + (isPinned ? " on" : "")} aria-pressed={isPinned} title={title} aria-label={label} onClick={onPin}>
      <IconPin size="md" filled={isPinned} /></button>
  );
}
