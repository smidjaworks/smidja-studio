// A frame set as the dialogs over it name it (removeset.tsx, renameset.tsx): the open game's when it
// names no `project` (its folder), else that game's (`game`, its id).

import * as api from "../lib/api.js";

export type SetRef = { name: string; project?: string | null; game?: string };
export type Footprint = Answer<"frameSetFootprint">;

// What was made of the set, and what uses it.
export const footprint = ({ name, project }: SetRef): Promise<Footprint> =>
  (project ? api.framesets.footprint(project, name) : api.build.footprint(name));
