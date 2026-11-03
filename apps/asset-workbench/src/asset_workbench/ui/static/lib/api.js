// @ts-check
"use strict";

// The wire: how the page talks (JSON in, JSON out, a ServerError carrying the
// server's Error on a no), and every route the server answers, named by the
// surface it belongs to so no stage spells a path of its own.

// A no from the server: `message` is its English sentence, `code` what went wrong
// as a stable word, `params` the values the sentence is built from, `errors` the
// problems behind it (each bad field of a refused body). docs/spec/errors.md.
export class ServerError extends Error {
  /** @param {number} status @param {Partial<Schema<"Error">>} body */
  constructor(status, body) {
    super(body.message || `HTTP ${status}`);
    this.name = "ServerError";
    this.status = status;
    this.code = body.code || "unknown";
    /** @type {Record<string, unknown>} */
    this.params = body.params || {};
    /** @type {Schema<"SubError">[]} */
    this.errors = body.errors || [];
  }
}

/** @param {Response} response */
export async function failure(response) {
  const data = await response.json().catch(() => ({}));
  return new ServerError(response.status, { ...data, message: data.message || response.statusText });
}

export async function getJson(url, headers) {
  const response = await fetch(url, headers ? { headers } : undefined);
  if (!response.ok) throw await failure(response);
  return response.json();
}

async function post(url, payload, headers = {}) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await failure(response);
  return response;
}

export async function postJson(url, payload, headers) {
  return (await post(url, payload, headers)).json();
}

async function sendJson(method, url, payload) {
  const response = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: payload === undefined ? undefined : JSON.stringify(payload),
  });
  if (!response.ok) throw await failure(response);
  return response.json();
}

// A POST whose answer is a file (a zip), not JSON.
async function postBlob(url, payload) {
  return (await post(url, payload)).blob();
}

// A GET whose answer is a file the page offers for download, or a picture.
export async function getBlob(url) {
  const response = await fetch(url);
  if (!response.ok) throw await failure(response);
  return response.blob();
}

function watching(progressId) {
  return progressId ? { "X-Progress-Id": progressId } : {};
}

// "?a=1&b=x" from an object, leaving out what is null or undefined; "" when nothing is left.
export function query(params) {
  const pairs = Object.entries(params)
    .filter(([, value]) => value != null)
    .map(([name, value]) => [name, String(value)]);
  return pairs.length ? "?" + new URLSearchParams(pairs) : "";
}

// ---- the routes ------------------------------------------------------------

/** @returns {Promise<Answer<"getProjectState">>} */
export const state = () => getJson("/state.json");
/** @returns {Promise<Answer<"listEvents">>} */
export const events = () => getJson("/events.json");
// The audit trail the log dock shows: pages of it, newest first, and the live tail (server-sent
// events, one `entry` event per entry written after `afterId`, or from now on without one).
export const audit = {
  /** @returns {Promise<Answer<"listAudit">>} */
  list: (params = {}) => getJson("/audit.json" + query(params)),
  /** @returns {Promise<Answer<"auditTokens">>} */
  tokens: (params = {}) => getJson("/audit/tokens.json" + query(params)),
  stream: (afterId) => new EventSource("/audit/stream" + query({ after_id: afterId })),
};
/** @returns {Promise<Answer<"getProgress">>} */
export const progress = (id) => getJson("/progress/" + encodeURIComponent(id));
export const cancelJob = (id) => postJson("/progress/" + encodeURIComponent(id) + "/cancel", {});
// pick is "folder" (dirs only) or "workflow" (dirs + .json presets).
/** @returns {Promise<Answer<"browseFolder">>} */
export const browse = (path, pick) => getJson("/browse" + query({ path, pick }));

let openedProject = null;
// Waited on before the server opens another project: what was chosen in this one goes first.
let beforeChange = () => Promise.resolve();
export const beforeProjectChange = (fn) => { beforeChange = fn; };

export const projects = {
  /** @returns {Promise<Answer<"listProjects">>} */
  list: () => getJson("/projects.json"),
  // What each saved project holds, by id: counts, milestones and how many previews exist.
  /** @returns {Promise<Answer<"summarizeProjects">>} */
  summaries: () => getJson("/projects/summaries.json"),
  // What was done on each recent day across the saved projects: counts by kind, and which projects.
  /** @returns {Promise<Answer<"projectActivity">>} */
  activity: (days) => getJson(`/projects/activity.json${query({ days })}`),
  // The prompts a saved project holds, read from its folder (it need not be open).
  previewUrl: (id, index, w, v) =>
    `/projects/${encodeURIComponent(id)}/preview/${index}${query({ w, v })}`,
  /** @returns {Promise<Answer<"openProject">>} */
  open: (id) => beforeChange().then(() => postJson("/projects/open", { id }))
    .then((data) => { openedProject = id; return data; }),
  // The project the page last opened, so something applied on leaving a step can tell the
  // project is still the one it was made in (the server writes to whichever is open).
  opened: () => openedProject,
  // `extra` carries a closed project's label and output folder when it is brought back.
  /** @returns {Promise<Answer<"addProject">>} */
  add: (path, extra = {}) => postJson("/projects/add", { path, ...extra }),
  /** @returns {Promise<Answer<"listClosedProjects">>} */
  closed: () => getJson("/projects/closed.json"),
  /** @returns {Promise<Answer<"removeProject">>} */
  remove: (id) => postJson("/projects/remove", { id }),
  openPath: (path, extra) =>
    projects.add(path, extra).then((entry) =>
      projects.open(entry.id).then((data) => [data, entry.id])
    ),
};

// An edit still on its way (the prompts step applies what was changed as it is left); a read
// waits for it, so the next step never shows the list from before.
let promptsEdit = Promise.resolve();

