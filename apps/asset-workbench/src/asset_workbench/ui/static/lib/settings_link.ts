// Opening settings at a section from anywhere on the page: the shell listens for the event and
// opens the settings dialog on the section named (app/settings_dialog.ts). A link of a menu or a mark that leads
// to settings (the show… menu's defaults, an experimental place's "settings › features →") says
// so through here, so no part has to be handed the shell's setter.

export const OPEN_SETTINGS_EVENT = "open-settings";

// Open settings at the section `tab` ("features", "gallery").
export function openSettings(tab: string): void {
  window.dispatchEvent(new CustomEvent(OPEN_SETTINGS_EVENT, { detail: tab }));
}
