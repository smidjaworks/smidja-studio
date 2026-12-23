// The system the server runs on, as far as the page has to know it: whether its paths differ by
// case, and what a program's file name ends in. Read once as the page starts (app.tsx waits for
// `loadSystem()`), and asked of nothing else: the browser may be on another system than the files.

import * as api from "./api.js";

type System = Answer<"getSystem">;

// Until the server has said, and should it not answer: paths are compared as they are written.
let here: System = { folds_case: false, program_endings: [] };
let loading: Promise<void> | null = null;

export function loadSystem(): Promise<void> {
  loading ??= api.system().then(
    (answer) => { here = answer; },
    () => { /* no answer: compared as written, any file offered as a program */ },
  );
  return loading;
}

// One spelling per folder, to compare by. Where case does not count (Windows) neither does which
// slash; elsewhere a backslash is a letter like another.
function folderKey(path: string | null | undefined): string {
  const said = String(path || "");
  return (here.folds_case ? said.replace(/\\/g, "/").toLowerCase() : said).replace(/\/+$/, "");
}

export const sameFolder = (one: string | null | undefined, other: string | null | undefined): boolean =>
  folderKey(one) === folderKey(other);

// Whether `path` is `folder` or in it.
export const isInFolder = (path: string, folder: string): boolean =>
  !!path && (sameFolder(path, folder) || folderKey(path).startsWith(folderKey(folder) + "/"));

// The endings the system's file window offers for a program; "*" is any file.
export const programFiles = (): string[] => (here.program_endings.length ? here.program_endings : ["*"]);