// The open game's sources: its folder, and the footage folders it reads frames from.
export const sources = {
  /** @returns {Promise<Answer<"listSources">>} */
  list: () => getJson("/sources.json"),
  /** @returns {Promise<Answer<"addSource">>} */
  add: (path, extra = {}) => postJson("/sources/add", { path, ...extra }),
  /** @returns {Promise<Answer<"removeSource">>} */
  remove: (id) => postJson("/sources/remove", { id }),
};

// Projects become games, once: what each would become, and making it so.
export const games = {
  /** @returns {Promise<Answer<"proposeGameMerge">>} */
  proposal: () => getJson("/games/merge.json"),
  /** @returns {Promise<Answer<"mergeGames">>} */
  merge: (becomes, restTo = null) => postJson("/games/merge", { becomes, rest_to: restTo }),
  // Another game's library and prompts, to copy from into the open one.
  library: (id, q = "") => getJson(`/games/${encodeURIComponent(id)}/library.json${query({ q: q || undefined })}`),
  libraryThumb: (id, entry, w = 200) => `/games/${encodeURIComponent(id)}/library/thumb/${encodeURIComponent(entry)}?w=${w}`,
  /** @returns {Promise<Answer<"copyLibraryEntries">>} */
  copyLibrary: (id, ids) => postJson("/library/copy", { game: id, ids }),
  prompts: (id, q = "") => getJson(`/games/${encodeURIComponent(id)}/prompts.json${query({ q: q || undefined })}`),
  /** @returns {Promise<Answer<"copyLibraryPrompts">>} */
  copyPrompts: (id, ids) => postJson("/prompt-library/copy", { game: id, ids }),
};

export const prompts = {
  /** @returns {Promise<Answer<"getPrompts">>} */
  read: () => promptsEdit.catch(() => {}).then(() => getJson("/prompts.json")),
  /** @returns {Promise<Answer<"writePrompts">>} */
  generate: (body, progressId) => postJson("/prompts/generate", body, watching(progressId)),
  // Clip prompts for a picture-to-video pipeline: one per render, each keeping its render as `source`.
  /** @returns {Promise<Answer<"writeClipPrompts">>} */
  fromSources: (body, progressId) => postJson("/prompts/from-sources", body, watching(progressId)),
  // One clip prompt from what a picture shows (`still`) and what should move (`note`), not added to the batch.
  /** @returns {Promise<Answer<"draftMotionPrompt">>} */
  motion: (body) => postJson("/prompts/motion", body),
  // `image` is the picture the batch was made from; left undefined it is not sent, so the server keeps it.
  /** @returns {Promise<Answer<"editPrompts">>} */
  edit: (rows, image) => (promptsEdit = postJson("/prompts/edit", { prompts: rows, image })),
  /** @returns {Promise<Answer<"savePrompts">>} */
  save: () => postJson("/prompts/save", {}),
  // The batch as a prompts.json file, for forge-prompts and comfy-batch to read.
  exportFile: () => getBlob("/prompts/export"),
  // The improve step of the refine loop: a better prompt from what its renders showed.
  /** @returns {Promise<Answer<"improvePrompt">>} */
  refine: (body, progressId) => postJson("/prompts/refine", body, watching(progressId)),
  // One prompt with only the change asked for made; `turns` is the thread so far.
  /** @returns {Promise<Answer<"chatEditPrompt">>} */
  chatEdit: (body, progressId) => postJson("/prompts/chat-edit", body, watching(progressId)),
  // The copy of that picture kept in the project, by its `references/<name>` path.
  referenceUrl: (file, w) => `/prompts/reference/${encodeURIComponent(String(file).split("/").pop() ?? "")}/thumb${query({ w })}`,
};

// The refine loops of the active project, which run on the server (state/refine.js watches them).
export const refine = {
  /** @returns {Promise<Answer<"listRefineLoops">>} */
  list: () => getJson("/refine"),
  /** @returns {Promise<Answer<"runRefine">>} */
  run: (body) => postJson("/refine/run", body),
  /** @returns {Promise<Answer<"stopRefine">>} */
  stop: (id) => postJson("/refine/stop", { id }),
  /** @returns {Promise<Answer<"resumeRefine">>} */
  resume: (id) => postJson("/refine/resume", { id }),
  /** @returns {Promise<Answer<"discardRefine">>} */
  discard: (id) => postJson("/refine/discard", { id }),
  /** @returns {Promise<Answer<"improveRefineAgain">>} */
  improveAgain: (body) => postJson("/refine/improve-again", body),
};

// The open project's render line, run on the server one render at a time. `kind` is which
// render (queue, retry, more, prompts) and `body` what POST /generate/{kind} takes; `id` is
// the page's own, which is also the render's progress id.
const renderPath = (id) => "/renders/" + encodeURIComponent(id);
export const renders = {
  /** @returns {Promise<Answer<"getRenderLine">>} */
  line: () => getJson("/renders"),
  /** @returns {Promise<Answer<"submitRender">>} */
  submit: (kind, body, label, id) => postJson("/renders", { kind, body, label, id }),
  // One queue render per combination of the axes' values: [{node, widget, label, values}].
  /** @returns {Promise<Answer<"submitSweep">>} */
  sweep: (body, axes) => postJson("/renders/sweep", { body, axes }),
  remove: (id) => sendJson("DELETE", renderPath(id)),
  /** @returns {Promise<Answer<"pauseRenders">>} */
  pause: () => postJson("/renders/pause", {}),
  /** @returns {Promise<Answer<"resumeRenders">>} */
  resume: () => postJson("/renders/resume", {}),
  // The running render and, with `clear`, everything waiting; `now` interrupts ComfyUI.
  /** @returns {Promise<Answer<"stopRenders">>} */
  stop: ({ now = true, clear = true } = {}) => postJson("/renders/stop", { now, clear }),
  stopOne: (id, now) => postJson(renderPath(id) + "/stop", { now }),
  // Hold, release or stop one prompt of the running render.
  prompt: (id, promptIndex, action) => postJson(`${renderPath(id)}/prompts/${promptIndex}/${action}`, {}),
};

