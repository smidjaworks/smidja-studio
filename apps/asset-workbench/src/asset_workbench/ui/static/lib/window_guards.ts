// What WebView2 would do as a browser and an app must not, in the desktop window only
// (lib/shell.ts): its own right-click menu (back, reload, save as, print) shows only where text is
// edited or selected, as a native app's would; and a file dropped where no drop well takes it is
// refused, since WebView2 would open it in place of the page. Both listen last (bubbling on the
// document), so a component's own menu or drop well, which prevents the default, goes first.

import { dragsFiles } from "./hooks.js";
import { isTyping } from "./keys.js";

// Whether the browser's menu has a use here: cut, copy, paste on text.
const wantsTextMenu = (event: MouseEvent): boolean => isTyping(event) || (window.getSelection()?.toString() ?? "") !== "";

function hideBrowserMenu(event: MouseEvent): void {
  if (!event.defaultPrevented && !wantsTextMenu(event)) event.preventDefault();
}

// Over no drop well the pointer says "no"; a drop there does nothing.
function refuseStrayDrag(event: DragEvent): void {
  if (event.defaultPrevented || !dragsFiles(event)) return;
  event.preventDefault();
  if (event.type === "dragover" && event.dataTransfer) event.dataTransfer.dropEffect = "none";
}

export function guardWindow(): void {
  document.addEventListener("contextmenu", hideBrowserMenu);
  document.addEventListener("dragover", refuseStrayDrag);
  document.addEventListener("drop", refuseStrayDrag);
}
