// What removing an animation from the sheet takes with it and leaves without it, for the question
// asked first (the host's RemoveDialog, build.tsx): the flips of it go too; the catalog slots that
// are this animation of the set's sheet, and the set's scene when it rides it, stay and lose it.

import * as app from "../../../lib/api.js";
import { slotsNaming } from "../../../shared/assign_model.js";
import * as api from "../api.js";
import type { RemoveAsk } from "../api.js";
import type { SheetAnimation } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";

// The catalog slots naming `name` on a sheet saved from the open set, as "Fox › walk left".
async function slotsOf(name: string): Promise<string[]> {
  const [built, library, catalog] = await Promise.all([app.build.state(), app.library.list(), app.catalog.read()]);
  const sheets = library.entries.filter((entry) => entry.kind === "sheet" && (entry.provenance || {}).set === built.active);
  return [...new Set(sheets.flatMap((sheet) => slotsNaming(catalog, sheet.id, name)))];
}

// Whether the open set's scene has layers riding `name`.
async function sceneRides(name: string): Promise<boolean> {
  const scene = await api.compose.state();
  return scene.base.animation === name && scene.document.layers.length > 0;
}

// Who names the animation. A read that fails names nobody: the remove is still the person's to make.
async function usersOf(name: string): Promise<string[]> {
  const [slots, rides] = await Promise.all([slotsOf(name).catch(() => []), sceneRides(name).catch(() => false)]);
  return [...slots.map((slot) => t("catalog slot {slot}", { slot })), ...(rides ? [t("this set's scene, whose layers ride it")] : [])];
}

// `stays` says what is not touched; a flip says its own.
function removeAsk(name: string, animations: SheetAnimation[], stays = t("The frames themselves stay on the sheet.")): RemoveAsk {
  const flips = animations.filter((animation) => animation.flip_of === name).length;
  return {
    goes: flips ? [[t("flips of it"), flips]] : undefined,
    used: () => usersOf(name),
    usedLead: t("These name it. They stay, and are left without it:"),
    stays,
  };
}

// The question asked before `name` is taken off the sheet; whether the person said yes.
export const askRemove = (name: string, animations: SheetAnimation[], stays?: string) =>
  api.askFirst({ title: t("remove “{name}” from the sheet?", { name }), action: t("remove “{name}”", { name }), danger: true,
    remove: removeAsk(name, animations, stays) });
