// The games the shell knows: the saved list (its tabs), the ones closed from their tab, the open
// one's state and its activity events, read again whenever `version` is bumped after a save. The
// shared catalog of before, still to be split into games, is asked about once a session.

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";

export type ProjectEntry = Answer<"listProjects">["entries"][number];
export type ClosedProject = Answer<"listClosedProjects">["entries"][number];
export type Studio = Answer<"getProjectState">;
export type ActivityEvent = Answer<"listEvents">["events"][number];

export function useProjects() {
  const [entries, setEntries] = useState<ProjectEntry[]>([]);
  const [hasEntries, setHasEntries] = useState(false);
  const [closed, setClosed] = useState<ClosedProject[]>([]);
  const [studio, setStudio] = useState<Studio | null>(null);
  // Whether a project is open: null until the server has said.
  const [hasFolder, setHasFolder] = useState<boolean | null>(null);
  const [events, setEvents] = useState<ActivityEvent[]>([]);
  // Bumped after a save, so state (the step ticks) and the tabs re-fetch.
  const [version, setVersion] = useState(0);
  const [merge, setMerge] = useState<Answer<"proposeGameMerge"> | null>(null);
  const refresh = () =>
    api.projects.list().then((answer) => { setEntries(answer.entries); setHasEntries(true); }).catch(() => setHasEntries(true));
  useProjectReads({ version, studio, entryCount: entries.length, refresh, setMerge, setClosed, setStudio, setHasFolder, setEvents });
  return {
    entries, setEntries, hasEntries, closed, studio, setStudio, hasFolder, setHasFolder, events, version, merge, setMerge, refresh,
    bump: () => setVersion((count) => count + 1),
    // The open project is this one now (opened, or added without leaving the place shown).
    take: (answer: Studio) => { setStudio(answer); setHasFolder(true); },
  };
}

export type Projects = ReturnType<typeof useProjects>;

type ProjectReads = {
  version: number;
  studio: Studio | null;
  entryCount: number;
  refresh: () => void;
  setMerge: (proposal: Answer<"proposeGameMerge">) => void;
  setClosed: (closed: ClosedProject[]) => void;
  setStudio: (studio: Studio | null) => void;
  setHasFolder: (hasFolder: boolean) => void;
  setEvents: (events: ActivityEvent[]) => void;
};

// What is read again after a save: the list, the closed ones, the open project and its events.
function useProjectReads({ version, studio, entryCount, refresh, setMerge, setClosed, setStudio, setHasFolder, setEvents }: ProjectReads): void {
  useEffect(() => { api.games.proposal().then((proposal) => proposal.needed && setMerge(proposal)).catch(() => {}); }, []);
  useEffect(() => { refresh(); }, [version]);
  useEffect(() => {
    api.projects.closed().then((answer) => setClosed(answer.entries)).catch(() => setClosed([]));
  }, [version, entryCount]);
  useEffect(() => {
    api.state()
      .then((answer) => { setStudio(answer); setHasFolder(true); })
      .catch(() => { setStudio(null); setHasFolder(false); });
  }, [version]);
  // The activity log tells which build steps have been saved for the open frame set.
  useEffect(() => {
    if (!studio) { setEvents([]); return; }
    api.events().then((answer) => setEvents(answer.events)).catch(() => setEvents([]));
  }, [version, studio && studio.folder]);
}
