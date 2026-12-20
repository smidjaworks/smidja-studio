// The wire: how the page talks (JSON in, JSON out, a ServerError carrying the
// server's Error on a no), and every route the server answers, named by the
// surface it belongs to so no stage spells a path of its own. Each route says what it answers
// as `Answer<"operationId">` (types/wire.d.ts), so a caller's `.then` is typed.

import { changing, heardStageRevision, readStarted, readStateWith } from "./looks.js";

// A progress id the server reports a long request's steps under (useProgress); none for a quiet one.
export type ProgressId = string | null | undefined;
type RequestHeaders = Record<string, string>;
export type QueryValue = string | number | boolean | null | undefined;

// A no from the server: `message` is its English sentence, `code` what went wrong
// as a stable word, `params` the values the sentence is built from, `errors` the
// problems behind it (each bad field of a refused body). docs/spec/errors.md.
export class ServerError extends Error {
  status: number;
  code: string;
  params: Record<string, unknown>;
  errors: Schema<"SubError">[];

  constructor(status: number, body: Partial<Schema<"Error">>) {
    super(body.message || `HTTP ${status}`);
    this.name = "ServerError";
    this.status = status;
    this.code = body.code || "unknown";
    this.params = body.params || {};
    this.errors = body.errors || [];
  }
}

export async function failure(response: Response): Promise<ServerError> {
  const data: Partial<Schema<"Error">> = await response.json().catch(() => ({}));
  return new ServerError(response.status, { ...data, message: data.message || response.statusText });
}

// What a call answers is the route's to say: its `Promise<Answer<…>>` names the type these return.
export async function getJson<T>(url: string, headers?: RequestHeaders): Promise<T> {
  const response = await fetch(addressOf(url), headers ? { headers } : undefined);
  if (!response.ok) throw await failure(response);
  return response.json();
}

// ---- the game this page shows: its address (ADR 0009) ---------------------
// The page is served at /games/<id>/ and every game route it asks for goes under that prefix, so
// two windows on two games each read and write their own. The routes that belong to no game stay
// unprefixed: the same list as the server's (web/game_scope.py NO_GAME; a test holds them equal).
const NO_GAME = [
  "/health", "/busy", "/quit", "/projects", "/settings", "/features", "/providers", "/connections",
  "/checks", "/audit", "/guide", "/static",
];
const GAME_PREFIX = "/games/";
const belongsToNoGame = (path: string): boolean =>
  NO_GAME.some((route) => path === route || path.startsWith(route + "/") || path.startsWith(route + "."));

// The game the page's address names, or null at `/` (no game named: the server answers for the
// one it opened last while the migration runs).
export function addressGame(): string | null {
  if (!location.pathname.startsWith(GAME_PREFIX)) return null;
  const id = location.pathname.slice(GAME_PREFIX.length).split("/")[0];
  return id ? decodeURIComponent(id) : null;
}

// The page's own address for a game, or `/` for none.
export const gameAddress = (id: string | null): string => (id ? `${GAME_PREFIX}${encodeURIComponent(id)}/` : "/");

