// The window's foot (desktop look canvas 2026-12-04, T5): the StatusBar with the place's line on
// its left (lib/place_status.ts, said by the place shown) and app/status_bar_items.ts's items on
// its right. An item that opens the status panel opens it over itself; pressed again, or Escape,
// closes it, and so does the item going (what it counted is done), since the panel hangs on it.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { usePlaceStatusLine } from "../lib/place_status.js";
import { nextId } from "../ui/anchored_list.js";
import { StatusBar } from "../ui/status_bar.js";
import type { StatusBarItem } from "../ui/status_bar.js";
import { useStatusBarItems } from "./status_bar_items.js";
import { StatusPanel } from "./status_panel.js";

type OpenPanel = { id: string; anchor: HTMLButtonElement };

export function ShellStatusBar(): JSX.Element {
  const line = usePlaceStatusLine();
  const shown = useStatusBarItems();
  const [panelId] = useState(() => nextId("status-pop"));
  const [open, setOpen] = useState<OpenPanel | null>(null);
  const isOpenShown = !!open && shown.some((each) => each.item.id === open.id);
  useEffect(() => { if (open && !isOpenShown) setOpen(null); }, [open, isOpenShown]);
  const handleItem = (item: StatusBarItem, button: HTMLButtonElement): void => {
    const entry = shown.find((each) => each.item.id === item.id)?.entry;
    if (!entry) return;
    if (entry.opens !== "status") { setOpen(null); entry.opens(); return; }
    setOpen(open?.id === item.id ? null : { id: item.id, anchor: button });
  };
  const items = shown.map(({ entry, item }) => (entry.opens === "status" ? { ...item, isOpen: open?.id === item.id } : item));
  return (
    <>
      <StatusBar line={line} items={items} onItem={handleItem} />
      {open && isOpenShown && <StatusPanel id={panelId} anchor={open.anchor} onClose={() => setOpen(null)} />}
    </>
  );
}