export const generate = {
  /** @returns {Promise<Answer<"listWorkflows">>} */
  workflows: () => getJson("/generate/workflows"),
  /** @returns {Promise<Answer<"checkWorkflows">>} */
  compat: () => getJson("/generate/compat"),
  /** @returns {Promise<Answer<"importWorkflow">>} */
  importWorkflow: (path, scope = "global") => postJson("/generate/import", { path, scope }),
  removeWorkflow: (ref) => sendJson("DELETE", `/generate/workflows${query({ ref })}`),
  /** @returns {Promise<Answer<"getPipeline">>} */
  pipeline: () => getJson("/generate/pipeline"),
  /** @returns {Promise<Answer<"setPipeline">>} */
  setPipeline: (pipeline) => sendJson("PUT", "/generate/pipeline", { pipeline }),
  // The generate place's tabs, each its own pipeline and prompts; the steps act on the active one.
  /** @returns {Promise<Answer<"getGenerateTabs">>} */
  tabs: () => getJson("/generate/tabs"),
  /** @returns {Promise<Answer<"newGenerateTab">>} */
  newTab: (start, { pipeline = null, prompts = null } = {}) => postJson("/generate/tabs", { start, pipeline, prompts }),
  /** @returns {Promise<Answer<"openGenerateTab">>} */
  openTab: (id) => sendJson("PUT", "/generate/tabs/active", { id }),
  closeTab: (id) => sendJson("DELETE", `/generate/tabs/${encodeURIComponent(id)}`),
  reopenTab: (id) => postJson(`/generate/tabs/${encodeURIComponent(id)}/reopen`, {}),
  renameTab: (id, name) => sendJson("PUT", `/generate/tabs/${encodeURIComponent(id)}/name`, { name }),
  copyPrompts: (id, prompts) => postJson(`/generate/tabs/${encodeURIComponent(id)}/prompts`, { prompts }),
  /** @returns {Promise<Answer<"setWorkflowKind">>} */
  setKind: (ref, kind) => sendJson("PUT", "/generate/workflows/kind", { ref, kind }),
  params: (workflow) => getJson(`/generate/params${query({ workflow })}`),
  sources: (workflow) => getJson(`/generate/sources${query({ workflow })}`),
  // A source picture that is not a render, kept in the project: {upload: {name, data}} or {library_id}.
  // Answers {id: "ref:<name>", file, label, from}.
  /** @returns {Promise<Answer<"keepSource">>} */
  keepSource: (body) => postJson("/generate/sources/keep", body),
  // A kept source held in the gallery too; answers {image}.
  /** @returns {Promise<Answer<"sourceToGallery">>} */
  sourceToGallery: (id, label) => postJson("/generate/sources/to-gallery", { id, label }),
  /** @returns {Promise<Answer<"paletteFromImage">>} */
  paletteFrom: (imageId, colors) => postJson("/generate/palette/extract", { image_id: imageId, colors }),
  // A video pipeline's own knobs (size, length, frame rate, steps), where its graph holds them.
  knobs: (workflow) => getJson(`/generate/knobs${query({ workflow })}`),
  /** @returns {Promise<Answer<"listRenders">>} */
  images: () => getJson("/generate/images.json"),
  // Each picture's border: how much is off its main colour, and whether that is busy.
  /** @returns {Promise<Answer<"checkBackgrounds">>} */
  backgrounds: () => getJson("/generate/backgrounds.json"),
  /** @returns {Promise<Answer<"render">>} */
  queue: (body, progressId) => postJson("/generate/queue", body, watching(progressId)),
  /** @returns {Promise<Answer<"retryRenders">>} */
  retry: (body, progressId) => postJson("/generate/retry", body, watching(progressId)),
  // More images from one image's prompt, with fresh seeds, rendered as the last render was.
  /** @returns {Promise<Answer<"renderMoreLikeThis">>} */
  more: (body, progressId) => postJson("/generate/more", body, watching(progressId)),
  // Which prompts have renders, which were edited since, and how they were last rendered.
  /** @returns {Promise<Answer<"getCoverage">>} */
  coverage: () => getJson("/generate/coverage.json"),
  // Only some prompts, by number, rendered the way the last render was.
  /** @returns {Promise<Answer<"renderPrompts">>} */
  prompts: (body, progressId) => postJson("/generate/prompts", body, watching(progressId)),
  // Which of these renders do not look like the same character as the rest.
  /** @returns {Promise<Answer<"checkRenderLikeness">>} */
  likeness: (body, progressId) => postJson("/generate/likeness", body, watching(progressId)),
  thumbUrl: (id, w) => `/generate/thumb/${id}${query({ w })}`,
  imageUrl: (id) => `/generate/image/${id}`,
  // A track's waveform as `{peaks, seconds}`, `bars` loudnesses.
  peaks: (id, bars) => getJson(`/generate/peaks/${id}${query({ bars })}`),
  // A clip's frame count, rate and size, and one of its frames (the clip player's strip).
  clip: (id) => getJson(`/generate/clip/${id}`),
  frameUrl: (id, at, w) => `/generate/frame/${id}${query({ at, w })}`,
  /** @returns {Promise<Answer<"markRenders">>} */
  mark: (ids, change) => postJson("/generate/mark", { ids, ...change }),
  // Out of the gallery and off the disk; library copies stay.
  /** @returns {Promise<Answer<"deleteRenders">>} */
  remove: (ids) => postJson("/generate/delete", { ids }),
  exportZip: (ids) => postBlob("/generate/export", { ids }),
  // The chosen pictures on one PNG; `knobs` is { columns, tile, caption }.
  exportContact: (ids, knobs) => postBlob("/generate/export-contact", { ids, ...knobs }),
  /** @returns {Promise<Answer<"exportRendersToFolder">>} */
  exportFolder: (ids, folder) => postJson("/generate/export-folder", { ids, folder }),
};