// Where a route is asked for: a game route under the game's prefix, anything else as it is (a
// route of no game, an address already prefixed, a blob: or an absolute one).
export function addressOf(route: string): string {
  const game = addressGame();
  if (!game || !route.startsWith("/") || route.startsWith("//") || route.startsWith(GAME_PREFIX)) return route;
  if (belongsToNoGame(route.split(/[?#]/, 1)[0])) return route;
  return gameAddress(game).slice(0, -1) + route;
}

const shownGameListeners = new Set<() => void>();
// `listener()` when the page's address names another game (one opened here): a live stream reopens
// under the new prefix.
export function onShownGame(listener: () => void): () => void {
  shownGameListeners.add(listener);
  return () => { shownGameListeners.delete(listener); };
}
let addressSeen = addressGame();
// The page shows `id` from now on: its address says so, the place and the hash kept.
function showGame(id: string | null): void {
  const path = gameAddress(id);
  addressSeen = id;
  if (location.pathname === path) return;
  history.replaceState(history.state, "", path + location.search + location.hash);
  for (const listener of [...shownGameListeners]) listener();
}
// Back or forward to an address of another game than the one shown: the page loads it whole.
addEventListener("popstate", () => { if (addressGame() !== addressSeen) location.reload(); });

// Before anything is read: the address and the server agree on the game. An address naming a game
// opens it on the server (the MCP relay and the addresses the server writes still follow the one
// opened last, until step 4); `/` with a game open takes that game's address.
export async function settleAddressGame(): Promise<void> {
  const listed = await getJson<Answer<"listProjects">>("/projects.json").catch(() => null);
  if (!listed) return;
  const named = addressGame();
  if (named === null) { showGame(listed.active); return; }
  if (listed.active === named) return;
  await postJson("/projects/open", { id: named }).catch(() => showGame(listed.active));
}

// The game this window shows, by its id: what the server had open when the page first read the
// list, then whichever this page opened. Undefined until the list has said. The server has one
// open game for every window, so each request that changes something names this one (`X-Game`),
// and the server refuses it once another window has opened another game (409 `project.changed`,
// web/same_game.py) rather than write into a game this window does not show.
let shownGame: string | null | undefined;
// Counts this page's own opens and closes of a game, as they start and as they end: a list read
// or a refusal that one of them overlaps says nothing about another window.
let gameMoves = 0;
let movesUnderWay = 0;
const gameChangedListeners: (() => void)[] = [];
// `listener()` once another window is found to have opened another game: the page reads what is
// open again (the next list read says which game this window shows from then on).
export function onGameChanged(listener: () => void): () => void {
  gameChangedListeners.push(listener);
  return () => { gameChangedListeners.splice(gameChangedListeners.indexOf(listener), 1); };
}
function gameChanged(): void {
  if (shownGame === undefined) return; // said already, and not read again yet
  shownGame = undefined;
  for (const listener of [...gameChangedListeners]) listener();
}
// This page moving the server to another game (or closing one): `shown` is the game it shows after.
async function movingGame<T>(move: () => Promise<T>, shown: (answer: T) => string | null | undefined): Promise<T> {
  gameMoves += 1;
  movesUnderWay += 1;
  try {
    const answer = await move();
    shownGame = shown(answer);
    return answer;
  } finally {
    gameMoves += 1;
    movesUnderWay -= 1;
  }
}
// The list said which game the server has open: the first time that is the game this window
// shows; later, another one means another window opened it.
function heardOpenGame(active: string | null, movesBefore: number): void {
  if (movesBefore !== gameMoves || addressGame() !== null) return; // an address that names its game is not moved
  if (shownGame === undefined) shownGame = active;
  else if (active !== shownGame) gameChanged();
}

// A request that changes something, naming the game this window shows. A refusal because the
// server has another open tells the listeners, unless this page moved on itself meanwhile.
export async function send(url: string, init: RequestInit & { headers?: RequestHeaders }): Promise<Response> {
  const shown = addressGame() ?? shownGame;
  const movesBefore = gameMoves;
  const response = await fetch(addressOf(url), shown ? { ...init, headers: { ...init.headers, "X-Game": shown } } : init);
  if (response.status === 409 && shown && movesBefore === gameMoves && !movesUnderWay) {
    const refusal: Partial<Schema<"Error">> = await response.clone().json().catch(() => ({}));
    if (refusal.code === "project.changed") gameChanged();
  }
  return response;
}

// `signal` lets the caller give the request up (a dialog's task, state/dialog_tasks.ts): the fetch
// is aborted, and a route that looks for its page (web/leaving.py) stops its work.
async function post(url: string, payload: unknown, headers: RequestHeaders = {}, signal?: AbortSignal): Promise<Response> {
  const response = await send(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: JSON.stringify(payload),
    signal,
  });
  if (!response.ok) throw await failure(response);
  return response;
}

export async function postJson<T>(url: string, payload: unknown, headers?: RequestHeaders, signal?: AbortSignal): Promise<T> {
  return (await post(url, payload, headers, signal)).json();
}

async function sendJson<T>(method: "PUT" | "PATCH" | "DELETE", url: string, payload?: unknown): Promise<T> {
  const response = await send(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: payload === undefined ? undefined : JSON.stringify(payload),
  });
  if (!response.ok) throw await failure(response);
  return response.json();
}

// A POST whose answer is a file (a zip), not JSON.
async function postBlob(url: string, payload: unknown): Promise<Blob> {
  return (await post(url, payload)).blob();
}

// A GET whose answer is a file the page offers for download, or a picture.
export async function getBlob(url: string): Promise<Blob> {
  const response = await fetch(addressOf(url));
  if (!response.ok) throw await failure(response);
  return response.blob();
}

function watching(progressId: ProgressId): RequestHeaders {
  return progressId ? { "X-Progress-Id": progressId } : {};
}

// "?a=1&b=x" from an object, leaving out what is null or undefined; "" when nothing is left.
export function query(params: Record<string, QueryValue>): string {
  const pairs = Object.entries(params)
    .filter(([, value]) => value != null)
    .map(([name, value]) => [name, String(value)]);
  return pairs.length ? "?" + new URLSearchParams(pairs) : "";
}

const isQueryValue = (value: unknown): value is QueryValue =>
  value == null || typeof value === "string" || typeof value === "number" || typeof value === "boolean";

// The values of an object a query can carry (`query`), leaving out any that is not one, such as
// knobs the server hands back as it was sent them.
export function queryValues(values: Record<string, unknown> = {}): Record<string, QueryValue> {
  return Object.fromEntries(Object.entries(values).filter((pair): pair is [string, QueryValue] => isQueryValue(pair[1])));
}

// ---- the routes ------------------------------------------------------------

// A search's page: how it is sorted, and which slice of the matches comes back.
type SearchPage = { sort?: string | null; limit?: number; offset?: number };
type PromptSearchPage = { limit?: number; offset?: number; parent?: string | null; roots?: boolean };

export const state = (): Promise<Answer<"getProjectState">> => getJson("/state.json");
export const events = (): Promise<Answer<"listEvents">> => getJson("/events.json");
// The audit trail the log dock shows: pages of it, newest first, and the live tail (server-sent
// events, one `entry` event per entry written after `afterId`, or from now on without one).
export const audit = {
  list: (params: Record<string, QueryValue> = {}): Promise<Answer<"listAudit">> => getJson("/audit.json" + query(params)),
  tokens: (params: Record<string, QueryValue> = {}): Promise<Answer<"auditTokens">> => getJson("/audit/tokens.json" + query(params)),
  // What the models used over `days`, grouped `by` day, provider, model, use or project.
  usage: (params: Record<string, QueryValue> = {}): Promise<Answer<"auditUsage">> => getJson("/audit/usage.json" + query(params)),
  stream: (afterId?: number | null): EventSource => new EventSource("/audit/stream" + query({ after_id: afterId })),
};
// What changed on the server, live, for this page's game (lib/sync/stream.ts).
export const syncStream = (): EventSource => new EventSource(addressOf("/sync/stream"));
export const progress = (id: string): Promise<Answer<"getProgress">> => getJson("/progress/" + encodeURIComponent(id));
export const cancelJob = (id: string): Promise<Answer<"cancelJob">> => postJson("/progress/" + encodeURIComponent(id) + "/cancel", {});

let openedProject: string | null = null;
// Waited on before the server opens another project: what was chosen in this one goes first
// (lib/prefs.ts), and what a dialog still waited for is given up (state/dialog_watch.ts). Each is
// waited for, the last one added first, and told the project about to open (which may be the one
// that is: `projects.opened()`, as when only another of its frame sets is opened); the answer takes
// it out again.
type BeforeChange = (id: string | null) => Promise<unknown>;
const beforeChanges: BeforeChange[] = [];
const beforeChange = async (id: string | null): Promise<void> => {
  // A wait that fails has still ended, which is all the change waits for.
  for (const wait of [...beforeChanges].reverse()) await wait(id).catch(() => {});
};
export function beforeProjectChange(wait: BeforeChange): () => void {
  beforeChanges.push(wait);
  return () => { beforeChanges.splice(beforeChanges.indexOf(wait), 1); };
}

// The list as this page sees it: the game its address names is the one it has open, whichever
// another window opened last.
function asShown(answer: Answer<"listProjects">): Answer<"listProjects"> {
  const named = addressGame();
  if (named === null) return answer;
  return { ...answer, active: named, entries: answer.entries.map((entry) => ({ ...entry, is_active: entry.id === named })) };
}

export const projects = {
  list: (): Promise<Answer<"listProjects">> => {
    const movesBefore = gameMoves;
    return getJson<Answer<"listProjects">>("/projects.json").then((answer) => { heardOpenGame(answer.active, movesBefore); return asShown(answer); });
  },
  // What each saved project holds, by id: counts, milestones and how many previews exist.
  summaries: (): Promise<Answer<"summarizeProjects">> => getJson("/projects/summaries.json"),
  // What was done on each recent day across the saved projects: counts by kind, and which projects.
  activity: (days: number): Promise<Answer<"projectActivity">> => getJson(`/projects/activity.json${query({ days })}`),
  // The prompts a saved project holds, read from its folder (it need not be open).
  previewUrl: (id: string, index: number, w?: number, v?: number | string): string =>
    addressOf(`/projects/${encodeURIComponent(id)}/preview/${index}${query({ w, v })}`),
  // Opening a game moves this page's address to it: what is asked for next is that game's.
  open: (id: string): Promise<Answer<"openProject">> =>
    changing(() => movingGame(() => postJson<Answer<"openProject">>("/projects/open", { id }), () => id), () => beforeChange(id))
      .then((answer) => { openedProject = id; showGame(id); return answer; }),
  // The project the page last opened, so something applied on leaving a step can tell the
  // project is still the one it was made in (the server writes to whichever is open).
  opened: (): string | null => openedProject,
  // `extra` carries a closed project's label and output folder when it is brought back.
  add: (path: string, extra: Partial<BodyOf<"addProject">> = {}): Promise<Answer<"addProject">> => postJson("/projects/add", { path, ...extra }),
  closed: (): Promise<Answer<"listClosedProjects">> => getJson("/projects/closed.json"),
  // The name on its tab and in lists; its folder stays.
  rename: (id: string, label: string): Promise<Answer<"renameProject">> => postJson("/projects/rename", { id, label }),
  // Closing the game this window shows leaves none open: the next list read says so. Only that
  // one is a change edit's looks wait on (looks.ts); closing another leaves its frames open.
  remove: (id: string): Promise<Answer<"removeProject">> => {
    const shown = addressGame() ?? shownGame;
    const move = () => movingGame(() => postJson<Answer<"removeProject">>("/projects/remove", { id }), () => (id === shown ? undefined : shown));
    if (id !== shown) return move();
    return changing(move).then((answer) => { showGame(null); return answer; });
  },
  openPath: (path: string, extra?: Partial<BodyOf<"addProject">>): Promise<[Answer<"openProject">, string]> =>
    projects.add(path, extra).then((entry) =>
      projects.open(entry.id).then((answer): [Answer<"openProject">, string] => [answer, entry.id])
    ),
  // A folder's project.godot, read before it is opened (the open dialog's card); nothing is written.
  godotFolder: (path: string): Promise<Answer<"readGodotFolder">> => getJson("/projects/godot.json" + query({ path })),
  // A game made before, moved into a Godot project: what would move (nothing does), and the move.
  movePlan: (id: string, folder: string): Promise<Answer<"planMoveIntoGodot">> => postJson("/projects/godot/move/plan", { id, folder }),
  moveIntoGodot: (id: string, folder: string): Promise<Answer<"moveIntoGodot">> => postJson("/projects/godot/move", { id, folder }),
  // A game made elsewhere (its folder not found here) found at `folder`: its kept paths follow.
  relocate: (id: string, folder: string): Promise<Answer<"relocateProject">> => postJson("/projects/relocate", { id, folder }),
};

// An edit still on its way (the prompts step applies what was changed as it is left); a read
// waits for it, so the next step never shows the list from before.
let promptsEdit: Promise<unknown> = Promise.resolve();

// The open game's sources: its folder, and the footage folders it reads frames from.
export const sources = {
  list: (): Promise<Answer<"listSources">> => getJson("/sources.json"),
  add: (path: string, extra: Partial<BodyOf<"addSource">> = {}): Promise<Answer<"addSource">> => postJson("/sources/add", { path, ...extra }),
  remove: (id: string): Promise<Answer<"removeSource">> => postJson("/sources/remove", { id }),
  // A footage folder not found here, read from where it is now: its kept paths follow.
  relocate: (id: string, path: string): Promise<Answer<"relocateSource">> => postJson("/sources/relocate", { id, path }),
};

// Another game's library and prompts, read under its own prefix, to copy from into the open one.
export const games = {
  library: (id: string, q = ""): Promise<Answer<"listLibrary">> => getJson(`/games/${encodeURIComponent(id)}/library.json${query({ q: q || undefined, sort: "newest", limit: 120 })}`),
  libraryThumb: (id: string, entry: string, w = 200): string => addressOf(`/games/${encodeURIComponent(id)}/library/thumb/${encodeURIComponent(entry)}?w=${w}`),
  copyLibrary: (id: string, ids: string[]): Promise<Answer<"copyLibraryEntries">> => postJson("/library/copy", { game: id, ids }),
  prompts: (id: string, q = ""): Promise<Answer<"listLibraryPrompts">> => getJson(`/games/${encodeURIComponent(id)}/prompt-library.json${query({ q: q || undefined, limit: 200 })}`),
  copyPrompts: (id: string, ids: string[]): Promise<Answer<"copyLibraryPrompts">> => postJson("/prompt-library/copy", { game: id, ids }),
};

export const prompts = {
  // After the edit on its way has landed, failed or not (its failure is said where it was made).
  read: (): Promise<Answer<"getPrompts">> => promptsEdit.catch(() => {}).then(() => getJson("/prompts.json")),
  generate: (body: BodyOf<"writePrompts">, progressId?: ProgressId, signal?: AbortSignal): Promise<Answer<"writePrompts">> => postJson("/prompts/generate", body, watching(progressId), signal),
  // Clip prompts for a picture-to-video pipeline: one per render, each keeping its render as `source`.
  fromSources: (body: BodyOf<"writeClipPrompts">, progressId?: ProgressId): Promise<Answer<"writeClipPrompts">> => postJson("/prompts/from-sources", body, watching(progressId)),
  // One clip prompt from what a picture shows (`still`) and what should move (`note`), not added to the batch.
  motion: (body: BodyOf<"draftMotionPrompt">): Promise<Answer<"draftMotionPrompt">> => postJson("/prompts/motion", body),
  // One variant's prompt drafted from the prompt that made a picture, not added to the batch.
  variant: (body: BodyOf<"draftVariantPrompt">): Promise<Answer<"draftVariantPrompt">> => postJson("/prompts/variant", body),
  // `image` is the picture the batch was made from; left undefined it is not sent, so the server keeps it.
  edit: (rows: BodyOf<"editPrompts">["prompts"], image?: BodyOf<"editPrompts">["image"]): Promise<Answer<"editPrompts">> => {
    const sent = postJson<Answer<"editPrompts">>("/prompts/edit", { prompts: rows, image });
    promptsEdit = sent;
    return sent;
  },
  save: (): Promise<Answer<"savePrompts">> => postJson("/prompts/save", {}),
  // The batch as a prompts.json file, for forge-prompts and comfy-batch to read.
  exportFile: (): Promise<Blob> => getBlob("/prompts/export"),
  // The improve step of the refine loop: a better prompt from what its renders showed.
  refine: (body: BodyOf<"improvePrompt">, progressId?: ProgressId): Promise<Answer<"improvePrompt">> => postJson("/prompts/refine", body, watching(progressId)),
  // One prompt with only the change asked for made; `turns` is the thread so far.
  chatEdit: (body: BodyOf<"chatEditPrompt">, progressId?: ProgressId): Promise<Answer<"chatEditPrompt">> => postJson("/prompts/chat-edit", body, watching(progressId)),
  // The copy of that picture kept in the project, by its `references/<name>` path.
  referenceUrl: (file: string, w?: number): string => addressOf(`/prompts/reference/${encodeURIComponent(String(file).split("/").pop() ?? "")}/thumb${query({ w })}`),
};

// The game's recipes (named plans of steps) and the runs on its recipes line (panels/recipes/).
export const recipes = {
  list: (): Promise<Answer<"listRecipes">> => getJson("/recipes"),
  save: (body: BodyOf<"saveRecipe">): Promise<Answer<"saveRecipe">> => postJson("/recipes", body),
  remove: (id: string): Promise<Answer<"removeRecipe">> => postJson("/recipes/remove", { id }),
  run: (id: string, body: BodyOf<"runRecipe">): Promise<Answer<"runRecipe">> => postJson("/recipes/" + encodeURIComponent(id) + "/run", body),
  runPlan: (body: BodyOf<"runPlan">): Promise<Answer<"runPlan">> => postJson("/recipe-runs", body),
  plan: (body: BodyOf<"planRecipe">, progressId?: ProgressId): Promise<Answer<"planRecipe">> => postJson("/recipes/plan", body, watching(progressId)),
  runs: (): Promise<Answer<"listRecipeRuns">> => getJson("/recipe-runs"),
  goOn: (id: string, given: Record<string, unknown> = {}): Promise<Answer<"goOnRecipeRun">> => postJson("/recipe-runs/go-on", { id, given }),
  stop: (id: string): Promise<Answer<"stopRecipeRun">> => postJson("/recipe-runs/stop", { id }),
  removeRun: (id: string): Promise<Answer<"removeRecipeRun">> => postJson("/recipe-runs/remove", { id }),
  // Hold the line: nothing new starts (the jobs page's pause on the recipes line's heading).
  pause: (): Promise<Answer<"pauseRecipeRuns">> => postJson("/recipe-runs/pause", {}),
  // Let the line go on after a restart (or a pause) held it; a run cut off goes first.
  resume: (): Promise<Answer<"resumeRecipeRuns">> => postJson("/recipe-runs/resume", {}),
};

// The refine loops of the active project, which run on the server (state/refine.tsx watches them).
export const refine = {
  list: (): Promise<Answer<"listRefineLoops">> => getJson("/refine"),
  run: (body: BodyOf<"runRefine">): Promise<Answer<"runRefine">> => postJson("/refine/run", body),
  stop: (id: string): Promise<Answer<"stopRefine">> => postJson("/refine/stop", { id }),
  resume: (id: string): Promise<Answer<"resumeRefine">> => postJson("/refine/resume", { id }),
  discard: (id: string): Promise<Answer<"discardRefine">> => postJson("/refine/discard", { id }),
  improveAgain: (body: BodyOf<"improveRefineAgain">): Promise<Answer<"improveRefineAgain">> => postJson("/refine/improve-again", body),
};

// The open project's render line, run on the server one render at a time. `kind` is which
// render (queue, retry, more, prompts) and `body` what POST /generate/{kind} takes; `id` is
// the page's own, which is also the render's progress id.
const renderPath = (id: string): string => "/renders/" + encodeURIComponent(id);
export const renders = {
  line: (): Promise<Answer<"getRenderLine">> => getJson("/renders"),
  submit: (kind: string, body: BodyOf<"submitRender">["body"], label: string, id: string): Promise<Answer<"submitRender">> => postJson("/renders", { kind, body, label, id }),
  // One queue render per combination of the axes' values: [{node, widget, label, values}].
  sweep: (body: BodyOf<"submitSweep">["body"], axes: BodyOf<"submitSweep">["axes"]): Promise<Answer<"submitSweep">> => postJson("/renders/sweep", { body, axes }),
  remove: (id: string): Promise<Answer<"removeRender">> => sendJson("DELETE", renderPath(id)),
  pause: (): Promise<Answer<"pauseRenders">> => postJson("/renders/pause", {}),
  resume: (): Promise<Answer<"resumeRenders">> => postJson("/renders/resume", {}),
  // The running render and, with `clear`, everything waiting; `now` interrupts ComfyUI.
  stop: ({ now = true, clear = true }: { now?: boolean; clear?: boolean } = {}): Promise<Answer<"stopRenders">> => postJson("/renders/stop", { now, clear }),
  stopOne: (id: string, now: boolean): Promise<Answer<"stopRender">> => postJson(renderPath(id) + "/stop", { now }),
  // Hold, release or stop one prompt of the running render.
  prompt: (id: string, promptIndex: number, action: string): Promise<Answer<"controlRenderPrompt">> => postJson(`${renderPath(id)}/prompts/${promptIndex}/${action}`, {}),
};

export const generate = {
  workflows: (): Promise<Answer<"listWorkflows">> => getJson("/generate/workflows"),
  compat: (): Promise<Answer<"checkWorkflows">> => getJson("/generate/compat"),
  importWorkflow: (path: string, scope = "global"): Promise<Answer<"importWorkflow">> => postJson("/generate/import", { path, scope }),
  removeWorkflow: (ref: string): Promise<Answer<"removeWorkflow">> => sendJson("DELETE", `/generate/workflows${query({ ref })}`),
  pipeline: (): Promise<Answer<"getPipeline">> => getJson("/generate/pipeline"),
  setPipeline: (pipeline: string): Promise<Answer<"setPipeline">> => sendJson("PUT", "/generate/pipeline", { pipeline }),
  // The generate place's tabs, each its own pipeline and prompts; the steps act on the active one.
  tabs: (): Promise<Answer<"getGenerateTabs">> => getJson("/generate/tabs"),
  newTab: (start: string, { pipeline = null, prompts = null }: Partial<Omit<BodyOf<"newGenerateTab">, "start">> = {}): Promise<Answer<"newGenerateTab">> => postJson("/generate/tabs", { start, pipeline, prompts }),
  openTab: (id: string): Promise<Answer<"openGenerateTab">> => sendJson("PUT", "/generate/tabs/active", { id }),
  closeTab: (id: string): Promise<Answer<"closeGenerateTab">> => sendJson("DELETE", `/generate/tabs/${encodeURIComponent(id)}`),
  reopenTab: (id: string): Promise<Answer<"reopenGenerateTab">> => postJson(`/generate/tabs/${encodeURIComponent(id)}/reopen`, {}),
  renameTab: (id: string, name: string): Promise<Answer<"renameGenerateTab">> => sendJson("PUT", `/generate/tabs/${encodeURIComponent(id)}/name`, { name }),
  copyPrompts: (id: string, prompts: BodyOf<"copyPromptsToTab">["prompts"]): Promise<Answer<"copyPromptsToTab">> => postJson(`/generate/tabs/${encodeURIComponent(id)}/prompts`, { prompts }),
  setKind: (ref: string, kind: string): Promise<Answer<"setWorkflowKind">> => sendJson("PUT", "/generate/workflows/kind", { ref, kind }),
  params: (workflow: string): Promise<Answer<"getRenderFields">> => getJson(`/generate/params${query({ workflow })}`),
  sources: (workflow: string): Promise<Answer<"getSourceFields">> => getJson(`/generate/sources${query({ workflow })}`),
  // A source picture that is not a render, kept in the project: {upload: {name, data}} or {library_id}.
  // Answers {id: "ref:<name>", file, label, from}.
  keepSource: (body: BodyOf<"keepSource">): Promise<Answer<"keepSource">> => postJson("/generate/sources/keep", body),
  // What an asset was asked with, and one more of it asked the same way with another seed.
  madeWith: (asset: { render?: string; library?: string }): Promise<Answer<"getMadeWith">> => getJson(`/generate/made-with${query(asset)}`),
  again: (body: BodyOf<"renderAgain">): Promise<Answer<"renderAgain">> => postJson("/generate/again", body),
  // The prompt that made a picture (a held render, or a library entry): what a variant starts from.
  ownPrompt: (picture: { render?: string; library?: string }): Promise<Answer<"getOwnPrompt">> => getJson(`/generate/own-prompt${query(picture)}`),
  // The whole prompt an edit pipeline's enhancer writes from a change, read before it renders.
  writePrompt: (body: BodyOf<"writePromptFromChange">, progressId?: ProgressId, signal?: AbortSignal): Promise<Answer<"writePromptFromChange">> =>
    postJson("/generate/written-prompt", body, watching(progressId), signal),
  // A kept source held in the gallery too; answers {image}.
  sourceToGallery: (id: string, label: string): Promise<Answer<"sourceToGallery">> => postJson("/generate/sources/to-gallery", { id, label }),
  paletteFrom: (imageId: string, colors: number, accents: "keep" | "fold"): Promise<Answer<"paletteFromImage">> =>
    postJson("/generate/palette/extract", { image_id: imageId, colors, accents }),
  // A video pipeline's own knobs (size, length, frame rate, steps), where its graph holds them.
  knobs: (workflow: string): Promise<Answer<"getMediaKnobs">> => getJson(`/generate/knobs${query({ workflow })}`),
  images: (): Promise<Answer<"listRenders">> => getJson("/generate/images.json"),
  // Each picture's border: how much is off its main colour, and whether that is busy.
  backgrounds: (): Promise<Answer<"checkBackgrounds">> => getJson("/generate/backgrounds.json"),
  queue: (body: BodyOf<"render">, progressId?: ProgressId): Promise<Answer<"render">> => postJson("/generate/queue", body, watching(progressId)),
  retry: (body: BodyOf<"retryRenders">, progressId?: ProgressId): Promise<Answer<"retryRenders">> => postJson("/generate/retry", body, watching(progressId)),
  // More images from one image's prompt, with fresh seeds, rendered as the last render was.
  more: (body: BodyOf<"renderMoreLikeThis">, progressId?: ProgressId): Promise<Answer<"renderMoreLikeThis">> => postJson("/generate/more", body, watching(progressId)),
  // Which prompts have renders, which were edited since, and how they were last rendered.
  coverage: (): Promise<Answer<"getCoverage">> => getJson("/generate/coverage.json"),
  // Only some prompts, by number, rendered the way the last render was.
  prompts: (body: BodyOf<"renderPrompts">, progressId?: ProgressId): Promise<Answer<"renderPrompts">> => postJson("/generate/prompts", body, watching(progressId)),
  // Which of these renders do not look like the same character as the rest.
  likeness: (body: BodyOf<"checkRenderLikeness">, progressId?: ProgressId): Promise<Answer<"checkRenderLikeness">> => postJson("/generate/likeness", body, watching(progressId)),
  thumbUrl: (id: string, w?: number): string => addressOf(`/generate/thumb/${id}${query({ w })}`),
  imageUrl: (id: string): string => addressOf(`/generate/image/${id}`),
  // A track's waveform as `{peaks, seconds}`, `bars` loudnesses.
  peaks: (id: string, bars: number): Promise<Answer<"getRenderPeaks">> => getJson(`/generate/peaks/${id}${query({ bars })}`),
  // A clip's frame count, rate and size, and one of its frames (the clip player's strip).
  clip: (id: string): Promise<Answer<"getRenderClip">> => getJson(`/generate/clip/${id}`),
  frameUrl: (id: string, at: number, w?: number): string => addressOf(`/generate/frame/${id}${query({ at, w })}`),
  mark: (ids: string[], change: Omit<BodyOf<"markRenders">, "ids">): Promise<Answer<"markRenders">> => postJson("/generate/mark", { ids, ...change }),
  // Out of the gallery and off the disk; library copies stay.
  remove: (ids: string[]): Promise<Answer<"deleteRenders">> => postJson("/generate/delete", { ids }),
  exportZip: (ids: string[]): Promise<Blob> => postBlob("/generate/export", { ids }),
  // The chosen pictures on one PNG; `knobs` is { columns, tile, caption }.
  exportContact: (ids: string[], knobs: Omit<BodyOf<"exportContactSheet">, "ids">): Promise<Blob> => postBlob("/generate/export-contact", { ids, ...knobs }),
  exportFolder: (ids: string[], folder: string): Promise<Answer<"exportRendersToFolder">> => postJson("/generate/export-folder", { ids, folder }),
};

// The open game's renders and kept files in one place, by review state (to_review, kept, dropped).
export const assets = {
  // `q` is the search text (state:review kind:still pipeline:flux seed:40..60 walk); every state
  // unless it names some. `sort` newest, oldest, starred or kept; `limit` pages the answer.
  search: (q?: string | null, { sort, limit, offset }: SearchPage = {}): Promise<Answer<"listAssets">> => getJson(`/assets.json${query({
    q: q || null, sort: sort || null, limit, offset: offset || null,
  })}`),
  facets: (q?: string | null): Promise<Answer<"assetsCounts">> => getJson(`/assets/facets${query({ q: q || null })}`),
  // Keep (saved to the library at once), drop, or send back to review.
  state: (ids: string[], state: BodyOf<"setAssetState">["state"], progressId?: ProgressId): Promise<Answer<"setAssetState">> => postJson("/assets/state", { ids, state }, watching(progressId)),
  mark: (ids: string[], change: Omit<BodyOf<"markAssets">, "ids">): Promise<Answer<"markAssets">> => postJson("/assets/mark", { ids, ...change }),
  remove: (ids: string[]): Promise<Answer<"removeAssets">> => postJson("/assets/remove", { ids }),
  // How many of these the catalog, a board, a level or a frame set still uses: said before a remove.
  uses: (ids: string[]): Promise<Answer<"assetUses">> => postJson("/assets/uses", { ids }),
  // Pictures and sounds from disk (base64), kept at once: what became of each, in order.
  importFiles: (files: BodyOf<"importAssets">["files"], tags: string[] = []): Promise<Answer<"importAssets">> => postJson("/assets/import", { files, tags }),
  // The same answer with nothing kept: the list shown first.
  checkImport: (files: BodyOf<"checkAssetsImport">["files"]): Promise<Answer<"checkAssetsImport">> => postJson("/assets/import/check", { files }),
  // A picture's quick turn kept: the steps laid on in order, as a new asset or in its place.
  turn: (body: BodyOf<"turnPicture">): Promise<Answer<"turnPicture">> => postJson("/assets/picture/turn", body),
  // A picture's page: what it is an edit of, its edits, and the takes of each side; and the take
  // chosen of one side (null: none is).
  page: (libraryId: string): Promise<Answer<"getPicturePage">> => getJson(`/assets/picture/${encodeURIComponent(libraryId)}/page.json`),
  chooseSide: (body: BodyOf<"choosePictureSide">): Promise<Answer<"choosePictureSide">> => postJson("/assets/picture/side", body),
  // The edit page of one picture: the picture opened as a working set of one frame, what the
  // editor saved there kept, and the working set dropped (the set open before opened again).
  openEditor: (libraryId: string): Promise<Answer<"openPictureEditor">> => postJson("/assets/picture/edit", { library_id: libraryId }),
  keepEdit: (body: BodyOf<"keepPictureEdit">): Promise<Answer<"keepPictureEdit">> => postJson("/assets/picture/edit/keep", body),
  closeEditor: (set: string, back: string | null): Promise<Answer<"closePictureEditor">> => postJson("/assets/picture/edit/close", { set, back }),
  // Match size: how tall the character stands in each picture (and the catalog character the
  // first is of), and pictures scaled so it is a height on their own canvas, kept.
  measure: (libraryIds: string[]): Promise<Answer<"measurePictures">> => postJson("/assets/picture/measure", { library_ids: libraryIds }),
  match: (body: BodyOf<"matchPictures">): Promise<Answer<"matchPictures">> => postJson("/assets/picture/match", body),
};

export const gallery = {
  // A render's asset has the render's id, so keeping one keeps (saves) it.
  keep: (id: string, keep: boolean): Promise<Answer<"setAssetState">> => assets.state([id], keep ? "kept" : "to_review"),
  keepAll: (ids: string[], keep = true): Promise<Answer<"setAssetState">> => assets.state(ids, keep ? "kept" : "to_review"),
  // The "by look" groups: read the saved ones, group renders afresh, fold one into another.
  looks: (): Promise<Answer<"getLooks">> => getJson("/gallery/looks"),
  group: (body: BodyOf<"groupByLook">, progressId?: ProgressId): Promise<Answer<"groupByLook">> => postJson("/gallery/looks", body, watching(progressId)),
  merge: (group: number, into: number): Promise<Answer<"mergeLooks">> => postJson("/gallery/looks/merge", { group, into }),
  rename: (group: number, tag: string): Promise<Answer<"renameLook">> => postJson("/gallery/looks/rename", { group, tag }),
  // A look's name, the tags it keeps (put on its renders) and the ones struck; each left out stays.
  edit: (body: BodyOf<"editLook">): Promise<Answer<"editLook">> => postJson("/gallery/looks/edit", body),
};

export const library = {
  list: (): Promise<Answer<"listLibrary">> => getJson("/library.json"),
  // These renders into the library, apart from what is marked to keep: each one's entry, in order.
  keep: (renderIds: string[]): Promise<Answer<"keepRendersInLibrary">> => postJson("/library/keep", { render_ids: renderIds }),
  // A board's own pictures (by their stored names) into the library, as "add to the catalog…" keeps them.
  keepBoardPictures: (names: string[]): Promise<Answer<"keepRendersInLibrary">> => postJson("/library/keep", { board_pictures: names }),
  // Frames of the game's sets into the library: what a make started from a frame keeps first.
  keepFrames: (frames: BodyOf<"keepRendersInLibrary">["frames"]): Promise<Answer<"keepRendersInLibrary">> => postJson("/library/keep", { frames }),
  // Sound files from disk (base64) into the library as tracks: each one's entry, in order.
  uploadSounds: (files: BodyOf<"uploadLibrarySounds">["files"]): Promise<Answer<"uploadLibrarySounds">> => postJson("/library/sounds", { files }),
  // `q` is the search text (tag:fox kind:sheet missing:yes walk), `sort` newest, oldest, starred or
  // kept; `limit` pages the answer, `total` is all matches.
  search: (q?: string | null, { sort, limit, offset }: SearchPage = {}): Promise<Answer<"listLibrary">> => getJson(`/library.json${query({
    q: q || null, sort: sort || null, limit, offset: offset || null,
  })}`),
  // What the place counts: the whole library's kinds, projects, tags and missing files, and the
  // star and tag counts of what `q` matches.
  facets: (q?: string | null): Promise<Answer<"libraryCounts">> => getJson(`/library/facets${query({ q: q || null })}`),
  remove: (id: string): Promise<Answer<"removeLibraryEntry">> => postJson("/library/remove", { id }),
  mark: (ids: string[], change: Omit<BodyOf<"markLibrary">, "ids">): Promise<Answer<"markLibrary">> => postJson("/library/mark", { ids, ...change }),
  exportZip: (ids: string[]): Promise<Blob> => postBlob("/library/export", { ids }),
  exportFolder: (ids: string[], folder: string): Promise<Answer<"exportLibraryToFolder">> => postJson("/library/export-folder", { ids, folder }),
  thumbUrl: (id: string, w?: number): string => addressOf(`/library/thumb/${encodeURIComponent(id)}${query({ w })}`),
  imageUrl: (id: string): string => addressOf(`/library/image/${encodeURIComponent(id)}`),
  peaks: (id: string, bars: number): Promise<Answer<"getLibraryPeaks">> => getJson(`/library/peaks/${encodeURIComponent(id)}${query({ bars })}`),
  // Saved queries over the library's renders, each with how many it matches.
  collections: (): Promise<Answer<"listLibraryCollections">> => getJson("/library-collections.json"),
  saveCollection: (name: string, q: string): Promise<Answer<"saveLibraryCollection">> => postJson("/library-collections/save", { name, query: q }),
  removeCollection: (id: string): Promise<Answer<"removeLibraryCollection">> => postJson("/library-collections/remove", { id }),
};

// What an item was made from and what was made from it. A render or frame set with no
// project is the open project's; a library entry has none.
export const lineage = {
  history: (kind: string, id: string, project?: string | null): Promise<Answer<"getHistory">> => getJson(`/lineage.json${query({ kind, id, project })}`),
  fileUrl: (kind: string, id: string, project?: string | null): string => addressOf(`/lineage/file${query({ kind, id, project })}`),
};

// The game's saved prompts (not the images in `library`).
export const promptLibrary = {
  list: (): Promise<Answer<"listLibraryPrompts">> => getJson("/prompt-library.json"),
  // `q` is the search text (tag:idle project:"fox girl" walk); `limit` pages the answer, `total` is all matches.
  // `parent` asks for the variations of one saved prompt, `roots` for the ones that are not variations.
  search: (q?: string | null, { limit, offset, parent, roots }: PromptSearchPage = {}): Promise<Answer<"listLibraryPrompts">> => getJson(`/prompt-library.json${query({
    q: q || null, limit, offset: offset || null, parent: parent || null, roots: roots ? "true" : null,
  })}`),
  edit: (id: string, prompt: string, label?: string | null): Promise<Answer<"editPromptLibraryEntry">> => postJson("/prompt-library/edit", { id, prompt, label: label ?? null }),
  // The current text first, then the earlier ones newest first.
  versions: (id: string): Promise<Answer<"listPromptVersions">> => getJson(`/prompt-library/versions${query({ id })}`),
  restore: (id: string, versionId: string): Promise<Answer<"restorePromptVersion">> => postJson("/prompt-library/restore", { id, version_id: versionId }),
  setParent: (id: string, parentId?: string | null): Promise<Answer<"setPromptParent">> => postJson("/prompt-library/parent", { id, parent_id: parentId || null }),
  facets: (): Promise<Answer<"libraryFacets">> => getJson("/prompt-library/facets"),
  searches: (): Promise<Answer<"listPromptSearches">> => getJson("/prompt-searches.json"),
  saveSearch: (name: string, q: string): Promise<Answer<"savePromptSearch">> => postJson("/prompt-searches/save", { name, query: q }),
  removeSearch: (id: string): Promise<Answer<"removePromptSearch">> => postJson("/prompt-searches/remove", { id }),
  add: (prompts: BodyOf<"addLibraryPrompts">["prompts"]): Promise<Answer<"addLibraryPrompts">> => postJson("/prompt-library/add", { prompts }),
  tag: (id: string, change: Omit<BodyOf<"tagLibraryPrompt">, "id">): Promise<Answer<"tagLibraryPrompt">> => postJson("/prompt-library/tag", { id, ...change }),
  remove: (id: string): Promise<Answer<"removeLibraryPrompt">> => postJson("/prompt-library/remove", { id }),
  styles: (): Promise<Answer<"listStyles">> => getJson("/prompt-styles.json"),
  saveStyle: (name: string, line: string): Promise<Answer<"saveStyle">> => postJson("/prompt-styles/save", { name, line }),
  removeStyle: (id: string): Promise<Answer<"removeStyle">> => postJson("/prompt-styles/remove", { id }),
};

// Reading a picture with a vision model: the questions, the pipeline, and the run.
export const describe = {
  state: (): Promise<Answer<"getDescribeState">> => getJson("/describe.json"),
  savePreset: (name: string, text: string, id?: string | null): Promise<Answer<"saveDescribePreset">> => postJson("/describe/presets", { name, text, id: id ?? null }),
  removePreset: (id: string): Promise<Answer<"removeDescribePreset">> => sendJson("DELETE", `/describe/presets${query({ id })}`),
  run: (body: BodyOf<"describePicture">, progressId?: ProgressId, signal?: AbortSignal): Promise<Answer<"describePicture">> => postJson("/prompts/describe", body, watching(progressId), signal),
};

// The open game's tags (the game place's tags tab): every tag with its counts per store, and
// renaming, merging and removing one everywhere; each change answers the vocabulary again.
export const tags = {
  vocabulary: (): Promise<Answer<"getTags">> => getJson("/tags.json"),
  make: (tag: string): Promise<Answer<"newTag">> => postJson("/tags/new", { tag }),
  rename: (tag: string, to: string): Promise<Answer<"renameTag">> => postJson("/tags/rename", { tag, to }),
  merge: (tags: string[], into: string): Promise<Answer<"mergeTags">> => postJson("/tags/merge", { tags, into }),
  remove: (tag: string): Promise<Answer<"removeTag">> => postJson("/tags/remove", { tag }),
  apart: (tags: string[]): Promise<Answer<"keepTagsApart">> => postJson("/tags/apart", { tags }),
  // Describe looks at one picture ({render_id} or {library_id}) and suggests tags; none is added.
  suggest: (body: BodyOf<"suggestTags">, progressId?: ProgressId): Promise<Answer<"suggestTags">> => postJson("/tags/suggest", body, watching(progressId)),
};

// The page's remembered choices: the shared ones and the open project's (see prefs.js).
export const preferences = {
  read: (): Promise<Answer<"getPreferences">> => getJson("/preferences.json"),
  update: (values: Record<string, unknown>, scope: BodyOf<"changePreferences">["scope"] = "both",
    { keepalive = false }: { keepalive?: boolean } = {}): Promise<Answer<"changePreferences">> =>
    send("/preferences", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ values, scope }),
      keepalive,
    }).then(async (response) => {
      if (!response.ok) throw await failure(response);
      return response.json();
    }),
};

