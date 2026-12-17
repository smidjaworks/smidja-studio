// The open projects as tabs spanning the window under the title bar (as an editor's file tabs
// do), in every place; the open one's tab carries its menu ("rename…", "sources…"), and "+ open"
// opens a folder or brings back a project closed from its tab.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { folderName } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { MenuButton } from "../ui/menus.js";
import { IconChevronDown, IconPlus, IconX } from "../ui/icons.js";
import { NameDialog } from "../shared/name_dialog.js";
import { CLI_ID } from "./steps.js";
import type { ShellCore } from "./core.js";
import type { ShellActions } from "./navigation.js";

export type ProjectTab = { id: string; label: string; path: string };

// A drive-root project has no folder name, so fall back to its path like the
// CLI tab does -- the label should never render blank.
export function tabsOf(core: ShellCore): ProjectTab[] {
  const { entries, hasFolder, studio } = core.projects;
  const tabs = entries.map((entry) => ({ id: entry.id, label: entry.label || folderName(entry.path), path: entry.path }));
  if (hasFolder === true && core.listedActive === null && studio) {
    tabs.unshift({ id: CLI_ID, label: folderName(studio.folder), path: studio.folder });
  }
  return tabs;
}

// The open game's name, as its tab shows it.
export const gameLabelOf = (tabs: ReadonlyArray<ProjectTab>, activeId: string | null): string | undefined =>
  tabs.find((tab) => tab.id === activeId)?.label;

type ProjectTabsProps = { core: ShellCore; actions: ShellActions; tabs: ReadonlyArray<ProjectTab> };

export function ProjectTabs({ core, actions, tabs }: ProjectTabsProps): JSX.Element {
  // The tab a new name is asked for (canvas 2026-11-16, row N): the game's name, not its folder.
  const [renaming, setRenaming] = useState<ProjectTab | null>(null);
  return (
    <div class="tabs-bar">
      <div class="tabs">
        {tabs.map((tab) => <ProjectTabItem key={tab.id} tab={tab} isOn={tab.id === core.activeId}
          onSelect={() => actions.selectTab(tab.id)} onRemove={() => actions.removeEntry(tab.id)}
          onRename={tab.id === CLI_ID ? null : () => setRenaming(tab)}
          onSources={() => core.asks.setSourcesAsk({ adding: false })} />)}
        <OpenMenu core={core} actions={actions} />
      </div>
      {renaming && <RenameGame tab={renaming} onDone={core.projects.refresh} onClose={() => setRenaming(null)} />}
    </div>
  );
}

type RenameGameProps = { tab: ProjectTab; onDone: () => void; onClose: () => void };

// "rename…": the name on the game's tab and in every list; its folder stays as it is.
function RenameGame({ tab, onDone, onClose }: RenameGameProps): JSX.Element {
  const showBanner = useBanner();
  const rename = (label: string) => api.projects.rename(tab.id, label).then((entry) => {
    showBanner.done(t("the game is called {name} now; its folder stays", { name: entry.label }));
    onDone();
  });
  return <NameDialog title={t("rename {game}", { game: tab.label })} label={t("game name")} max={80} value={tab.label}
    yes={t("rename")} onYes={rename} onClose={onClose} />;
}

type ProjectTabItemProps = {
  tab: ProjectTab; isOn: boolean; onSelect: () => void; onRemove: () => void; onSources: () => void;
  // None for a folder opened from the command line: it is on no list, so it has no name to change.
  onRename: (() => void) | null;
};

// The open tab's "this game ▾": its name first, then its sources.
const gameMenu = (isNamed: boolean): MenuItem[] => [
  ...(isNamed ? [{ id: "rename", label: t("rename…"), desc: t("the name on its tab and in lists; the folder stays") }] : []),
  { id: "sources", label: t("sources…"), desc: t("its folder and the footage it reads") },
];

function ProjectTabItem({ tab, isOn, onSelect, onRemove, onSources, onRename }: ProjectTabItemProps): JSX.Element {
  return (
    <span class={"tab" + (isOn ? " on" : "")} title={tab.path || tab.label} onClick={onSelect}>
      <span class="dot"></span>
      <span class="label">{tab.label}</span>
      {isOn && <span class="tab-menu" onClick={(event) => event.stopPropagation()}>
        <MenuButton title={t("this game: its name and sources")} label={t("this game")} icon={<IconChevronDown size="sm" />}
          items={gameMenu(onRename !== null)}
          onPick={(id) => (id === "sources" ? onSources() : id === "rename" && onRename && onRename())} /></span>}
      <button class="close" title={t("close")}
        onClick={(event) => { event.stopPropagation(); onRemove(); }}>
        <IconX size="sm" />
      </button>
    </span>
  );
}

type OpenMenuProps = { core: ShellCore; actions: ShellActions };

// "+ open": a folder, frames or a video, or a game closed from its tab.
function OpenMenu({ core, actions }: OpenMenuProps): JSX.Element {
  const { closed } = core.projects;
  const items: MenuItem[] = [
    { id: "open", label: t("open a folder…"), desc: t("a folder becomes a game, or opens as one") },
    { id: "frames", label: t("start from frames or video…"), desc: t("skip the make steps") },
    ...(closed.length ? ["divider" as const] : []),
    ...closed.map((entry) => ({ id: "closed:" + entry.path, label: entry.label, desc: entry.path, group: t("closed games") })),
  ];
  const handlePick = (id: string) => {
    if (id === "open" || id === "frames") actions.addProject(id === "frames" ? "frames" : "idea");
    else {
      const entry = closed.find((one) => "closed:" + one.path === id);
      if (entry) actions.reopen(entry);
    }
  };
  return (
    <MenuButton className="tab-open" title={t("open a game")}
      label={<><IconPlus size="md" /> {t("open")} <IconChevronDown size="sm" /></>}
      items={items} onPick={handlePick} />
  );
}
