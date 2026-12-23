// Showing a file where it is on disk, in the system's file manager. Only the desktop window offers it
// (lib/shell.ts, inDesktopWindow): a browser may be on another machine than the files.

import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import type { OpenTarget } from "./open_in.js";

export function useReveal(): (target: OpenTarget) => void {
  const showBanner = useBanner();
  return (target) => { api.editors.reveal(target).catch((error) => showBanner.error(error)); };
}