// The open game's renders and kept files in one place, by review state (to_review, kept, dropped).
export const assets = {
  // `q` is the search text (state:review kind:still pipeline:flux seed:40..60 walk); every state
  // unless it names some. `sort` newest, oldest, starred or kept; `limit` pages the answer.
  /**
   * @param {string} [q]
   * @param {{ sort?: string, limit?: number, offset?: number }} [page]
   * @returns {Promise<Answer<"listAssets">>}
   */
  search: (q, { sort, limit, offset } = {}) => getJson(`/assets.json${query({
    q: q || null, sort: sort || null, limit, offset: offset || null,
  })}`),
  /** @returns {Promise<Answer<"assetsCounts">>} */
  facets: (q) => getJson(`/assets/facets${query({ q: q || null })}`),
  // Keep (saved to the library at once), drop, or send back to review.
  /** @returns {Promise<Answer<"setAssetState">>} */
  state: (ids, state, progressId) => postJson("/assets/state", { ids, state }, watching(progressId)),
  /** @returns {Promise<Answer<"markAssets">>} */
  mark: (ids, change) => postJson("/assets/mark", { ids, ...change }),
  /** @returns {Promise<Answer<"removeAssets">>} */
  remove: (ids) => postJson("/assets/remove", { ids }),
};

export const gallery = {
  // A render's asset has the render's id, so keeping one keeps (saves) it.
  /** @returns {Promise<Answer<"setAssetState">>} */
  keep: (id, keep) => assets.state([id], keep ? "kept" : "to_review"),
  /** @returns {Promise<Answer<"setAssetState">>} */
  keepAll: (ids, keep = true) => assets.state(ids, keep ? "kept" : "to_review"),
  // The "by look" groups: read the saved ones, group renders afresh, fold one into another.
  /** @returns {Promise<Answer<"getLooks">>} */
  looks: () => getJson("/gallery/looks"),
  /** @returns {Promise<Answer<"groupByLook">>} */
  group: (body, progressId) => postJson("/gallery/looks", body, watching(progressId)),
  /** @returns {Promise<Answer<"mergeLooks">>} */
  merge: (group, into) => postJson("/gallery/looks/merge", { group, into }),
  /** @returns {Promise<Answer<"renameLook">>} */
  rename: (group, tag) => postJson("/gallery/looks/rename", { group, tag }),
};

export const library = {
  /** @returns {Promise<Answer<"listLibrary">>} */
  list: () => getJson("/library.json"),
  // These renders into the library, apart from what is marked to keep: each one's entry, in order.
  /** @returns {Promise<Answer<"keepRendersInLibrary">>} */
  keep: (renderIds) => postJson("/library/keep", { render_ids: renderIds }),
  // `q` is the search text (tag:fox kind:sheet missing:yes walk), `sort` newest, oldest, starred or
  // kept; `limit` pages the answer, `total` is all matches.
  /**
   * @param {string} [q]
   * @param {{ sort?: string, limit?: number, offset?: number }} [page]
   * @returns {Promise<Answer<"listLibrary">>}
   */
  search: (q, { sort, limit, offset } = {}) => getJson(`/library.json${query({
    q: q || null, sort: sort || null, limit, offset: offset || null,
  })}`),
  // What the place counts: the whole library's kinds, projects, tags and missing files, and the
  // star and tag counts of what `q` matches.
  facets: (q) => getJson(`/library/facets${query({ q: q || null })}`),
  /** @returns {Promise<Answer<"removeLibraryEntry">>} */
  remove: (id) => postJson("/library/remove", { id }),
  /** @returns {Promise<Answer<"markLibrary">>} */
  mark: (ids, change) => postJson("/library/mark", { ids, ...change }),
  exportZip: (ids) => postBlob("/library/export", { ids }),
  /** @returns {Promise<Answer<"exportLibraryToFolder">>} */
  exportFolder: (ids, folder) => postJson("/library/export-folder", { ids, folder }),
  thumbUrl: (id, w) => `/library/thumb/${id}${query({ w })}`,
  imageUrl: (id) => `/library/image/${id}`,
  peaks: (id, bars) => getJson(`/library/peaks/${id}${query({ bars })}`),
  // Saved queries over the library's renders, each with how many it matches.
  /** @returns {Promise<Answer<"listLibraryCollections">>} */
  collections: () => getJson("/library-collections.json"),
  /** @returns {Promise<Answer<"saveLibraryCollection">>} */
  saveCollection: (name, q) => postJson("/library-collections/save", { name, query: q }),
  /** @returns {Promise<Answer<"removeLibraryCollection">>} */
  removeCollection: (id) => postJson("/library-collections/remove", { id }),
};

// What an item was made from and what was made from it. A render or frame set with no
// project is the open project's; a library entry has none.
export const lineage = {
  history: (kind, id, project) => getJson(`/lineage.json${query({ kind, id, project })}`),
  fileUrl: (kind, id, project) => `/lineage/file${query({ kind, id, project })}`,
};

