// What a quest's card and a dialog's page share: the name at their head, renamed in place.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { InlineName } from "../../ui/fields.js";
import { IconPencil } from "../../ui/icons.js";
import { NAME_MAX } from "./model.js";

type StoryTitleProps = { name: string; label: string; onRename: (name: string) => unknown; isRenaming: boolean; onRenaming: (isRenaming: boolean) => void };

export function StoryTitle({ name, label, onRename, isRenaming, onRenaming }: StoryTitleProps): JSX.Element {
  return <InlineName name={name} onRename={onRename} label={label} title={t("rename")} className="story-title"
    inputClassName="story-rename" maxLength={NAME_MAX} editing={isRenaming} onEditing={onRenaming}><h3>{name}</h3><IconPencil size="xs" /></InlineName>;
}