// Saved palettes, kept for every game (lib/saved_palettes.ts holds them for the page).
export const palettes = {
  list: (): Promise<Answer<"listPalettes">> => getJson("/palettes.json"),
  save: (body: BodyOf<"savePalette">): Promise<Answer<"savePalette">> => postJson("/palettes/save", body),
  rename: (id: string, name: string): Promise<Answer<"renamePalette">> => postJson("/palettes/rename", { id, name }),
  remove: (id: string): Promise<Answer<"removePalette">> => postJson("/palettes/remove", { id }),
  // An extract-palette file, base64 as a FileReader hands it over.
  import: (name: string, data: string): Promise<Answer<"importPalette">> => postJson("/palettes/import", { name, data }),
};

// The forges the writer writes for: prompt-forge's built-in ones and those imported (lib/target_models.ts
// holds them for the page). A forge file goes base64, as a FileReader hands it over.
export const forges = {
  list: (): Promise<Answer<"listForges">> => getJson("/forges.json"),
  check: (name: string, data: string): Promise<Answer<"checkForge">> => postJson("/forges/check", { name, data }),
  import: (name: string, data: string): Promise<Answer<"importForge">> => postJson("/forges/import", { name, data }),
  remove: (id: string): Promise<Answer<"removeForge">> => sendJson("DELETE", `/forges/${encodeURIComponent(id)}`),
};

