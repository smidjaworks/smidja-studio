// The games the shell knows: the saved list (its tabs), the ones closed from their tab, the open
// one's state and its activity events, read again whenever `version` is bumped after a save (and
// the events when the history rail opens, `rereadEvents`).

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { NO_EVENTS, useEvents } from "../shared/use_events.js";
import { rememberGames } from "../shared/game_names.js";
import { rememberGame } from "../shared/godot_model.js";

export type ProjectEntry = api.ShownProject;
export type ClosedProject = Answer<"listClosedProjects">["entries"][number];
export type Studio = Answer<"getProjectState">;

export function useProjects() {
  const [entries, setEntries] = useState<ProjectEntry[]>([]);
  const [hasEntries, setHasEntries] = useState(false);
  const [closed, setClosed] = useState<ClosedProject[]>([]);
  const [studio, setStudio] = useState<Studio | null>(null);
  // Whether a project is open: null until the server has said.
  const [hasFolder, setHasFolder] = useState<boolean | null>(null);
  // Bumped after a save, so state (the step ticks) and the tabs re-fetch.
  const [version, setVersion] = useState(0);
  // Bumped when the history rail opens, so it shows what happened meanwhile (a tool's save, a job).
  const [eventsAsked, setEventsAsked] = useState(0);
  const refresh = () =>
    api.projects.list().then((answer) => { rememberGames(answer.entries); setEntries(answer.entries); setHasEntries(true); }).catch(() => setHasEntries(true));
  useProjectReads({ version, entryCount: entries.length, refresh, setClosed, setStudio, setHasFolder });
  // The activity log tells which build steps have been saved for the open frame set.
  const events = useEvents(!!studio, [version, eventsAsked, studio && studio.folder]);
  // Where a Godot game's exports start (shared/godot_model.ts), known before a dialog opens.
  useEffect(() => { rememberGame(studio); }, [studio]);
  return {
    entries, setEntries, hasEntries, closed, studio, hasFolder, events: studio ? events : NO_EVENTS, version, refresh,
    bump: () => setVersion((count) => count + 1),
    rereadEvents: () => setEventsAsked((count) => count + 1),
    // The open project is this one now (opened, or added without leaving the place shown).
    take: (answer: Studio) => { setStudio(answer); setHasFolder(true); },
  };
}

export type Projects = ReturnType<typeof useProjects>;

type ProjectReads = {
  version: number;
  entryCount: number;
  refresh: () => void;
  setClosed: (closed: ClosedProject[]) => void;
  setStudio: (studio: Studio | null) => void;
  setHasFolder: (hasFolder: boolean) => void;
};

// What is read again after a save: the list, the closed ones and the open project.
function useProjectReads({ version, entryCount, refresh, setClosed, setStudio, setHasFolder }: ProjectReads): void {
  useEffect(() => { refresh(); }, [version]);
  useEffect(() => {
    api.projects.closed().then((answer) => setClosed(answer.entries)).catch(() => setClosed([]));
  }, [version, entryCount]);
  useEffect(() => {
    // The games page (`/`) names no game: there is no studio to read (ADR 0009).
    const read = api.addressGame() === null ? Promise.reject(new Error("no game")) : api.state();
    read
      .then((answer) => { setStudio(answer); setHasFolder(true); })
      .catch(() => { setStudio(null); setHasFolder(false); });
  }, [version]);
}
