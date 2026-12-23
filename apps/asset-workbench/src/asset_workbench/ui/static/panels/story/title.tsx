// What a quest's card and a dialog's page share: the name at their head, renamed in place, and
// what happens when the one open was removed meanwhile.

import type { JSX } from "preact";
import { ServerError } from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import type { Toaster } from "../../ui/banner.js";
import { InlineName } from "../../ui/fields.js";
import { IconPencil } from "../../ui/icons.js";
import { NAME_MAX } from "./model.js";

type StoryTitleProps = { name: string; label: string; onRename: (name: string) => unknown; isRenaming: boolean; onRenaming: (isRenaming: boolean) => void };

export function StoryTitle({ name, label, onRename, isRenaming, onRenaming }: StoryTitleProps): JSX.Element {
  return <InlineName name={name} onRename={onRename} label={label} title={t("rename")} className="story-title"
    inputClassName="story-rename" maxLength={NAME_MAX} editing={isRenaming} onEditing={onRenaming}><h3>{name}</h3><IconPencil size="xs" /></InlineName>;
}

// A read that failed is said; one of a thing that is gone goes back too.
export const goneOr = (showBanner: Toaster, onBack: () => void) => (error: Error): void => {
  showBanner.error(error);
  if (error instanceof ServerError && error.status === 404) onBack();
};
