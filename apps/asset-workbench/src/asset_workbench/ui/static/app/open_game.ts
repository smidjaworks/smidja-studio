// Opening a game from a folder: in the desktop window the system's own folder window, with no
// dialog of the page's before it (dialogs canvas 2026-12-17); in a browser, the open dialog
// (stages/open.tsx). One question may follow: a Godot project whose .gitignore does not yet name
// what the workbench writes (GodotOpenDialog).

import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { inDesktopWindow } from "../lib/shell.js";
import { pickPath } from "../lib/shell_pick.js";
import { openingWhile } from "../lib/boot.js";
import { folderName } from "../lib/format.js";
import { openingText } from "../shared/game_names.js";
import type { ShellCore } from "./core.js";
import type { Studio } from "./projects.js";

// The door a game is opened by: from an idea (as a game), or on frames or a video.
export type Door = "idea" | "frames";
export type GodotAsk = { path: string; door: Door; godot: Answer<"readGodotFolder"> };
export type LandOn = (answer: Studio, id: string, name: string | null | undefined) => void;

// Where a game just opened lands: on the build steps by the frames door; else where it was left,
// or on its board, the first stage, when it was started by idea and has nothing made yet.
export function landOpened(core: ShellCore, landOn: LandOn, door: Door, answer: Studio, id: string): void {
  if (door === "frames") { landOn(answer, id, "pick"); return; }
  landOn(answer, id, null);
  const stages = answer.stages || {};
  if (!(stages.prompts?.count || stages.generate?.count || answer.build?.sets?.length)) core.place.setPlace("board");
}

// A folder the workbench has worked in opens as a game whichever door led to it.
const doorOf = (folder: Answer<"readGodotFolder"> | null, door: Door): Door => (folder?.worked ? "idea" : door);

async function openPicked(core: ShellCore, landOn: LandOn, asked: Door): Promise<void> {
  const path = await pickPath({ title: t("open a game") });
  if (!path) return;
  const godot = await api.projects.godotFolder(path).catch(() => null);
  const door = doorOf(godot, asked);
  if (godot?.project && godot.gitignore.length > 0) { core.asks.setGodotAsk({ path, door, godot }); return; }
  const [answer, id] = await openingWhile(openingText(folderName(path)), api.projects.openPath(path));
  landOpened(core, landOn, door, answer, id);
}

export function askForGame(core: ShellCore, landOn: LandOn, door: Door): void {
  if (!inDesktopWindow()) { core.asks.setOpenAsk(door); return; }
  openPicked(core, landOn, door).catch((error) => core.showBanner.error(error));
}