// Other programs an image can be opened in (Aseprite, Clip Studio Paint, Photoshop); the
// server looks for them at startup. An image is named by what the page knows it by.
export const editors = {
  read: (): Promise<Answer<"getEditors">> => getJson("/editors.json"),
  scanOne: (id: string): Promise<Answer<"scanEditor">> => postJson(`/editors/${id}/scan`, {}),
  setPath: (id: string, path: string | null): Promise<Answer<"setEditorPath">> => postJson(`/editors/${id}/path`, { path }),
  setShown: (id: string, shown: boolean): Promise<Answer<"setEditorShown">> => postJson(`/editors/${id}/shown`, { shown }),
  open: (body: BodyOf<"openInEditor">): Promise<Answer<"openInEditor">> => postJson("/editors/open", body),
  reveal: (body: BodyOf<"revealInFolder">): Promise<Answer<"revealInFolder">> => postJson("/editors/reveal", body),
};

// Whether this server answers at all (state/server.tsx).
export const health = (): Promise<Answer<"checkServer">> => getJson("/health");

// Every model prompt's text and variables (lib/model_prompts.ts reads them as the page starts).
export const modelPrompts = (): Promise<Answer<"listModelPrompts">> => getJson("/model-prompts");
// Edit model prompts (settings › model prompts): a text, or null to go back to the default.
export const changeModelPrompts = (changes: BodyOf<"changeModelPrompts">["changes"]): Promise<Answer<"changeModelPrompts">> =>
  postJson("/model-prompts", { changes });

