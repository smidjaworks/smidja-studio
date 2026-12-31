// A game made elsewhere found at its new place (canvas "A game made elsewhere", A): the server
// moves the paths it kept under its old folder (POST /projects/relocate), the game opens, and one
// done toast says how many paths moved and what outside it is still not found here, with
// *sources →* (as a working toast has *jobs →*) to choose a footage folder again.

import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { inDesktopWindow, openGameWindow } from "../lib/shell.js";
import { openingWhile } from "../lib/boot.js";
import { openingText } from "../shared/game_names.js";
import { workingWhile } from "../ui/banner.js";
import type { ToastAction } from "../ui/banner.js";
import type { ShellCore } from "./core.js";
import type { LandOn } from "./open_game.js";
import type { Studio } from "./projects.js";

type Relocated = Answer<"relocateProject">;
type Opened = { moved: Relocated; answer: Studio | null };

// "hero opened from its new place: 214 paths moved under /home/me/games/hero · 1 footage folder not found".
function relocatedText(answer: Relocated): string {
  const moved = tn(answer.moved, "{n} path moved under {path}", "{n} paths moved under {path}", { path: answer.entry.path });
  const parts = [t("{name} opened from its new place: {moved}", { name: answer.entry.label, moved })];
  if (answer.sources_missing) parts.push(tn(answer.sources_missing, "{n} footage folder not found", "{n} footage folders not found"));
  if (answer.files_missing) parts.push(tn(answer.files_missing, "{n} library file not found", "{n} library files not found"));
  if (answer.checked === "looks") parts.push(t("it kept no id, so it was known by its folder"));
  return parts.join(" · ");
}

// `relocate(id, name, folder)`: the listed game `id` read from `folder`, opened, and said. A
// refusal rejects, for the caller to say where it was asked (its dialog, or a toast). In the
// desktop the games window opens it in a window of its own (ADR 0009), as a card does; there its
// footage sources are that window's, so the toast has no *sources →*.
export function relocater(core: ShellCore, landOn: LandOn) {
  return (id: string, name: string, folder: string): Promise<void> => {
    const inWindow = inDesktopWindow();
    const work = api.projects.relocate(id, folder).then((moved): Promise<Opened> | Opened =>
      (inWindow ? { moved, answer: null } : api.projects.open(id).then((answer) => ({ moved, answer }))));
    const words = openingText(name);
    const say = () => core.showBanner.working(words);
    return (inWindow ? workingWhile(core.showBanner, words, work) : openingWhile(words, work, say)).then(({ moved, answer }) => {
      if (answer) landOn(answer, id, null);
      else openGameWindow(id);
      const sources: ToastAction | null = moved.sources_missing && !inWindow
        ? { label: t("sources →"), onClick: () => core.asks.setSourcesAsk({ adding: false }) }
        : null;
      // What is still not found asks for something, so that toast stays until it is closed.
      core.showBanner.done(relocatedText(moved), { link: sources, sticky: !!sources });
    });
  };
}
