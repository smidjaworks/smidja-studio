// The background colour renders ask for unless one is chosen where they are made (settings ›
// ComfyUI, `render_backdrop`), read off the settings the shell holds. The shell hands it in as it
// reads or changes them (`takeBackdropDefault`, app/settings_dialog.ts), so a place that renders
// follows a change at once.

import { createListeners } from "../lib/listeners.js";

// The server's own default (backdrops.py), until the settings are read.
const SHIPPED = "magenta";

let value = SHIPPED;
const changes = createListeners();

export function takeBackdropDefault(settings: Answer<"getSettings"> | null): void {
  value = settings?.render_backdrop || SHIPPED;
  changes.tell();
}

// The setting as it stands, drawn again when it changes.
export function useBackdropDefault(): string {
  changes.useChanges();
  return value;
}
