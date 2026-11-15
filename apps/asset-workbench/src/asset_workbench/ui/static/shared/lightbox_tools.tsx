// The lightbox's head and foot (lightbox.tsx): the eye that picks which sections a place shows,
// the star, open in another program and the ⋯ menu; and at the foot, use and keep.

import type { JSX } from "preact";
import { IconExternal, IconEye, IconStar } from "../ui/icons.js";
import { MenuButton } from "../ui/menus.js";
import { t, tw } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import { ROWS, useShown } from "../lib/show_parts.js";
import { OpenIn } from "./open_in.js";
import { ItemMenu } from "./item_menu.js";
import type { ItemAction } from "./item_menu.js";
import type { OpenTarget } from "./open_in.js";
import { KeepButton } from "./lightbox_details.js";
import type { LightboxItem, MarkChange } from "./lightbox_details.js";
import { makeActions } from "./make_list.js";
import type { MakeOffer } from "./make_block.js";

// One of the workbench's own actions in an item's ⋯ menu.
export type MenuAction = ItemAction;
// The image an editor opens.
export type EditorTarget = OpenTarget;

type ShowMenuProps = { shown: Set<string>; shownHere: ReturnType<typeof useShown> };

// The eye in the head: which sections this place shows.
export function ShowSectionsMenu({ shown, shownHere }: ShowMenuProps): JSX.Element {
  const rows: MenuItem[] = ROWS.viewer.map(([id, name]) => ({ id, label: tw(name), check: true, on: shown.has(id) }));
  return (
    <MenuButton className="show-menu" label={t("show sections")} title={t("show sections")}
      icon={<IconEye size="md" />}
      items={[...rows, "divider", { id: "reset", label: t("reset to defaults"), disabled: !shownHere.own }]}
      onPick={(id) => (id === "reset" ? shownHere.reset() : shownHere.toggle(id))} />
  );
}

type ToolsProps = {
  item: LightboxItem;
  menu: Children;
  onMark?: ((item: LightboxItem, change: MarkChange) => void) | null;
  editorOf?: ((item: LightboxItem) => EditorTarget | null) | null;
  alsoOf?: ((item: LightboxItem) => MenuAction[]) | null;
  onDelete?: ((item: LightboxItem) => void) | null;
  // What the item can become (the make list), and how the viewer closes before one starts.
  make?: MakeOffer | null;
  onClose?: (() => void) | null;
};

// The make list as the menu's actions; the viewer closes first, so the dialog is not under it.
function useMakeActions(make: MakeOffer | null, onClose: (() => void) | null): MenuAction[] {
  const showBanner = useBanner();
  if (!make) return [];
  return makeActions(make.subjects, make.context || {}, (error) => showBanner.error(error as Error))
    .map((action) => ({ ...action, onPick: () => { if (onClose) onClose(); action.onPick(); } }));
}

export function LightboxTools({ item, menu, onMark, editorOf, alsoOf, onDelete, make = null, onClose = null }: ToolsProps): JSX.Element {
  const editor = editorOf && editorOf(item);
  const makes = useMakeActions(make, onClose);
  return (
    <>
      {menu}
      {onMark && <button type="button" class={"icon-btn" + (item.starred ? " on" : "")} aria-pressed={!!item.starred}
        aria-label={item.starred ? "starred" : "star"} title={item.starred ? "starred (s)" : "star (s)"}
        onClick={() => onMark(item, { starred: !item.starred })}><IconStar size="md" filled={!!item.starred} /></button>}
      {editor && <OpenIn key={item.id} target={editor} file={item.file} wide />}
      <ItemMenu items={[
        { id: "full", label: t("open full file"), icon: <IconExternal size="md" />, onPick: () => window.open(item.fullSrc || item.src, "_blank", "noopener") },
        ...makes,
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
      {onUse && <button class="btn filled" onClick={() => onUse(item)}>{useLabel}</button>}
      {onKeep && <KeepButton isKept={isKept} onKeep={() => onKeep(item)} />}
    </>
  );
}
