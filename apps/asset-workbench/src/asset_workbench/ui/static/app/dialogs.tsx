// The dialogs the shell opens over any place: settings, open a folder, the ctrl+K palette, the
// open game's sources, where another game opens, and the "every pipeline" list a new generate tab starts from.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { useComfyHealth } from "../state/comfy.js";
import { GodotOpenDialog, OpenDialog } from "../stages/open.js";
import { PipelineDialog } from "../stages/pipeline_dialog.js";
import { SourcesDialog } from "../shared/games.js";
import { CommandPalette } from "../panels/command.js";
import { Settings } from "../panels/settings/settings.js";
import { landOpened } from "./open_game.js";
import { openGameIn } from "./game_switch.js";
import { GameWindowDialog } from "./game_window_dialog.js";
import type { Door } from "./open_game.js";
import type { Studio } from "./projects.js";
import type { Shell } from "./shell.js";

type ShellDialogsProps = { shell: Shell; gameLabel: string | undefined };

export function ShellDialogs({ shell, gameLabel }: ShellDialogsProps): JSX.Element {
  const { core, actions } = shell;
  const { asks, projects } = core;
  return (
    <>
      {shell.settingsDialog.isOpen && <SettingsDialog shell={shell} />}
      {asks.openAsk && <OpenProjectDialog shell={shell} intent={asks.openAsk} />}
      {asks.godotAsk && <GodotOpenDialog path={asks.godotAsk.path} godot={asks.godotAsk.godot} onClose={() => asks.setGodotAsk(null)}
        onOpened={(answer, id) => landOpened(core, actions.landOn, asks.godotAsk!.door, answer, id)} />}
      {asks.isPaletteOpen && <CommandPalette key={asks.paletteStart.count} start={asks.paletteStart.text} onClose={asks.closePalette} onOpen={actions.openHit} />}
      {asks.sourcesAsk && core.activeId &&
        <SourcesDialog game={gameLabel || t("this game")} adding={asks.sourcesAsk.adding}
          onChanged={projects.bump} onClose={() => asks.setSourcesAsk(null)} />}
      {asks.gameWindowAsk && <GameWindowDialog game={asks.gameWindowAsk} onClose={() => asks.setGameWindowAsk(null)}
        onPick={(where) => openGameIn(asks.gameWindowAsk!.id, where, actions.openHere)} />}
    </>
  );
}

// Settings over the place shown: its section follows the address and the address it.
function SettingsDialog({ shell }: { shell: Shell }): JSX.Element | null {
  const { settingsDialog, core } = shell;
  const { recheck: recheckComfy } = useComfyHealth();
  if (!settingsDialog.settings) return null;
  return (
    <Settings settings={settingsDialog.settings} section={settingsDialog.section} asked={settingsDialog.asked}
      onChanged={(saved) => { settingsDialog.setSettings(saved); recheckComfy(); }}
      onSection={settingsDialog.showSection} onClose={settingsDialog.close}
      onPalette={() => core.asks.setPaletteOpen(true)} />
  );
}

type OpenProjectDialogProps = { shell: Shell; intent: Door };

// The open dialog, by the door it was opened by ("idea" or "frames").
function OpenProjectDialog({ shell, intent }: OpenProjectDialogProps): JSX.Element {
  const { core, actions } = shell;
  const handleOpened = (answer: Studio, id: string) => {
    if (intent === "idea") landOpened(core, actions.landOn, "idea", answer, id);
    else actions.landOn(answer, id, null); // chosen as a game after all, by the footage door
  };
  return (
    <OpenDialog intent={intent} closed={core.projects.closed} onClose={() => core.asks.setOpenAsk(null)}
      onReopen={actions.reopen} onOpened={handleOpened}
      onOpenedForFrames={(answer: Studio, id: string) => actions.landOn(answer, id, "pick")} />
  );
}

type EveryPipelineDialogProps = { shell: Shell };

// Every pipeline, to start a new generate tab with one.
export function EveryPipelineDialog({ shell }: EveryPipelineDialogProps): JSX.Element {
  const tabs = shell.generateTabs;
  return (
    <PipelineDialog current={null} onClose={() => tabs.setEveryAsked(false)}
      onManage={() => { tabs.setEveryAsked(false); shell.actions.visitGame("pipelines"); }}
      onUse={(ref: string) => { tabs.setEveryAsked(false); tabs.add("blank", { pipeline: ref }); }} />
  );
}
