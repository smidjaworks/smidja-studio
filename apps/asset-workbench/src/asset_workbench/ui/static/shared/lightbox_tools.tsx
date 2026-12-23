// The lightbox's head and foot (lightbox.tsx): the eye that picks which sections a place shows,
// the star, open in another program and the ⋯ menu; and at the foot, use and keep.

import type { JSX } from "preact";
import { IconExternal, IconEye } from "../ui/icons.js";
import { MenuButton } from "../ui/menus.js";
import { t } from "../lib/i18n.js";
import { ROWS, useShown } from "../lib/show_parts.js";
import { OpenIn } from "./open_in.js";
import { ItemMenu } from "./item_menu.js";
import type { ItemAction } from "./item_menu.js";
import type { OpenTarget } from "./open_in.js";
import { KeepButton } from "./marks.js";
import { StarButton } from "./star_button.js";
import { pickShown, shownItems } from "./show_menu.js";
import type { LightboxItem, MarkChange } from "./lightbox_details.js";

// One of the workbench's own actions in an item's ⋯ menu.
export type MenuAction = ItemAction;
// The image an editor opens.
export type EditorTarget = OpenTarget;

type ShowMenuProps = { shown: Set<string>; shownHere: ReturnType<typeof useShown>; without?: ReadonlyArray<string> };

// The eye in the head: which sections this place shows; `without` the ones it never has.
export function ShowSectionsMenu({ shown, shownHere, without = [] }: ShowMenuProps): JSX.Element {
  const rows = ROWS.viewer.filter(([id]) => !without.includes(id));
  return (
    <MenuButton className="show-menu" label={t("show sections")} title={t("show sections")}
      icon={<IconEye size="md" />} items={shownItems(rows, shown, shownHere)} onPick={(id) => pickShown(shownHere, id)} />
  );
}

type ToolsProps = {
  item: LightboxItem;
  menu: Children;
  onMark?: ((item: LightboxItem, change: MarkChange) => void) | null;
  editorOf?: ((item: LightboxItem) => EditorTarget | null) | null;
  alsoOf?: ((item: LightboxItem) => MenuAction[]) | null;
  onDelete?: ((item: LightboxItem) => void) | null;
};

// The ⋯ menu keeps open full file, the place's own lines (drop, restore) and remove: what the
// picture can become is the details tab's "change it · make from it" block, not repeated here
// (TODO canvas 2026-11-16 (2), VB).
export function LightboxTools({ item, menu, onMark, editorOf, alsoOf, onDelete }: ToolsProps): JSX.Element {
  const editor = editorOf && editorOf(item);
  return (
    <>
      {menu}
      {onMark && <StarButton inline on={!!item.starred} onClick={() => onMark(item, { starred: !item.starred })} />}
      {editor && <OpenIn key={item.id} target={editor} file={item.file} wide />}
      <ItemMenu items={[
        { id: "full", label: t("open full file"), icon: <IconExternal size="md" />, onPick: () => window.open(item.fullSrc || item.src, "_blank", "noopener") },
        ...(alsoOf ? alsoOf(item) : []),
      ]}
        onRemove={onDelete ? () => onDelete(item) : null} />
    </>
  );
}

type FootProps = {
  item: LightboxItem;
  useLabel: string;
  isKept: boolean;
  onUse?: ((item: LightboxItem) => void) | null;
  onKeep?: ((item: LightboxItem) => void) | null;
};

// Use (a picker's), and keep where there is no marks row to hold it.
export function LightboxFoot({ item, useLabel, isKept, onUse, onKeep }: FootProps): JSX.Element {
  return (
    <>
      <span class="grow"></span>
      {onUse && <button type="button" class="btn filled" onClick={() => onUse(item)}>{useLabel}</button>}
      {onKeep && <KeepButton isKept={isKept} onKeep={() => onKeep(item)} />}
    </>
  );
}
