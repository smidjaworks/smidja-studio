// The page's entry: which features are on, the shell's keys and knobs, where the address says
// the page starts, the remembered choices, theme and language, then the providers there is one
// of each and the App (app/app_shell.tsx). The shell's parts are app/*.

import { render } from "./vendor/preact.module.js";
import { applyRememberedTheme } from "./lib/hooks.js";
import { loadPrefs } from "./lib/prefs.js";
import { applyRememberedLanguage } from "./lib/language.js";
import { defineKeys } from "./lib/keymap.js";
import { loadKeymap } from "./lib/keymaps.js";
import { defineKnobs } from "./lib/knobs.js";
import { w } from "./lib/i18n.js";
import { FlagsProvider, loadFlags } from "./state/flags.js";
import { loadModelPrompts } from "./lib/model_prompts.js";
import { BannerProvider } from "./ui/banner.js";
import { ProgressProvider } from "./state/progress.js";
import { RefineProvider } from "./state/refine.js";
import { ComfyHealthProvider } from "./state/comfy.js";
import { ChecksProvider } from "./state/checks.js";
import { UpdatesProvider } from "./state/updates.js";
import { ServerHealthProvider } from "./state/server.js";
import { App } from "./app/app_shell.js";
import { readStart } from "./app/start.js";
import { startDesktopWindow } from "./lib/shell.js";
import { settleAddressGame } from "./lib/api.js";

// The game the page shows is the one its address names (/games/<id>/, ADR 0009); at `/` with a
// game open, the address takes that game's. Settled before anything of the game is read.
await settleAddressGame();

// The words the page builds what a model reads from (lib/model_prompts.ts), and which features
// are on (settings › features), before anything reads the places or the address: the router, the
// rail, the palette and the keys are drawn from the places turned on.
await Promise.all([loadFlags(), loadModelPrompts()]);

// The shell's keys (lib/keymap.ts), heard in every place: no place may reuse them.
defineKeys("shell", {
  palette: { keys: ["ctrl+k"], label: w("open the palette") },
  closeActivity: { keys: ["escape"], label: w("close history or jobs"), fixed: true, hint: false },
  help: { keys: ["f1"], label: w("help for this place") },
  jobsPage: { keys: ["shift+j"], label: w("the jobs page, or back from it") },
});
// The shell's knobs (lib/knobs.ts, settings › behaviour).
defineKnobs("shell", {
  hints: { default: true, label: w("key hints under the views"), hint: w("the strip at the foot of a grid or a canvas"), kind: "switch" },
});

// Inside the desktop window only: new-window links go to the browser, unsaved work is reported.
startDesktopWindow();

const start = readStart();

await loadPrefs();
loadKeymap();
applyRememberedTheme();
applyRememberedLanguage();

render(
  <FlagsProvider>
    <BannerProvider>
      <ServerHealthProvider>
        <ComfyHealthProvider>
          <ChecksProvider>
            <UpdatesProvider>
              <ProgressProvider>
                <RefineProvider>
                  <App start={start} />
                </RefineProvider>
              </ProgressProvider>
            </UpdatesProvider>
          </ChecksProvider>
        </ComfyHealthProvider>
      </ServerHealthProvider>
    </BannerProvider>
  </FlagsProvider>,
  document.getElementById("app") as HTMLElement, // index.html holds it
);
