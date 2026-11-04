// The open projects as tabs spanning the window under the title bar (as an editor's file tabs
// do), in every place; the open one's tab carries its menu, and "+ open" opens a folder or brings
// back a project closed from its tab.

import type { JSX } from "preact";
import { folderName } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import { MenuButton } from "../ui/menus.js";
import { IconChevronDown, IconPlus, IconX } from "../ui/icons.js";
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
  return (
    <div class="tabs-bar">
      <div class="tabs">
        {tabs.map((tab) => <ProjectTabItem key={tab.id} tab={tab} isOn={tab.id === core.activeId}
          onSelect={() => actions.selectTab(tab.id)} onRemove={() => actions.removeEntry(tab.id)}
          onSources={() => core.asks.setSourcesAsk({ adding: false })} />)}
        <OpenMenu core={core} actions={actions} />
      </div>
    </div>
  );
}

type ProjectTabItemProps = { tab: ProjectTab; isOn: boolean; onSelect: () => void; onRemove: () => void; onSources: () => void };

function ProjectTabItem({ tab, isOn, onSelect, onRemove, onSources }: ProjectTabItemProps): JSX.Element {
  return (
    <span class={"tab" + (isOn ? " on" : "")} title={tab.path || tab.label} onClick={onSelect}>
      <span class="dot"></span>
      <span class="label">{tab.label}</span>
      {isOn && <span class="tab-menu" onClick={(event) => event.stopPropagation()}>
        <MenuButton title={t("this game: its sources")} label={t("this game")} icon={<IconChevronDown size="sm" />}
          items={[{ id: "sources", label: t("sources…"), desc: t("its folder and the footage it reads") }]}
          onPick={(id) => id === "sources" && onSources()} /></span>}
      <button class="close" title={t("close")}
        onClick={(event) => { event.stopPropagation(); onRemove(); }}>
        <IconX size="sm" />
      </button>
    </span>
  );
}

type OpenMenuProps = { core: ShellCore; actions: ShellActions };

// "+ open": a folder, frames or a video, or a project closed from its tab.
function OpenMenu({ core, actions }: OpenMenuProps): JSX.Element {
  const { closed } = core.projects;
  const items: MenuItem[] = [
    { id: "open", label: t("open a folder…"), desc: t("a folder becomes a project, or opens as one") },
    { id: "frames", label: t("start from frames or video…"), desc: t("skip the make steps") },
    ...(closed.length ? ["divider" as const] : []),
    ...closed.map((entry) => ({ id: "closed:" + entry.path, label: entry.label, desc: entry.path })),
  ];
  const handlePick = (id: string) => {
    if (id === "open" || id === "frames") actions.addProject(id === "frames" ? "frames" : "idea");
    else {
      const entry = closed.find((one) => "closed:" + one.path === id);
      if (entry) actions.reopen(entry);
    }
  };
  return (
    <MenuButton className="tab-open" title={t("open a project")}
      label={<><IconPlus size="md" /> {t("open")} <IconChevronDown size="sm" /></>}
      items={items} onPick={handlePick} />
  );
}