// The game's saved prompts (not the images in `library`).
export const promptLibrary = {
  /** @returns {Promise<Answer<"listLibraryPrompts">>} */
  list: () => getJson("/prompt-library.json"),
  // `q` is the search text (tag:idle project:"fox girl" walk); `limit` pages the answer, `total` is all matches.
  // `parent` asks for the variations of one saved prompt, `roots` for the ones that are not variations.
  /**
   * @param {string} [q]
   * @param {{ limit?: number, offset?: number, parent?: string, roots?: boolean }} [page]
   * @returns {Promise<Answer<"listLibraryPrompts">>}
   */
  search: (q, { limit, offset, parent, roots } = {}) => getJson(`/prompt-library.json${query({
    q: q || null, limit, offset: offset || null, parent: parent || null, roots: roots ? "true" : null,
  })}`),
  /** @returns {Promise<Answer<"editPromptLibraryEntry">>} */
  edit: (id, prompt, label) => postJson("/prompt-library/edit", { id, prompt, label: label ?? null }),
  // The current text first, then the earlier ones newest first.
  versions: (id) => getJson(`/prompt-library/versions${query({ id })}`),
  /** @returns {Promise<Answer<"restorePromptVersion">>} */
  restore: (id, versionId) => postJson("/prompt-library/restore", { id, version_id: versionId }),
  /** @returns {Promise<Answer<"setPromptParent">>} */
  setParent: (id, parentId) => postJson("/prompt-library/parent", { id, parent_id: parentId || null }),
  /** @returns {Promise<Answer<"libraryFacets">>} */
  facets: () => getJson("/prompt-library/facets"),
  /** @returns {Promise<Answer<"listPromptSearches">>} */
  searches: () => getJson("/prompt-searches.json"),
  /** @returns {Promise<Answer<"savePromptSearch">>} */
  saveSearch: (name, q) => postJson("/prompt-searches/save", { name, query: q }),
  /** @returns {Promise<Answer<"removePromptSearch">>} */
  removeSearch: (id) => postJson("/prompt-searches/remove", { id }),
  /** @returns {Promise<Answer<"addLibraryPrompts">>} */
  add: (prompts) => postJson("/prompt-library/add", { prompts }),
  /** @returns {Promise<Answer<"tagLibraryPrompt">>} */
  tag: (id, change) => postJson("/prompt-library/tag", { id, ...change }),
  /** @returns {Promise<Answer<"removeLibraryPrompt">>} */
  remove: (id) => postJson("/prompt-library/remove", { id }),
  /** @returns {Promise<Answer<"listStyles">>} */
  styles: () => getJson("/prompt-styles.json"),
  /** @returns {Promise<Answer<"saveStyle">>} */
  saveStyle: (name, line) => postJson("/prompt-styles/save", { name, line }),
  /** @returns {Promise<Answer<"removeStyle">>} */
  removeStyle: (id) => postJson("/prompt-styles/remove", { id }),
};

// Reading a picture with a vision model: the questions, the pipeline, and the run.
export const describe = {
  /** @returns {Promise<Answer<"getDescribeState">>} */
  state: () => getJson("/describe.json"),
  /** @returns {Promise<Answer<"saveDescribePreset">>} */
  savePreset: (name, text, id) => postJson("/describe/presets", { name, text, id: id ?? null }),
  removePreset: (id) => sendJson("DELETE", `/describe/presets${query({ id })}`),
  /** @returns {Promise<Answer<"describePicture">>} */
  run: (body, progressId) => postJson("/prompts/describe", body, watching(progressId)),
};

// The open game's tags (the game place's tags tab): every tag with its counts per store, and
// renaming, merging and removing one everywhere; each change answers the vocabulary again.
export const tags = {
  /** @returns {Promise<Answer<"getTags">>} */
  vocabulary: () => getJson("/tags.json"),
  /** @returns {Promise<Answer<"newTag">>} */
  make: (tag) => postJson("/tags/new", { tag }),
  /** @returns {Promise<Answer<"renameTag">>} */
  rename: (tag, to) => postJson("/tags/rename", { tag, to }),
  /** @returns {Promise<Answer<"mergeTags">>} */
  merge: (tags, into) => postJson("/tags/merge", { tags, into }),
  /** @returns {Promise<Answer<"removeTag">>} */
  remove: (tag) => postJson("/tags/remove", { tag }),
  /** @returns {Promise<Answer<"keepTagsApart">>} */
  apart: (tags) => postJson("/tags/apart", { tags }),
  // Describe looks at one picture ({render_id} or {library_id}) and suggests tags; none is added.
  /** @returns {Promise<Answer<"suggestTags">>} */
  suggest: (body, progressId) => postJson("/tags/suggest", body, watching(progressId)),
};

// The page's remembered choices: the shared ones and the open project's (see prefs.js).
export const preferences = {
  /** @returns {Promise<Answer<"getPreferences">>} */
  read: () => getJson("/preferences.json"),
  update: (values, scope = "both", { keepalive = false } = {}) =>
    fetch("/preferences", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ values, scope }),
      keepalive,
    }).then(async (response) => {
      if (!response.ok) throw await failure(response);
      return response.json();
    }),
};

// Other programs an image can be opened in (Aseprite, Clip Studio Paint, Photoshop); the
// server looks for them at startup. An image is named by what the page knows it by.
export const editors = {
  /** @returns {Promise<Answer<"getEditors">>} */
  read: () => getJson("/editors.json"),
  /** @returns {Promise<Answer<"scanEditor">>} */
  scanOne: (id) => postJson(`/editors/${id}/scan`, {}),
  /** @returns {Promise<Answer<"setEditorPath">>} */
  setPath: (id, path) => postJson(`/editors/${id}/path`, { path }),
  /** @returns {Promise<Answer<"setEditorShown">>} */
  setShown: (id, shown) => postJson(`/editors/${id}/shown`, { shown }),
  /** @returns {Promise<Answer<"openInEditor">>} */
  open: (body) => postJson("/editors/open", body),
};

// Whether this server answers at all (state/server.js).
/** @returns {Promise<Answer<"checkServer">>} */
export const health = () => getJson("/health");

// Whether ComfyUI answers; `force` asks it now instead of reusing an answer a few seconds old.
export const comfy = {
  health: (force = false) => getJson(`/comfy/health${force ? "?force=true" : ""}`),
};