// Whether ComfyUI answers; `force` asks it now instead of reusing an answer a few seconds old.
export const comfy = {
  health: (force = false): Promise<Answer<"checkComfy">> => getJson(`/comfy/health${force ? "?force=true" : ""}`),
};

// Whether each connection still answers, asked by the server on its own interval
// (state/checks.tsx); `run` asks one now, `setEvery` sets how often, in minutes (0: only when asked).
export const checks = {
  list: (): Promise<Answer<"listChecks">> => getJson("/checks"),
  run: (id: string): Promise<Answer<"runCheck">> => postJson(`/checks/${encodeURIComponent(id)}/run`, {}),
  setEvery: (id: string, every: number): Promise<Answer<"setCheckEvery">> =>
    sendJson("PUT", `/checks/${encodeURIComponent(id)}`, { every }),
};

// Which version this is and whether a newer one is out (state/updates.tsx); `auto` asks the
// release feed first when the check setting says it is time.
export const updates = {
  read: (auto = false): Promise<Answer<"getUpdates">> => getJson(`/updates${auto ? "?auto=true" : ""}`),
  check: (): Promise<Answer<"checkForUpdates">> => postJson("/updates/check", {}),
  skip: (version: string): Promise<Answer<"skipUpdate">> => postJson("/updates/skip", { version }),
  unskip: (): Promise<Answer<"unskipUpdate">> => postJson("/updates/unskip", {}),
  seenUpdated: (): Promise<Answer<"forgetUpdated">> => postJson("/updates/seen-updated", {}),
  download: (): Promise<Answer<"downloadUpdate">> => postJson("/updates/download", {}),
  cancel: (): Promise<Answer<"cancelUpdateDownload">> => postJson("/updates/cancel", {}),
  install: (): Promise<Answer<"installUpdate">> => postJson("/updates/install", {}),
};

// Settings › about (panels/about_section.tsx): what a bug report needs, and showing the data or
// the log folder in the system's file browser.
export const about = {
  read: (): Promise<Answer<"readAbout">> => getJson("/about"),
  open: (folder: BodyOf<"openAboutFolder">["folder"]): Promise<Answer<"openAboutFolder">> => postJson("/about/open", { folder }),
};

// Every model the app knows by licence, supported first, read for the studio's region.
export const knownModels = (): Promise<Answer<"listKnownModels">> => getJson("/settings/models");
// Every LLM provider's models (the board chat's model chip); `refresh` asks the providers again.
export const llmModels = (refresh = false): Promise<Answer<"listLlmModels">> => getJson("/llm/models" + (refresh ? "?refresh=true" : ""));

export const settings = {
  read: (): Promise<Answer<"getSettings">> => getJson("/settings.json"),
  update: (patch: BodyOf<"changeSettings">): Promise<Answer<"changeSettings">> => postJson("/settings", patch),
  test: (body: BodyOf<"testWriter">): Promise<Answer<"testWriter">> => postJson("/settings/test", body),
  clearKey: (provider: string): Promise<Answer<"clearProviderKey">> => postJson("/settings/clear-key", { provider }),
  // A key that is one for every game: a web search's (Tavily's `search_api_key`, the search
  // service's `search_service_key`) or a hosted ComfyUI's (`comfy_api_key`, the host kept now).
  clearStoredKey: (key: "search_api_key" | "search_service_key" | "comfy_api_key"): Promise<Answer<"clearProviderKey">> =>
    postJson("/settings/clear-key", { key }),
  // Whether the web search answers with the posted (or saved) provider, address and key; searches nothing.
  testSearch: (body: BodyOf<"testWebSearch">): Promise<Answer<"testWebSearch">> => postJson("/settings/test-search", body),
};

// The ComfyUI hosts and LLM connections kept (settings › ComfyUI, › LLM, the title bar's status),
// one of each in use; each change answers the settings. A host's `test` asks it whether it answers.
const hostPath = (id: string, more = ""): string => `/settings/comfy-hosts/${encodeURIComponent(id)}${more}`;
const connectionPath = (id: string, more = ""): string => `/settings/llm-connections/${encodeURIComponent(id)}${more}`;

export const comfyHosts = {
  add: (body: BodyOf<"addComfyHost">): Promise<Answer<"addComfyHost">> => postJson("/settings/comfy-hosts", body),
  edit: (id: string, body: BodyOf<"editComfyHost">): Promise<Answer<"editComfyHost">> => sendJson("PUT", hostPath(id), body),
  remove: (id: string): Promise<Answer<"removeComfyHost">> => sendJson("DELETE", hostPath(id)),
  use: (id: string): Promise<Answer<"useComfyHost">> => postJson(hostPath(id, "/use"), {}),
  test: (id: string): Promise<Answer<"testComfyHost">> => postJson(hostPath(id, "/test"), {}),
};

