// Rules saved as a style of the game (the saved prompts drawer, the describe dialog). The styles are
// drawn in more than one place, so whoever shows them hears of one saved elsewhere.

import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { createListeners } from "../lib/listeners.js";
import { useBanner } from "../ui/banner.js";

const saves = createListeners();

// `hear()` after a style was saved; answers the way to stop hearing.
export const onStyleSaved = saves.add;

// Saves `rules` under `name` and says whether that replaced a style; answers whether it was saved.
export function useSaveStyle(): (name: string, rules: string) => Promise<boolean> {
  const showBanner = useBanner();
  return (name, rules) => api.promptLibrary.saveStyle(name, rules)
    .then((answer) => {
      showBanner.done(answer.replaced ? t("replaced the style “{name}”", { name: answer.style.name }) : t("saved the style “{name}”", { name: answer.style.name }));
      saves.tell();
      return true;
    })
    .catch((error) => { showBanner.error(error); return false; });
}