// Which version this is and whether a newer one is out (state/updates.js); `auto` asks the
// release feed first when the check setting says it is time.
export const updates = {
  /** @returns {Promise<Answer<"getUpdates">>} */
  read: (auto = false) => getJson(`/updates${auto ? "?auto=true" : ""}`),
  /** @returns {Promise<Answer<"checkForUpdates">>} */
  check: () => postJson("/updates/check", {}),
  /** @returns {Promise<Answer<"skipUpdate">>} */
  skip: (version) => postJson("/updates/skip", { version }),
  /** @returns {Promise<Answer<"unskipUpdate">>} */
  unskip: () => postJson("/updates/unskip", {}),
  /** @returns {Promise<Answer<"forgetUpdated">>} */
  seenUpdated: () => postJson("/updates/seen-updated", {}),
  /** @returns {Promise<Answer<"downloadUpdate">>} */
  download: () => postJson("/updates/download", {}),
  /** @returns {Promise<Answer<"cancelUpdateDownload">>} */
  cancel: () => postJson("/updates/cancel", {}),
  /** @returns {Promise<Answer<"installUpdate">>} */
  install: () => postJson("/updates/install", {}),
};

export const settings = {
  /** @returns {Promise<Answer<"getSettings">>} */
  read: () => getJson("/settings.json"),
  /** @returns {Promise<Answer<"changeSettings">>} */
  update: (patch) => postJson("/settings", patch),
  /** @returns {Promise<Answer<"testWriter">>} */
  test: (body) => postJson("/settings/test", body),
  /** @returns {Promise<Answer<"clearProviderKey">>} */
  clearKey: (provider) => postJson("/settings/clear-key", { provider }),
};

// The build half: frame sets made from renders, and what sprite-workbench's
// pages are mounted with (the pages themselves reach /build/pick, /build/edit
// and so on through their own api.js).
export const build = {
  // A frame of the open set as the pick stage serves it, `w` wide; the edit stage's source frame.
  pickThumbUrl: (index, w) => `/build/pick/thumb/${index}${query({ w })}`,
  editSourceUrl: (index, w, v) => `/build/edit/source/${index}${query({ w, v })}`,
  /** @returns {Promise<Answer<"getBuildState">>} */
  state: (progressId) => getJson("/build/state.json", watching(progressId)),
  /** @returns {Promise<Answer<"listFrameSets">>} */
  sets: () => getJson("/build/frames/sets"),
  /** @returns {Promise<Answer<"openFrameSet">>} */
  open: (name) => postJson("/build/frames/open", { name }),
  /** @returns {Promise<Answer<"buildFrameSet">>} */
  make: (body) => postJson("/build/frames/build", body),
  /** @returns {Promise<Answer<"mirrorFrameSet">>} */
  mirror: (body) => postJson("/build/frames/mirror", body),
  /** @returns {Promise<Answer<"deriveFrameSet">>} */
  derive: (body) => postJson("/build/frames/derive", body),
  // The character's height in each frame of the open set, and a normalise's scales (sprite_workbench.size).
  /** @returns {Promise<Answer<"surveySize">>} */
  editSize: (body) => postJson("/build/edit/size", body),
  /** @returns {Promise<Answer<"duplicateFrameSet">>} */
  duplicate: (body) => postJson("/build/frames/duplicate", body),
  // What removing a set would delete, and the removal itself.
  footprint: (name) => getJson(`/build/frames/footprint${query({ name })}`),
  remove: (name) => sendJson("DELETE", `/build/frames/sets/${encodeURIComponent(name)}`),
  // The kept renders the open set was not built from.
  /** @returns {Promise<Answer<"listNewerRenders">>} */
  newer: () => getJson("/build/frames/newer"),
  /** @returns {Promise<Answer<"importFrameSet">>} */
  importFrames: (body, progressId) => postJson("/build/frames/import", body, watching(progressId)),
  // Which frames of the open set do not look like the same character as the rest.
  /** @returns {Promise<Answer<"checkFrameLikeness">>} */
  likeness: (body, progressId) => postJson("/build/likeness", body, watching(progressId)),
  // The open set's scene (compose): its state, and its layers with the sheet animation they ride.
  /** @returns {Promise<Answer<"getComposeState">>} */
  composeState: () => getJson("/build/compose/state.json"),
  /** @returns {Promise<Answer<"putComposeLayers">>} */
  composeLayers: (layers, base, holds) => sendJson("PUT", "/build/compose/layers", { layers, base, holds }),
};

// The catalog: what the game needs and which of it exists. Each kind of thing has a save (an id
// updates it, none creates it) and a remove.
const entity = (path) => ({
  save: (body) => postJson(`/catalog/${path}/save`, body),
  remove: (id) => postJson(`/catalog/${path}/remove`, { id }),
});

// The frame sets place: any known project's sets, open or not. `project` is its folder.
export const framesets = {
  /** @returns {Promise<Answer<"getFrameSetsOverview">>} */
  overview: () => getJson("/framesets/overview.json"),
  /** @returns {Promise<Answer<"getFrameSetFootprint">>} */
  footprint: (project, name) => getJson("/framesets/footprint" + query({ project, name })),
  /** @returns {Promise<Answer<"removeFrameSetIn">>} */
  remove: (project, name) => sendJson("DELETE", "/framesets" + query({ project, name })),
};

// The ctrl+K palette: projects, catalog names, frame sets, library and prompts that fit `q`.
/**
 * @param {string} q
 * @param {{ limit?: number }} [page]
 * @returns {Promise<Answer<"search">>}
 */
export const search = (q, { limit } = {}) => getJson("/search.json" + query({ q, limit }));

// The levels place: every catalog area as a level, one level to edit, and a new one.
// A layer's scroll is a background's field, saved with `catalog.backgrounds.save`.
// The open game's boards: the list (each change answers it again), one board read and written
// whole by its id, and a picture to put on one: {source, w, h, name}.
// Vector drawings by their content (lib/vectors.js loads and stores them).
export const vectors = {
  /** @returns {Promise<Answer<"readVector">>} */
  read: (ref) => getJson(`/vectors/${encodeURIComponent(ref)}`),
  /** @returns {Promise<Answer<"storeVector">>} */
  store: (body) => postJson("/vectors", body),
};