export const llmConnections = {
  add: (body: BodyOf<"addLlmConnection">): Promise<Answer<"addLlmConnection">> => postJson("/settings/llm-connections", body),
  edit: (id: string, body: BodyOf<"editLlmConnection">): Promise<Answer<"editLlmConnection">> => sendJson("PUT", connectionPath(id), body),
  remove: (id: string): Promise<Answer<"removeLlmConnection">> => sendJson("DELETE", connectionPath(id)),
  use: (id: string): Promise<Answer<"useLlmConnection">> => postJson(connectionPath(id, "/use"), {}),
};

// Which features the page shows (settings › features); state/flags.tsx reads them once.
export const features = {
  read: (): Promise<Answer<"getFeatures">> => getJson("/features.json"),
  change: (changes: BodyOf<"changeFeatures">["changes"]): Promise<Answer<"changeFeatures">> => postJson("/features", { changes }),
};

// The build half: frame sets made from renders, and what sprite-workbench's
// pages are mounted with (the pages themselves reach /build/pick, /build/edit
// and so on through their own api.js).
export const build = {
  // The read says which revision edit's looks are for (looks.ts).
  state: (progressId?: ProgressId): Promise<Answer<"getBuildState">> => {
    const startedAt = readStarted();
    return getJson<Answer<"getBuildState">>("/build/state.json", watching(progressId))
      .then((answer) => { heardStageRevision(answer.stages ? answer.stages.edit.revision : null, startedAt); return answer; });
  },
  sets: (): Promise<Answer<"listFrameSets">> => getJson("/build/frames/sets"),
  // Another set of the open game: what waits on a change of game (edit's hand work on its way)
  // goes first here too, as the server answers the build steps for whichever set is open.
  open: (name: string): Promise<Answer<"openFrameSet">> =>
    changing(() => postJson("/build/frames/open", { name }), () => beforeChange(openedProject)),
  // Version `n` of the open set made the current, a switch with no version made (versions.py);
  // what waits on the set (edit's hand work on its way) goes first, as for another set.
  makeCurrent: (n: number): Promise<Answer<"makeVersionCurrent">> =>
    changing(() => postJson(`/build/versions/${n}/current`, {}), () => beforeChange(openedProject)),
  // What each version of the open set takes on disk and why it stays; some of them removed, all or
  // none (a version something names is refused).
  versions: (): Promise<Answer<"getVersions">> => getJson("/build/versions.json"),
  versionSpace: (): Promise<Answer<"getVersionSpace">> => getJson("/build/versions/space.json"),
  forgetVersions: (numbers: number[]): Promise<Answer<"forgetVersions">> => postJson("/build/versions/forget", { numbers }),
  // The game's sheets by name (services/sheets.py); opening one opens the set it is packed from.
  sheets: (): Promise<Answer<"listSheets">> => getJson("/build/sheets"),
  openSheet: (name: string): Promise<Answer<"openSheet">> =>
    changing(() => postJson("/build/sheets/open", { name }), () => beforeChange(openedProject)),
  newSheet: (name: string, set: string): Promise<Answer<"newSheet">> => postJson("/build/sheets/new", { name, set }),
  make: (body: BodyOf<"buildFrameSet">): Promise<Answer<"buildFrameSet">> => postJson("/build/frames/build", body),
  mirror: (body: BodyOf<"mirrorFrameSet">): Promise<Answer<"mirrorFrameSet">> => postJson("/build/frames/mirror", body),
  derive: (body: BodyOf<"deriveFrameSet">): Promise<Answer<"deriveFrameSet">> => changing(() => postJson("/build/frames/derive", body)),
  // The frames as edit shows them, kept as source pictures for a redraw to send.
  shown: (body: BodyOf<"keepShownFrames">): Promise<Answer<"keepShownFrames">> => changing(() => postJson("/build/frames/shown", body)),
  duplicate: (body: BodyOf<"duplicateFrameSet">): Promise<Answer<"duplicateFrameSet">> => postJson("/build/frames/duplicate", body),
  // What removing a set would delete, and the removal itself.
  footprint: (name: string): Promise<Answer<"frameSetFootprint">> => getJson(`/build/frames/footprint${query({ name })}`),
  remove: (name: string): Promise<Answer<"removeFrameSet">> => sendJson("DELETE", `/build/frames/sets/${encodeURIComponent(name)}`),
  rename: (name: string, to: string): Promise<Answer<"renameFrameSet">> => postJson(`/build/frames/sets/${encodeURIComponent(name)}/rename`, { to }),
  // A set made the old way (a derive as a new set) folded into its source as the next version, or kept.
  fold: (name: string, answer: "fold" | "keep"): Promise<Answer<"foldFrameSet">> => postJson(`/build/frames/sets/${encodeURIComponent(name)}/fold`, { answer }),
  // The kept renders the open set was not built from.
  newer: (): Promise<Answer<"listNewerRenders">> => getJson("/build/frames/newer"),
  importFrames: (body: BodyOf<"importFrameSet">, progressId?: ProgressId): Promise<Answer<"importFrameSet">> => postJson("/build/frames/import", body, watching(progressId)),
  // Which frames of the open set do not look like the same character as the rest.
  likeness: (body: BodyOf<"checkFrameLikeness">, progressId?: ProgressId): Promise<Answer<"checkFrameLikeness">> => postJson("/build/likeness", body, watching(progressId)),
  // The open set's scene (compose): its state, and its layers with the sheet animation they ride.
  composeState: (): Promise<Answer<"getComposeState">> => getJson("/build/compose/state.json"),
  composeLayers: (layers: ComposeLayers["layers"], base?: ComposeLayers["base"], holds?: ComposeLayers["holds"]): Promise<Answer<"putComposeLayers">> => sendJson("PUT", "/build/compose/layers", { layers, base, holds }),
};
// What looks.ts reads when no build state read follows a change: looks never wait on one forever.
readStateWith(() => build.state());

type ComposeLayers = BodyOf<"putComposeLayers">;

// Recolour (edit's colours tab): the open set's colour groups, the looks the game keeps, and a look
// laid on sets as new sets.
export const recolour = {
  groups: (): Promise<Answer<"colourGroups">> => getJson("/build/recolour/groups.json"),
  find: (progressId?: ProgressId): Promise<Answer<"findColourGroups">> => postJson("/build/recolour/groups/find", {}, watching(progressId)),
  keep: (table: BodyOf<"keepColourGroups">["table"]): Promise<Answer<"keepColourGroups">> => sendJson("PUT", "/build/recolour/groups", { table }),
  looks: (): Promise<Answer<"recolourLooks">> => getJson("/build/recolour/looks.json"),
  keepLook: (body: BodyOf<"keepRecolourLook">): Promise<Answer<"keepRecolourLook">> => postJson("/build/recolour/looks", body),
  forgetLook: (name: string): Promise<Answer<"removeRecolourLook">> => sendJson("DELETE", `/build/recolour/looks/${encodeURIComponent(name)}`),
  plan: (): Promise<Answer<"recolourPlan">> => getJson("/build/recolour/plan.json"),
  sets: (body: BodyOf<"recolourSets">, progressId?: ProgressId): Promise<Answer<"recolourSets">> => postJson("/build/recolour/sets", body, watching(progressId)),
};

// A picture named to the recolour routes: a library entry, or a render the open project holds.
export type PictureRef = { library_id: string } | { render_id: string };
const pictureQuery = (picture: PictureRef): string => new URLSearchParams(picture).toString();

// Recolour one picture (the make list's "recolour…"): what the dialog opens with, the picture's
// colour groups (found, or read again as changed by hand), the looks kept from it, and the new picture.
export const recolourPicture = {
  plan: (picture: PictureRef): Promise<Answer<"pictureRecolourPlan">> => getJson("/recolour/picture/plan.json?" + pictureQuery(picture)),
  groups: (picture: PictureRef): Promise<Answer<"pictureColourGroups">> => getJson("/recolour/picture/groups.json?" + pictureQuery(picture)),
  read: (table: BodyOf<"readPictureColourGroups">["table"]): Promise<Answer<"readPictureColourGroups">> => postJson("/recolour/picture/groups", { table }),
  keepLook: (body: BodyOf<"keepPictureLook">): Promise<Answer<"keepPictureLook">> => postJson("/recolour/picture/looks", body),
  forgetLook: (name: string, picture: PictureRef): Promise<Answer<"removePictureLook">> =>
    sendJson("DELETE", `/recolour/picture/looks/${encodeURIComponent(name)}?${pictureQuery(picture)}`),
  make: (body: BodyOf<"recolourPicture">): Promise<Answer<"recolourPicture">> => postJson("/recolour/picture", body),
};

// The catalog: what the game needs and which of it exists. Each kind of thing has a save (an id
// updates it, none creates it) and a remove, named by their operations.
type CatalogEntity<Save extends keyof WireOperations, Remove extends keyof WireOperations> = {
  save: (body: BodyOf<Save>) => Promise<Answer<Save>>;
  remove: (id: string) => Promise<Answer<Remove>>;
};
const entity = <Save extends keyof WireOperations, Remove extends keyof WireOperations>(path: string): CatalogEntity<Save, Remove> => ({
  save: (body) => postJson(`/catalog/${path}/save`, body),
  remove: (id) => postJson(`/catalog/${path}/remove`, { id }),
});

// The frame sets place: any known project's sets, open or not. `project` is its folder.
export const framesets = {
  overview: (): Promise<Answer<"getFrameSetsOverview">> => getJson("/framesets/overview.json"),
  footprint: (project: string | null, name: string): Promise<Answer<"getFrameSetFootprint">> => getJson("/framesets/footprint" + query({ project, name })),
  remove: (project: string | null, name: string): Promise<Answer<"removeFrameSetIn">> => sendJson("DELETE", "/framesets" + query({ project, name })),
  rename: (project: string, name: string, to: string): Promise<Answer<"renameFrameSetIn">> => postJson("/framesets/rename" + query({ project, name }), { to }),
  // Whose a set is (*belongs to…*): the set by its id, a character of the game or null for nobody.
  setCharacter: (project: string | null, body: BodyOf<"setFrameSetCharacter">): Promise<Answer<"setFrameSetCharacter">> =>
    postJson("/framesets/character" + query({ project }), body),
  sheetThumbUrl: (project: string, name: string, w?: number): string => addressOf("/framesets/sheet/thumb" + query({ project, name, w })),
  // One frame of a set (its first unless `index`), of a version when `version` is given; `project` is its project's folder.
  thumbUrl: (project: string | null | undefined, name: string, w?: number, index?: number, version?: number | null): string =>
    addressOf("/catalog/frameset/thumb" + query({ project, name, w, index, version: version ?? undefined })),
  // A set's versions in any project (versions.py), and one made the current again.
  versions: (project: string, name: string): Promise<Answer<"getFrameSetVersions">> => getJson("/framesets/versions" + query({ project, name })),
  makeCurrent: (project: string, name: string, n: number): Promise<Answer<"makeFrameSetVersionCurrent">> =>
    postJson(`/framesets/versions/${n}/current` + query({ project, name }), {}),
  // What each version takes on disk and why it stays, and some of them removed (all or none).
  versionSpace: (project: string, name: string): Promise<Answer<"getFrameSetVersionSpace">> =>
    getJson("/framesets/versions/space" + query({ project, name })),
  forgetVersions: (project: string, name: string, numbers: number[]): Promise<Answer<"forgetFrameSetVersions">> =>
    postJson("/framesets/versions/forget" + query({ project, name }), { numbers }),
};

