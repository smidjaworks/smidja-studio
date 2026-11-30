// A save of the set and its caret (sets and characters canvas 2026-11-22, A1; TODO canvas
// 2026-11-24, 3A): the shared SplitButton (ui/menus.tsx). A save of the set is its next version,
// and the caret's menu says what that version does to the current one (save_choice.ts: *save as
// v<n+1>*, the default, or *replace v<n>*, and *remember for <set>*) and holds the rare other way,
// "save as a new set…", which asks a name (NewSetNaming in dialogs.tsx). Shared by the save foot,
// the background tab, the size tab and the normalise dialog; the caret is drawn with the MenuButton
// it is handed (the host's, in an island, on the edit page). The choice is read from the page's
// SaveChoiceProvider; without one (a host keeping no versions) only the new set.

import type { ComponentChildren, JSX } from "preact";
import { t } from "../../../lib/i18n.js";
import { SplitButton } from "../../../ui/menus.js";
import { useSaveChoiceHere } from "./save_choice.js";
import type { SaveChoice } from "./save_choice.js";
import type { MenuButtonType } from "./panel_anchors.js";

// The two ways a version is saved, the one chosen ticked.
function howItems(choice: SaveChoice): MenuItem[] {
  const { current, next } = choice;
  return [
    { id: "version", label: t("save as v{n}", { n: next }), desc: t("a new version on top; v{n} stays to go back to", { n: current }), on: choice.how === "version" },
    { id: "replace", label: t("replace v{n}", { n: current }),
      desc: t("the work goes into v{next} and v{n} is removed; kept if a sheet or a link uses it", { n: current, next }), on: choice.how === "replace" },
  ];
}

// *remember for <set>*: a tick row, so the list stays open.
function rememberItem(choice: SaveChoice): MenuItem {
  const desc = choice.how === "replace" ? t("the next save here replaces too, until you choose again")
    : t("the next save here makes a new version too, until you choose again");
  return { id: "remember", label: t("remember for {set}", { set: choice.set }), desc, check: true, on: choice.remember };
}

// The menu's rows: how a version is saved, a new set where the save offers one, and remembering.
export function saveMenuItems(choice: SaveChoice | null, newSet: boolean): MenuItem[] {
  const items: MenuItem[] = choice ? howItems(choice) : [];
  if (newSet) items.push(...(items.length ? ["divider" as const] : []), { id: "new-set", label: t("save as a new set…") });
  if (choice) items.push("divider", rememberItem(choice));
  return items;
}

// What picking a row does.
const pickOf = (choice: SaveChoice | null, onNewSet: (() => void) | null) => (id: string) => {
  if (id === "new-set" && onNewSet) onNewSet();
  else if (id === "remember" && choice) choice.toggleRemember();
  else if ((id === "version" || id === "replace") && choice) choice.choose(id);
};

// `label` says what the save makes, given the choice (*resize · save v3*, *resize · replace v2*);
// `MenuButton` null (or nothing to choose) leaves the filled button alone; `danger` makes it red (a
// removal saved as a version: *remove frame 2 · save v8*).
type SaveSplitButtonProps = {
  label: (choice: SaveChoice | null) => ComponentChildren; onClick: () => void; MenuButton: MenuButtonType | null;
  onNewSet?: (() => void) | null; disabled?: boolean; stacked?: boolean; title?: string; danger?: boolean;
};

export function SaveSplitButton({ label, onClick, MenuButton, onNewSet = null, disabled = false, stacked = false, title, danger = false }: SaveSplitButtonProps): JSX.Element {
  const choice = useSaveChoiceHere();
  const items = saveMenuItems(choice, !!onNewSet);
  const words = label(choice);
  if (!MenuButton || !items.length) {
    return <button type="button" class={"btn filled" + (danger ? " danger" : "") + (stacked ? " stacked" : "")} disabled={disabled} title={title} onClick={onClick}>{words}</button>;
  }
  return <SplitButton filled danger={danger} stacked={stacked} className="save-split" label={words} onClick={onClick} disabled={disabled} title={title}
    menuLabel={t("more save choices")} menuDisabled={disabled} items={items} onPick={pickOf(choice, onNewSet)} Menu={MenuButton} />;
}
