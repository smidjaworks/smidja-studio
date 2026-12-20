// A pin: the control in a drawer's head that docks it beside its page as a column, and undocks
// it again (the activity rail, the board's chat). The words are the drawer's own: `title` says
// what a press does, `label` names the button.

import type { JSX } from "preact";
import { IconButton } from "./icon_button.js";
import { IconPin } from "./icons.js";

type PinButtonProps = { isPinned: boolean; onPin: () => void; title: string; label: string };

export function PinButton({ isPinned, onPin, title, label }: PinButtonProps): JSX.Element {
  return (
    <IconButton icon={IconPin} filled={isPinned} className="rail-pin" pressed={isPinned} hint={title} label={label} onClick={onPin} />
  );
}