// The ctrl+K palette: projects, catalog names, frame sets, library and prompts that fit `q`.
export const search = (q: string, { limit }: { limit?: number } = {}): Promise<Answer<"search">> => getJson("/search.json" + query({ q, limit }));

// The levels place: every catalog area as a level, one level to edit, and a new one.
// A layer's scroll is a background's field, saved with `catalog.backgrounds.save`.
// The open game's boards: the list (each change answers it again), one board read and written
// whole by its id, and a picture to put on one: {source, w, h, name}.
// Vector drawings by their content (lib/vectors.js loads and stores them).
export const vectors = {
  read: (ref: string): Promise<Answer<"readVector">> => getJson(`/vectors/${encodeURIComponent(ref)}`),
  store: (body: BodyOf<"storeVector">): Promise<Answer<"storeVector">> => postJson("/vectors", body),
};

const chatPath = (id: string): string => `/board/boards/${encodeURIComponent(id)}/chat`;

export const board = {
  boards: (): Promise<Answer<"listBoards">> => getJson("/board/boards"),
  create: (body: BodyOf<"newBoard">): Promise<Answer<"newBoard">> => postJson("/board/boards", body),
  open: (id: string): Promise<Answer<"openBoard">> => sendJson("PUT", "/board/boards/active", { id }),
  rename: (id: string, name: string): Promise<Answer<"renameBoard">> => sendJson("PATCH", `/board/boards/${encodeURIComponent(id)}`, { name }),
  remove: (id: string): Promise<Answer<"removeBoard">> => sendJson("DELETE", `/board/boards/${encodeURIComponent(id)}`),
  bringBack: (id: string): Promise<Answer<"bringBackBoard">> => postJson(`/board/boards/${encodeURIComponent(id)}/bring-back`, {}),
  read: (id: string): Promise<Answer<"getBoardById">> => getJson(`/board/boards/${encodeURIComponent(id)}.json`),
  // Changes as operations (lib/sync/), applied to the board as it is when they arrive.
  change: (id: string, body: BodyOf<"changeBoardById">): Promise<Answer<"changeBoardById">> => sendJson("PATCH", `/board/boards/${encodeURIComponent(id)}.json`, body),
  picture: (body: BodyOf<"chooseBoardPicture">): Promise<Answer<"chooseBoardPicture">> => postJson("/board/picture", body),
  pictureUrl: (ref: string): string => addressOf("/board/picture/" + encodeURIComponent(ref)),
  // A board's chat: its model changes the board with the agent tools (docs/spec/agent-tools.md).
  chat: {
    read: (id: string): Promise<Answer<"readBoardChat">> => getJson(chatPath(id)),
    talk: (id: string, body: BodyOf<"talkToBoardChat">, progressId?: ProgressId): Promise<Answer<"talkToBoardChat">> =>
      postJson(chatPath(id), body, watching(progressId)),
    clear: (id: string): Promise<Answer<"clearBoardChat">> => sendJson("DELETE", chatPath(id)),
    askFirst: (id: string, on: boolean): Promise<Answer<"setBoardChatAskFirst">> => sendJson("PUT", chatPath(id) + "/ask-first", { on }),
    model: (id: string, model: BodyOf<"setBoardChatModel">["model"]): Promise<Answer<"setBoardChatModel">> => sendJson("PUT", chatPath(id) + "/model", { model }),
    apply: (id: string, keep: string[]): Promise<Answer<"applyBoardChatProposal">> => postJson(chatPath(id) + "/apply", { keep }),
    discard: (id: string): Promise<Answer<"discardBoardChatProposal">> => sendJson("DELETE", chatPath(id) + "/proposal"),
  },
  // A board as one zip: "board" (board.json and its pictures, to bring back) or "markdown".
  exportZip: (id: string, format = "board"): Promise<Blob> => getBlob(`/board/boards/${encodeURIComponent(id)}/export?format=${format}`),
  importZip: (name: string, data: string): Promise<Answer<"importBoard">> => postJson("/board/boards/import", { name, data }),
};

// The agent tools as a model is offered them (docs/spec/agent-tools.md); a chat's rows are
// worded from them (lib/agent_tools.ts).
export const agent = {
  // The chat's list: also the tools only a chat's turn is given (web_search).
  tools: (): Promise<Answer<"listAgentTools">> => getJson("/agent/tools?for=chat"),
  // What agents did (docs/adr/0001): each board chat and each MCP agent's calls, a session each.
  sessions: (params: Record<string, QueryValue> = {}): Promise<Answer<"listAgentSessions">> => getJson("/agent/sessions.json" + query(params)),
  session: (id: string): Promise<Answer<"getAgentSession">> => getJson(`/agent/sessions/${encodeURIComponent(id)}.json`),
  forget: (id: string): Promise<Answer<"forgetAgentSession">> => sendJson("DELETE", `/agent/sessions/${encodeURIComponent(id)}`),
};

export const levels = {
  overview: (): Promise<Answer<"getLevelsOverview">> => getJson("/levels/overview.json"),
  level: (area: string): Promise<Answer<"getLevel">> => getJson("/levels/level.json" + query({ area })),
  save: (body: BodyOf<"saveLevel">): Promise<Answer<"saveLevel">> => postJson("/levels/save", body),
  make: (body: BodyOf<"newLevel">): Promise<Answer<"newLevel">> => postJson("/levels/new", body),
  // The engines a level (Godot, Tiled, JSON) or a game export's sheets (Godot, Unity) are written for.
  engines: (writes: "level" | "sheet" = "level"): Promise<Answer<"listLevelEngines">> =>
    getJson("/levels/engines.json" + query({ writes })),
  // Into a game with an engine: what a write would do to each file, and the write (`conflicts`: keep
  // or replace a file changed there). A save with the live link on also writes, and says so as `exported`.
  exportPlan: (body: BodyOf<"planLevelExport">): Promise<Answer<"planLevelExport">> => postJson("/levels/export/plan", body),
  // What the level loads in memory, biggest first, against its budget.
  budget: (area: string): Promise<Answer<"getLevelBudget">> => getJson("/levels/budget.json" + query({ area })),
  // A layer's picture: whether its edges meet, and mending them into a new library picture.
  seam: (background: string): Promise<Answer<"getLevelSeam">> => getJson("/levels/seam.json" + query({ background })),
  mend: (body: BodyOf<"mendLevelSeam">): Promise<Answer<"mendLevelSeam">> => postJson("/levels/mend", body),
  // One picture through a workflow that answers layers; each comes back as a library picture.
  splitState: (): Promise<Answer<"getLevelSplitState">> => getJson("/levels/split.json"),
  split: (body: BodyOf<"splitLevelPicture">, progressId?: ProgressId, signal?: AbortSignal): Promise<Answer<"splitLevelPicture">> => postJson("/levels/split", body, watching(progressId), signal),
  // A picture to place (a prop, a background layer) as a library entry: {entry_id, w, h, name}.
  picture: (body: BodyOf<"chooseLevelPicture">): Promise<Answer<"chooseLevelPicture">> => postJson("/levels/picture", body),
  export: (body: BodyOf<"exportLevel">): Promise<Answer<"exportLevel">> => postJson("/levels/export", body),
};

// The disk place: what every project takes, and the prune plan (rules and their items).
// `prune` takes `{project, rule, key}` items, as the plan lists them.
// The story place: the outline, one quest's card, the map; a save, remove and reorder per kind.
export const story = {
  overview: (): Promise<Answer<"getStoryOverview">> => getJson("/story/overview.json"),
  quest: (quest: string): Promise<Answer<"getQuest">> => getJson("/story/quest.json" + query({ quest })),
  map: (): Promise<Answer<"getStoryMap">> => getJson("/story/map.json"),
  // Where one character is in the story: the catalog's *story* view of it.
  character: (character: string): Promise<Answer<"getCharacterStory">> => getJson("/story/character.json" + query({ character })),
  acts: {
    save: (body: BodyOf<"saveAct">): Promise<Answer<"saveAct">> => postJson("/story/acts/save", body),
    remove: (id: string): Promise<Answer<"removeAct">> => postJson("/story/acts/remove", { id }),
    reorder: (ids: string[]): Promise<Answer<"reorderActs">> => postJson("/story/acts/reorder", { ids }),
  },
  quests: {
    save: (body: BodyOf<"saveQuest">): Promise<Answer<"saveQuest">> => postJson("/story/quests/save", body),
    remove: (id: string): Promise<Answer<"removeQuest">> => postJson("/story/quests/remove", { id }),
    // {act_id, ids}
    reorder: (body: BodyOf<"reorderQuests">): Promise<Answer<"reorderQuests">> => postJson("/story/quests/reorder", body),
  },
  steps: {
    save: (body: BodyOf<"saveQuestStep">): Promise<Answer<"saveQuestStep">> => postJson("/story/steps/save", body),
    remove: (id: string): Promise<Answer<"removeQuestStep">> => postJson("/story/steps/remove", { id }),
    // {quest_id, ids}
    reorder: (body: BodyOf<"reorderQuestSteps">): Promise<Answer<"reorderQuestSteps">> => postJson("/story/steps/reorder", body),
    // Steps the writer's model wrote from a few sentences; nothing is saved.
    fromSentence: (body: BodyOf<"stepsFromSentence">, signal?: AbortSignal): Promise<Answer<"stepsFromSentence">> => postJson("/story/steps/from-sentence", body, undefined, signal),
  },
  relations: {
    save: (body: BodyOf<"saveQuestRelation">): Promise<Answer<"saveQuestRelation">> => postJson("/story/relations/save", body),
    remove: (id: string): Promise<Answer<"removeQuestRelation">> => postJson("/story/relations/remove", { id }),
  },
  dialog: (dialog: string): Promise<Answer<"getDialog">> => getJson("/story/dialog.json" + query({ dialog })),
  dialogs: {
    save: (body: BodyOf<"saveDialog">): Promise<Answer<"saveDialog">> => postJson("/story/dialogs/save", body),
    remove: (id: string): Promise<Answer<"removeDialog">> => postJson("/story/dialogs/remove", { id }),
  },
  lines: {
    // {id?, dialog_id?, after?, text?, map_x?, map_y?}: a row of the screenplay, read on the server.
    save: (body: BodyOf<"saveDialogLine">): Promise<Answer<"saveDialogLine">> => postJson("/story/lines/save", body),
    remove: (id: string): Promise<Answer<"removeDialogLine">> => postJson("/story/lines/remove", { id }),
    // {dialog_id, ids}
    reorder: (body: BodyOf<"reorderDialogLines">): Promise<Answer<"reorderDialogLines">> => postJson("/story/lines/reorder", body),
  },
};