export const board = {
  /** @returns {Promise<Answer<"listBoards">>} */
  boards: () => getJson("/board/boards"),
  /** @param {{ name?: string, copy_of?: string | null }} body @returns {Promise<Answer<"newBoard">>} */
  create: (body) => postJson("/board/boards", body),
  /** @returns {Promise<Answer<"openBoard">>} */
  open: (id) => sendJson("PUT", "/board/boards/active", { id }),
  /** @returns {Promise<Answer<"renameBoard">>} */
  rename: (id, name) => sendJson("PATCH", `/board/boards/${encodeURIComponent(id)}`, { name }),
  /** @returns {Promise<Answer<"removeBoard">>} */
  remove: (id) => sendJson("DELETE", `/board/boards/${encodeURIComponent(id)}`),
  /** @returns {Promise<Answer<"bringBackBoard">>} */
  bringBack: (id) => postJson(`/board/boards/${encodeURIComponent(id)}/bring-back`, {}),
  /** @returns {Promise<Answer<"getBoardById">>} */
  read: (id) => getJson(`/board/boards/${encodeURIComponent(id)}.json`),
  /** @returns {Promise<Answer<"saveBoardById">>} */
  save: (id, body) => sendJson("PUT", `/board/boards/${encodeURIComponent(id)}.json`, body),
  /** @returns {Promise<Answer<"chooseBoardPicture">>} */
  picture: (body) => postJson("/board/picture", body),
  pictureUrl: (ref) => "/board/picture/" + encodeURIComponent(ref),
  // `context`: what the writer reads of the board, as ideaOf writes it ("" for nothing).
  /** @returns {Promise<Answer<"startBoardFromSentence">>} */
  fromSentence: (sentence, context = "") => postJson("/board/from-sentence", context ? { sentence, context } : { sentence }),
  // A board as one zip: "board" (board.json and its pictures, to bring back) or "markdown".
  exportZip: (id, format = "board") => getBlob(`/board/boards/${encodeURIComponent(id)}/export?format=${format}`),
  /** @returns {Promise<Answer<"importBoard">>} */
  importZip: (name, data) => postJson("/board/boards/import", { name, data }),
};

export const levels = {
  /** @returns {Promise<Answer<"getLevelsOverview">>} */
  overview: () => getJson("/levels/overview.json"),
  /** @returns {Promise<Answer<"getLevel">>} */
  level: (area) => getJson("/levels/level.json" + query({ area })),
  /** @returns {Promise<Answer<"saveLevel">>} */
  save: (body) => postJson("/levels/save", body),
  /** @returns {Promise<Answer<"newLevel">>} */
  make: (body) => postJson("/levels/new", body),
  // Into a Godot game: what a write would do to each file, and the write (`conflicts`: keep or replace
  // a file changed in Godot). A save with the live link on also writes, and says so as `exported`.
  /** @returns {Promise<Answer<"planLevelExport">>} */
  exportPlan: (body) => postJson("/levels/export/plan", body),
  // What the level loads in memory, biggest first, against its budget.
  /** @returns {Promise<Answer<"getLevelBudget">>} */
  budget: (area) => getJson("/levels/budget.json" + query({ area })),
  // A layer's picture: whether its edges meet, and mending them into a new library picture.
  /** @returns {Promise<Answer<"getLevelSeam">>} */
  seam: (background) => getJson("/levels/seam.json" + query({ background })),
  /** @returns {Promise<Answer<"mendLevelSeam">>} */
  mend: (body) => postJson("/levels/mend", body),
  // One picture through a workflow that answers layers; each comes back as a library picture.
  /** @returns {Promise<Answer<"getLevelSplitState">>} */
  splitState: () => getJson("/levels/split.json"),
  /** @returns {Promise<Answer<"splitLevelPicture">>} */
  split: (body, progressId) => postJson("/levels/split", body, watching(progressId)),
  // A picture to place (a prop, a background layer) as a library entry: {entry_id, w, h, name}.
  /** @returns {Promise<Answer<"chooseLevelPicture">>} */
  picture: (body) => postJson("/levels/picture", body),
  /** @returns {Promise<Answer<"exportLevel">>} */
  export: (body) => postJson("/levels/export", body),
};

// The disk place: what every project takes, and the prune plan (rules and their items).
// `prune` takes `{project, rule, key}` items, as the plan lists them.
// The story place: the outline, one quest's card, the map; a save, remove and reorder per kind.
export const story = {
  /** @returns {Promise<Answer<"getStoryOverview">>} */
  overview: () => getJson("/story/overview.json"),
  /** @returns {Promise<Answer<"getQuest">>} */
  quest: (quest) => getJson("/story/quest.json" + query({ quest })),
  /** @returns {Promise<Answer<"getStoryMap">>} */
  map: () => getJson("/story/map.json"),
  acts: {
    save: (body) => postJson("/story/acts/save", body),
    remove: (id) => postJson("/story/acts/remove", { id }),
    reorder: (ids) => postJson("/story/acts/reorder", { ids }),
  },
  quests: {
    save: (body) => postJson("/story/quests/save", body),
    remove: (id) => postJson("/story/quests/remove", { id }),
    // {act_id, ids}
    reorder: (body) => postJson("/story/quests/reorder", body),
  },
  steps: {
    save: (body) => postJson("/story/steps/save", body),
    remove: (id) => postJson("/story/steps/remove", { id }),
    // {quest_id, ids}
    reorder: (body) => postJson("/story/steps/reorder", body),
    // Steps the writer's model wrote from a few sentences; nothing is saved.
    /** @returns {Promise<Answer<"stepsFromSentence">>} */
    fromSentence: (body) => postJson("/story/steps/from-sentence", body),
  },
  relations: {
    save: (body) => postJson("/story/relations/save", body),
    remove: (id) => postJson("/story/relations/remove", { id }),
  },
  /** @returns {Promise<Answer<"getDialog">>} */
  dialog: (dialog) => getJson("/story/dialog.json" + query({ dialog })),
  dialogs: {
    save: (body) => postJson("/story/dialogs/save", body),
    remove: (id) => postJson("/story/dialogs/remove", { id }),
  },
  lines: {
    // {id?, dialog_id?, after?, text?, map_x?, map_y?}: a row of the screenplay, read on the server.
    save: (body) => postJson("/story/lines/save", body),
    remove: (id) => postJson("/story/lines/remove", { id }),
    // {dialog_id, ids}
    reorder: (body) => postJson("/story/lines/reorder", body),
  },
};

