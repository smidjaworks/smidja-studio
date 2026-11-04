// The server's settings as the shell holds them, and the settings dialog: open or not, on which
// tab. Anything may open it on a tab with the `open-settings` event (shared/show_menu.tsx).

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { setShowDefaults } from "../lib/show_parts.js";
import { OPEN_SETTINGS_EVENT } from "../shared/show_menu.js";

export type Settings = Answer<"getSettings">;

export function useSettingsDialog() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [isOpen, setOpen] = useState(false);
  const [tab, setTab] = useState<string | null>(null);
  const open = (onTab: string | null = null) => { setTab(onTab); setOpen(true); };

  useEffect(() => { api.settings.read().then(setSettings).catch(() => {}); }, []);
  // What tiles and the viewer show in each place by default (settings › gallery).
  // The settings carry the grids (tile_parts, viewer_sections) among their other fields.
  useEffect(() => { setShowDefaults(settings as Parameters<typeof setShowDefaults>[0]); }, [settings]);
  useEffect(() => {
    const handleOpen = (event: Event) => open((event as CustomEvent<string | null>).detail || null); // the event carries the tab
    window.addEventListener(OPEN_SETTINGS_EVENT, handleOpen);
    return () => window.removeEventListener(OPEN_SETTINGS_EVENT, handleOpen);
  }, []);

  return { settings, setSettings, isOpen, tab, open, close: () => setOpen(false), openAsIs: () => setOpen(true) };
}

export type SettingsDialog = ReturnType<typeof useSettingsDialog>;
