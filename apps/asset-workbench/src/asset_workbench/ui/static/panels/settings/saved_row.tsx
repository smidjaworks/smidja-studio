// One saved host or connection as a settings row (host_list.tsx, connection_list.tsx): its name,
// where it points in mono, where it stands (the row's children, a `Status`), *in use* or *use
// this*, and ⋯ with edit…, test and remove…. The one in use is not removed: `useAnother` says why.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { IconMore } from "../../ui/icons.js";
import { MenuButton } from "../../ui/menus.js";
import { SettingRow } from "../../ui/setting_row.js";

type SavedRowProps = {
  name: string;
  where: string;
  isInUse: boolean;
  useAnother: string;
  error?: string | null;
  onUse: () => void;
  onEdit: () => void;
  onTest: () => void;
  onRemove: () => void;
  children?: Children;
};

export function SavedRow({ name, where, isInUse, useAnother, error, onUse, onEdit, onTest, onRemove, children }: SavedRowProps): JSX.Element {
  const items = [
    { id: "edit", label: t("edit…") },
    { id: "test", label: t("test") },
    { id: "remove", label: t("remove…"), danger: true, disabled: isInUse, desc: isInUse ? useAnother : undefined },
  ];
  const does: Record<string, () => void> = { edit: onEdit, test: onTest, remove: onRemove };
  return (
    <SettingRow label={name} hint={<span class="mono">{where}</span>} error={error}>
      {children}
      {isInUse ? <span class="chip info">{t("in use")}</span>
        : <button type="button" class="btn tonal small" onClick={onUse}>{t("use this")}</button>}
      <MenuButton icon={<IconMore size="md" />} label={t("more for {name}", { name })} title={t("edit, test, remove")}
        items={items} onPick={(id: string) => does[id]?.()} />
    </SettingRow>
  );
}