export const disk = {
  /** @returns {Promise<Answer<"getDiskOverview">>} */
  overview: () => getJson("/disk/overview.json"),
  /** @returns {Promise<Answer<"getPrunePlan">>} */
  plan: (project) => getJson("/disk/prune-plan" + query({ project })),
  /** @returns {Promise<Answer<"pruneIntermediates">>} */
  prune: (items) => postJson("/disk/prune", { items }),
};

export const catalog = {
  /** @returns {Promise<Answer<"getCatalog">>} */
  read: () => getJson("/catalog.json"),
  // The matrix: a row per character, a cell per animation type.
  /** @returns {Promise<Answer<"getCatalogCoverage">>} */
  coverage: () => getJson("/catalog/coverage.json"),
  // `status` may be several; `scope` is project, character:<id>, area:<id> or assets.
  /**
   * @param {{ scope?: string, priority?: string, status?: string[] }} [filter]
   * @returns {Promise<Answer<"getGaps">>}
   */
  gaps: ({ scope, priority, status = [] } = {}) =>
    getJson("/catalog/gaps.json" + query({ scope, priority }) +
      status.map((name, i) => `${i || scope || priority ? "&" : "?"}status=${encodeURIComponent(name)}`).join("")),
  // Every known project's frame sets, for a link: the catalog is shared, so any project's set will do.
  /** @returns {Promise<Answer<"getCatalogFramesets">>} */
  framesets: () => getJson("/catalog/framesets.json"),
  // The catalog character the open frame set belongs to and the height it stands at.
  /** @returns {Promise<Answer<"getStandingHeight">>} */
  standing: () => getJson("/catalog/standing.json"),
  // A frame set's first frame, for a link that points at the set; `project` is its project's folder.
  framesetThumbUrl: (project, name, w, index) => "/catalog/frameset/thumb" + query({ project, name, w, index }),
  /** @returns {Promise<Answer<"getCatalogHistory">>} */
  history: (kind, id) => getJson("/catalog/history.json" + query({ kind, id })),
  // The hand-off as a file: format md|csv, group character|area|none, include gaps|all.
  exportFile: (params) => getBlob("/catalog/export" + query(params)),
  // Game assets: the sheets an export would write (nothing is written), and the export. The body is
  // engine, folder, pattern, which, frame_data, manifest, hold_drift, replace and the ticked `only`.
  /** @returns {Promise<Answer<"planGameExport">>} */
  gamePlan: (body) => postJson("/catalog/export/game/plan", body),
  /** @returns {Promise<Answer<"exportGameAssets">>} */
  gameExport: (body) => postJson("/catalog/export/game", body),
  /** @returns {Promise<Answer<"dumpCatalog">>} */
  dump: () => getJson("/catalog/dump"),
  restore: (document, overwrite = false) =>
    postJson("/catalog/restore", document, overwrite ? { "X-Overwrite": "1" } : undefined),
  // How the game is seen: { view: "side" | "top_down" | "isometric" | null }.
  /** @returns {Promise<Answer<"saveGame">>} */
  game: (body) => postJson("/catalog/game", body),
  animTypes: { ...entity("anim-types"), reorder: (ids) => postJson("/catalog/anim-types/reorder", { ids }) },
  templates: entity("templates"),
  characters: {
    ...entity("characters"),
    // How tall the character stands in each frame set its animations link to (measured).
    sizes: (id) => getJson(`/catalog/characters/${encodeURIComponent(id)}/sizes.json`),
    // Renders (kept in the library on the way) or library entries made into a character.
    /** @returns {Promise<Answer<"characterFromImages">>} */
    fromImages: (body) => postJson("/catalog/characters/from-images", body),
    // Renders (kept in the library on the way) put after a character's references.
    /** @returns {Promise<Answer<"addCharacterReferences">>} */
    addReferences: (body) => postJson("/catalog/characters/add-references", body),
  },
  /** @returns {Promise<Answer<"applyTemplate">>} */
  applyTemplate: (body) => postJson("/catalog/apply-template", body),
  /** @returns {Promise<Answer<"setRequirement">>} */
  setRequirement: (body) => postJson("/catalog/requirements/set", body),
  animations: {
    ...entity("animations"),
    // A library sheet and one of its animations (or an animation file) as an anim type's, for the
    // directions named (409 when a slot has another).
    /** @returns {Promise<Answer<"assignCatalogAnimation">>} */
    assign: (body) => postJson("/catalog/animations/assign", body),
    // A library sheet's named animations: name, count, ms of one pass, loop.
    ofSheet: (entryId) => getJson(`/catalog/sheet-animations?entry_id=${encodeURIComponent(entryId)}`),
  },
  scenes: entity("scenes"),
  areas: entity("areas"),
  layerPresets: { ...entity("layer-presets"), apply: (body) => postJson("/catalog/layer-presets/apply", body) },
  tagRules: { ...entity("tag-rules"), apply: () => postJson("/catalog/tag-rules/apply", {}) },
  backgrounds: {
    ...entity("backgrounds"),
    // A picture (kept in the library on the way) made a background, in an area or a new one.
    /** @returns {Promise<Answer<"backgroundFromImages">>} */
    fromImages: (body) => postJson("/catalog/backgrounds/from-images", body),
  },
  assetTypes: entity("asset-types"),
  assets: {
    ...entity("assets"),
    // A picture (kept in the library on the way) made an asset, its source.
    /** @returns {Promise<Answer<"assetFromImages">>} */
    fromImages: (body) => postJson("/catalog/assets/from-images", body),
  },
};