export const disk = {
  overview: (): Promise<Answer<"getDiskOverview">> => getJson("/disk/overview.json"),
  // `knobs` are the rules' knobs by their id ({keep: 2}): the plan and the prune are asked with the same.
  plan: (project: string | null, knobs: Record<string, number> = {}): Promise<Answer<"getPrunePlan">> =>
    getJson("/disk/prune-plan" + query({ project, ...knobs })),
  prune: (items: BodyOf<"pruneIntermediates">["items"], knobs: Record<string, number> = {}): Promise<Answer<"pruneIntermediates">> =>
    postJson("/disk/prune", { items, knobs }),
};

type GapFilter = { scope?: string | null; priority?: string | null; status?: string[] };

export const catalog = {
  read: (): Promise<Answer<"getCatalog">> => getJson("/catalog.json"),
  // What removing a character or an area takes with it and leaves without it: every remove dialog's table.
  removal: (kind: Answer<"getCatalogRemoval">["kind"], id: string): Promise<Answer<"getCatalogRemoval">> =>
    getJson("/catalog/removal" + query({ kind, id })),
  // The matrix: a row per character, a cell per animation type.
  coverage: (): Promise<Answer<"getCatalogCoverage">> => getJson("/catalog/coverage.json"),
  // The catalog and its matrix, read together: what the catalog place and the board's cards draw from.
  withCoverage: (): Promise<{ data: Answer<"getCatalog">; matrix: Answer<"getCatalogCoverage"> }> =>
    Promise.all([getJson<Answer<"getCatalog">>("/catalog.json"), getJson<Answer<"getCatalogCoverage">>("/catalog/coverage.json")]).then(([data, matrix]) => ({ data, matrix })),
  // `status` may be several; `scope` is project, character:<id>, area:<id> or assets.
  gaps: ({ scope, priority, status = [] }: GapFilter = {}): Promise<Answer<"getGaps">> =>
    getJson("/catalog/gaps.json" + query({ scope, priority }) +
      status.map((name, i) => `${i || scope || priority ? "&" : "?"}status=${encodeURIComponent(name)}`).join("")),
  // Every known project's frame sets, for a link: the catalog is shared, so any project's set will do.
  framesets: (): Promise<Answer<"getCatalogFramesets">> => getJson("/catalog/framesets.json"),
  // The catalog character the open frame set belongs to and the height it stands at.
  standing: (): Promise<Answer<"getStandingHeight">> => getJson("/catalog/standing.json"),
  history: (kind: string, id: string): Promise<Answer<"getCatalogHistory">> => getJson("/catalog/history.json" + query({ kind, id })),
  // The hand-off as a file: format md|csv, group character|area|none, include gaps|all.
  exportFile: (params: Record<string, QueryValue>): Promise<Blob> => getBlob("/catalog/export" + query(params)),
  // Game assets: the sheets an export would write (nothing is written), and the export. The body is
  // engine, folder, pattern, which, frame_data, manifest, hold_drift, replace and the ticked `only`.
  gamePlan: (body: BodyOf<"planGameExport">): Promise<Answer<"planGameExport">> => postJson("/catalog/export/game/plan", body),
  // The files that export put in the game's folder, with the models they came from (game › licences).
  gameLicences: (body: BodyOf<"checkGameLicences">): Promise<Answer<"checkGameLicences">> => postJson("/catalog/export/game/licences", body),
  gameExport: (body: BodyOf<"exportGameAssets">): Promise<Answer<"exportGameAssets">> => postJson("/catalog/export/game", body),
  // A game in a Godot project: its project and art folder, what a sync would write (nothing is
  // written), and the sync, the sheets and every level into the art folder.
  godot: {
    read: (): Promise<Answer<"readGodotGame">> => getJson("/catalog/export/godot.json"),
    art: (art: string): Promise<Answer<"saveGodotArt">> => postJson("/catalog/export/godot/art", { art }),
    plan: (): Promise<Answer<"planGodotSync">> => postJson("/catalog/export/godot/plan", {}),
    sync: (): Promise<Answer<"syncGodot">> => postJson("/catalog/export/godot", {}),
  },
  dump: (): Promise<Answer<"dumpCatalog">> => getJson("/catalog/dump"),
  restore: (document: BodyOf<"restoreCatalog">, overwrite = false): Promise<Answer<"restoreCatalog">> =>
    postJson("/catalog/restore", document, overwrite ? { "X-Overwrite": "1" } : undefined),
  // How the game is seen: { view: "side" | "top_down" | "isometric" | null }.
  game: (body: BodyOf<"saveGame">): Promise<Answer<"saveGame">> => postJson("/catalog/game", body),
  animTypes: {
    ...entity<"saveAnimationType", "removeAnimationType">("anim-types"),
    reorder: (ids: string[]): Promise<Answer<"reorderAnimationTypes">> => postJson("/catalog/anim-types/reorder", { ids }),
  },
  templates: entity<"saveTemplate", "removeTemplate">("templates"),
  characters: {
    ...entity<"saveCharacter", "removeCharacter">("characters"),
    // How tall the character stands in each frame set its animations link to (measured).
    sizes: (id: string): Promise<Answer<"getCharacterSizes">> => getJson(`/catalog/characters/${encodeURIComponent(id)}/sizes.json`),
    // How tall it stands in its portrait, measured (a height before any frame set is linked).
    portraitHeight: (id: string): Promise<Answer<"getCharacterPortraitHeight">> => getJson(`/catalog/characters/${encodeURIComponent(id)}/portrait-height.json`),
    // Renders (kept in the library on the way) or library entries made into a character.
    fromImages: (body: BodyOf<"characterFromImages">): Promise<Answer<"characterFromImages">> => postJson("/catalog/characters/from-images", body),
    // Renders (kept in the library on the way) put after a character's references.
    addReferences: (body: BodyOf<"addCharacterReferences">): Promise<Answer<"addCharacterReferences">> => postJson("/catalog/characters/add-references", body),
    // What some pictures of a character's gallery are (reference, promotional, concept), or their caption.
    updateRefs: (body: BodyOf<"updateCharacterRefs">): Promise<Answer<"updateCharacterRefs">> => postJson("/catalog/characters/refs/update", body),
    // generate… on a character's sounds: a new generate tab with the action's sound prompt.
    soundTab: (body: BodyOf<"openCharacterSoundTab">): Promise<Answer<"openCharacterSoundTab">> => postJson("/catalog/characters/sound-tab", body),
    // An item in one of a character's slots (a base's or a variation's; none empties it).
    item: (body: BodyOf<"saveCharacterItem">): Promise<Answer<"saveCharacterItem">> => postJson("/catalog/characters/items/save", body),
    // A new variation of a base, owning the types named and following the rest.
    variation: (body: BodyOf<"makeVariation">): Promise<Answer<"makeVariation">> => postJson("/catalog/characters/variation", body),
  },
  // A tie between two characters ("from is to's label"); one per ordered pair, a tie both ways
  // the only one of its reverse pair too. The board shows them between character cards.
  relations: entity<"saveCharacterRelation", "removeCharacterRelation">("relations"),
  applyTemplate: (body: BodyOf<"applyTemplate">): Promise<Answer<"applyTemplate">> => postJson("/catalog/apply-template", body),
  setRequirement: (body: BodyOf<"setRequirement">): Promise<Answer<"setRequirement">> => postJson("/catalog/requirements/set", body),
  animations: {
    ...entity<"saveCatalogAnimation", "removeCatalogAnimation">("animations"),
    // A library sheet and one of its animations (or an animation file) as an anim type's, for the
    // directions named (409 when a slot has another).
    assign: (body: BodyOf<"assignCatalogAnimation">): Promise<Answer<"assignCatalogAnimation">> => postJson("/catalog/animations/assign", body),
    // A library sheet's named animations: name, count, ms of one pass, loop.
    ofSheet: (entryId: string): Promise<Answer<"getCatalogSheetAnimations">> => getJson(`/catalog/sheet-animations?entry_id=${encodeURIComponent(entryId)}`),
    // What a library sheet or animation file plays, for a place that draws it live (a picture on
    // a board): a sheet's `animation` (its first when left out), cut from its picture.
    played: (entryId: string, animation?: string): Promise<Answer<"getCatalogPlayed">> =>
      getJson(`/catalog/played${query({ entry_id: entryId, animation })}`),
  },
  scenes: entity<"saveCatalogScene", "removeCatalogScene">("scenes"),
  // The game's slots a character fills (main hand, head, shoulders, outfit...), edited in Setup.
  itemSlots: entity<"saveItemSlot", "removeItemSlot">("item-slots"),
  areas: entity<"saveArea", "removeArea">("areas"),
  layerPresets: {
    ...entity<"saveLayerPreset", "removeLayerPreset">("layer-presets"),
    apply: (body: BodyOf<"applyLayerPreset">): Promise<Answer<"applyLayerPreset">> => postJson("/catalog/layer-presets/apply", body),
  },
  tagRules: {
    ...entity<"saveTagRule", "removeTagRule">("tag-rules"),
    apply: (): Promise<Answer<"applyTagRules">> => postJson("/catalog/tag-rules/apply", {}),
  },
  backgrounds: {
    ...entity<"saveBackground", "removeBackground">("backgrounds"),
    // A picture (kept in the library on the way) made a background, in an area or a new one.
    fromImages: (body: BodyOf<"backgroundFromImages">): Promise<Answer<"backgroundFromImages">> => postJson("/catalog/backgrounds/from-images", body),
  },
  assetTypes: entity<"saveAssetType", "removeAssetType">("asset-types"),
  assets: {
    ...entity<"saveAsset", "removeAsset">("assets"),
    // A picture (kept in the library on the way) made an asset, its source.
    fromImages: (body: BodyOf<"assetFromImages">): Promise<Answer<"assetFromImages">> => postJson("/catalog/assets/from-images", body),
  },
};
