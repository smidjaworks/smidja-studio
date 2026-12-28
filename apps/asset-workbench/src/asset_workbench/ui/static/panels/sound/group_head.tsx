// *GroupHead* (voices canvas 2026-12-27), the head of a group of lines or sounds: a mark, whose it
// is, its controls and what is owed in it. It holds buttons, so only its chevron folds the group.

import type { ComponentChildren, JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { IconButton } from "../../ui/icon_button.js";
import { IconChevronDown, IconChevronRight } from "../../ui/icons.js";

type GroupHeadProps = { name: string; isOpen: boolean; onFold: () => void; summary: string; mark: JSX.Element; who: ComponentChildren; children?: ComponentChildren };

export function GroupHead({ name, isOpen, onFold, summary, mark, who, children }: GroupHeadProps): JSX.Element {
  return (
    <div class="cat-group-head cast-head">{mark}<span class="who grow">{who}</span>
      {children}<span class="sum">{summary}</span>
      <IconButton icon={isOpen ? IconChevronDown : IconChevronRight} label={isOpen ? t("fold {name}", { name }) : t("unfold {name}", { name })} aria-expanded={isOpen} onClick={onFold} /></div>
  );
}
