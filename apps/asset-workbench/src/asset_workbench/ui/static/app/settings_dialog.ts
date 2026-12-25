// The server's settings as the shell holds them, and the settings dialog: shown or not, on which
// section. The dialog is over whichever place is shown and has an address
// (#/settings/<section>, app/route_sync.ts writes and follows it), so it is the same with a game
// open or none. Anything may open it on a section with the `open-settings` event
// (lib/settings_link.ts).

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { SETTINGS_PLACE } from "../lib/route.js";
import { setShowDefaults } from "../lib/show_parts.js";
import { takeBackdropDefault } from "../state/backdrop_default.js";
import { takeModelSettings } from "../state/llm.js";
import { takeSavedServices } from "../state/saved_services.js";
import { useBanner } from "../ui/banner.js";
import { onCheckAnswered } from "../state/checks.js";
import { OPEN_SETTINGS_EVENT } from "../lib/settings_link.js";
import type { Start } from "./start.js";

export type Settings = Answer<"getSettings">;

// How long a step back in the history may take before the dialog is closed without it.
const BACK_MS = 500;

// Shown on a section (null: the one last shown), or not shown. `asked` counts the times a section
// was asked for from outside the dialog, which then goes to it.
type Shown = { section: string | null; asked: number } | null;

// The step back is still to come, and steps back one entry whenever it does: route_sync writes the
// place over settings' entry rather than after it, or the step would land on settings and open it.
const giveUpWaiting = (): void => history.replaceState({ leavingSettings: true }, "");

// Whether the dialog is shown, and closing it. `close` goes back to the address settings was
// opened from, when the dialog wrote its own history entry (route_sync marks it); a link straight
// to settings has none, so only the dialog goes. `closeNow` is the dialog gone at once, for whoever
// already moved the address (the browser's Back, a place opened from the palette).
function useShown(start: Start) {
  const [shown, setShown] = useState<Shown>(() => (start.route?.place === SETTINGS_PLACE ? { section: start.route.tab, asked: 0 } : null));
  const leaving = useRef(false);
  const closeNow = (): void => { leaving.current = false; setShown(null); };
  const close = (): void => {
    if (leaving.current) return;
    if (!history.state?.settings) { closeNow(); return; }
    leaving.current = true;
    history.back();
    setTimeout(() => { if (leaving.current) { giveUpWaiting(); closeNow(); } }, BACK_MS);
  };
  // Asked for no section while it is open, it stays where it is.
  const open = (section: string | null = null): void => setShown((now) => (now && section === null ? now : { section, asked: (now?.asked ?? 0) + 1 }));
  // The section the dialog shows now, as the dialog says it: the address follows.
  const showSection = (section: string): void => setShown((now) => (now && now.section !== section ? { ...now, section } : now));
  return { isOpen: shown !== null, section: shown?.section ?? null, asked: shown?.asked ?? 0, open, close, closeNow, showSection };
}

export function useSettingsDialog(start: Start) {
  const showBanner = useBanner();
  const [settings, setSettings] = useState<Settings | null>(null);
  const shown = useShown(start);
  const { open } = shown;
  // The one copy of the settings the page holds, read again here; what follows it (the defaults,
  // the model's state) follows `settings`. A reread that fails keeps the copy held.
  const reread = (): Promise<void> => api.settings.read().then(setSettings);

  // The first read failing leaves settings unread: said, not swallowed.
  useEffect(() => { reread().catch(showBanner.error); }, []);
  // What tiles and the viewer show in each place by default (settings › gallery).
  // The settings carry the grids (tile_parts, viewer_sections) among their other fields.
  useEffect(() => { setShowDefaults(settings as Parameters<typeof setShowDefaults>[0]); }, [settings]);
  // Whether a model is ready, for every action that asks one (state/llm.tsx): from the settings as
  // held here, read again when the dialog closes (a test there is remembered by the server only).
  useEffect(() => { takeModelSettings(settings); }, [settings]);
  // The background colour renders ask for by default (state/backdrop_default.ts).
  useEffect(() => { takeBackdropDefault(settings); }, [settings]);
  // The saved hosts and connections, for the status bar's panel to switch between (state/saved_services.ts).
  useEffect(() => { takeSavedServices(settings, setSettings); }, [settings]);
  const wasOpen = useRef(false);
  // A reread that fails keeps the settings held; the next one (opening settings) reads them again.
  useEffect(() => { if (wasOpen.current && !shown.isOpen) reread().catch(() => {}); wasOpen.current = shown.isOpen; }, [shown.isOpen]);
  // A check keeps what it found as a test does (llm_tested, search_tested): read them again, so a
  // model that stopped answering is said where it is asked, and is ready again once it answers.
  useEffect(() => onCheckAnswered((check) => {
    if (check.kind !== "comfy") reread().catch(() => {});
  }), []);
  useEffect(() => {
    const handleOpen = (event: Event) => open((event as CustomEvent<string | null>).detail || null); // the event carries the section
    window.addEventListener(OPEN_SETTINGS_EVENT, handleOpen);
    return () => window.removeEventListener(OPEN_SETTINGS_EVENT, handleOpen);
  }, []);

  return { settings, setSettings, ...shown };
}

export type SettingsDialogState = ReturnType<typeof useSettingsDialog>;
