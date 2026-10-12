"use strict";

// The wire, in two layers. Underneath: how the page talks -- JSON in, JSON
// or an image out, an Error carrying the server's message when it says no.
// On top: what it can say -- every route the server answers, named by the
// surface it belongs to, so no stage spells a path of its own.

async function failure(response) {
  const data = await response.json().catch(() => ({}));
  return new Error(data.error || response.statusText);
}

export async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw await failure(response);
  return response.json();
}

export async function getBlob(url) {
  const response = await fetch(url);
  if (!response.ok) throw await failure(response);
  return response.blob();
}

// Headers a host page wants on every write (say an overwrite switch), read
// per request from window.SPRITE_EXTRA_HEADERS; nothing when this is the
// whole page.
function extraHeaders() {
  return (typeof window !== "undefined" && window.SPRITE_EXTRA_HEADERS) || {};
}

// A host that can ask the person sets window.SPRITE_ON_EXISTS(message): it is
// handed the server's "... already exists" refusal of a save and returns a promise
// of true (send the same save again, allowed to overwrite) or false (write
// nothing; the save fails with "kept the earlier file"). Nothing when this is the whole page.
async function post(url, payload, headers = {}) {
  const send = (more) =>
    fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...extraHeaders(), ...headers, ...more },
      body: JSON.stringify(payload),
    });
  let response = await send({});
  if (response.ok) return response;
  const refusal = await failure(response);
  const ask = typeof window !== "undefined" && window.SPRITE_ON_EXISTS;
  if (response.status === 409 && ask && /already exists/.test(refusal.message)) {
    if (!(await ask(refusal.message))) throw new Error("kept the earlier file; nothing was written");
    response = await send({ "X-Overwrite": "1" });
    if (response.ok) return response;
    throw await failure(response);
  }
  throw refusal;
}

export async function postJson(url, payload, headers) {
  return (await post(url, payload, headers)).json();
}

// The header under which the server files a request's progress, for the
// page to poll at /progress/{id} while the request runs (see progress.js).
function watching(progressId) {
  return progressId ? { "X-Progress-Id": progressId } : {};
}

// An image answer as an object URL; the caller revokes it when done.
export async function postImage(url, payload) {
  return URL.createObjectURL(await (await post(url, payload)).blob());
}

// "?a=1&b=x" from an object, leaving out what is null or undefined; the
// empty string when nothing is left.
function query(params) {
  const pairs = Object.entries(params)
    .filter(([, value]) => value != null)
    .map(([name, value]) => [name, String(value)]);
  return pairs.length ? "?" + new URLSearchParams(pairs) : "";
}

// ---- the routes ------------------------------------------------------------

// Where the stage routes (extract, pick, edit, pack, animate) live. Empty when
// this is the whole page; a host that mounts these stages inside a larger app
// sets window.SPRITE_BUILD_BASE (say "/build") before importing this module,
// and the project, library and settings routes stay the host's own.
const BUILD = (typeof window !== "undefined" && window.SPRITE_BUILD_BASE) || "";

export const state = () => getJson("/state.json");
export const browse = (path) => getJson("/browse" + query({ path }));
export const extract = (body, progressId) =>
  postJson(BUILD + "/extract", body, watching(progressId));
export const progress = (id) => getJson("/progress/" + encodeURIComponent(id));

export const projects = {
  list: () => getJson("/projects.json"),
  open: (id, progressId) => postJson("/projects/open", { id }, watching(progressId)),
  add: (path, outputRoot) => postJson("/projects/add", { path, output_root: outputRoot }),
  remove: (id) => postJson("/projects/remove", { id }),
  // Add a folder to the list and open it -- how a new project and a
  // library entry both become the active one. Resolves to [state, id]; the
  // progress id watches the open, which is the half that takes a while.
  openPath: (path, outputRoot, progressId) =>
    projects.add(path, outputRoot).then((entry) =>
      projects.open(entry.id, progressId).then((data) => [data, entry.id])
    ),
};

export const pick = {
  frames: () => getJson(BUILD + "/pick/frames.json"),
  group: (knobs) => postJson(BUILD + "/pick/group", knobs),
  save: (indices) => postJson(BUILD + "/pick/save", { indices }),
  thumbUrl: (index, w) => `${BUILD}/pick/thumb/${index}${query({ w })}`,
  frameUrl: (index) => `${BUILD}/pick/frame/${index}`,
};

export const edit = {
  frames: () => getJson(BUILD + "/edit/frames.json"),
  source: (index) => getBlob(`${BUILD}/edit/source/${index}`),
  keyed: (index, knobs) => getBlob(`${BUILD}/edit/frame/${index}${query(knobs)}`),
  save: (frames) => postJson(BUILD + "/edit/save", { frames }),
  sourceUrl: (index, w) => `${BUILD}/edit/source/${index}${query({ w })}`,
};

export const pack = {
  layout: (body) => postJson(BUILD + "/pack/layout", body),
  preview: (body) => postImage(BUILD + "/pack/preview", body),
  snapPreview: (body) => postImage(BUILD + "/pack/snap-preview", body),
  save: (body) => postJson(BUILD + "/pack/save", body),
};

export const animate = {
  plan: (body) => postJson(BUILD + "/animate/plan", body),
  save: (body) => postJson(BUILD + "/animate/save", body),
  thumbUrl: (index, w) => `${BUILD}/animate/thumb/${index}${query({ w })}`,
  frameUrl: (index) => `${BUILD}/animate/frame/${index}`,
};

export const gallery = {
  list: () => getJson("/gallery.json"),
  remove: (id) => postJson("/gallery/remove", { id }),
  thumbUrl: (id, w) => `/gallery/thumb/${id}${query({ w })}`,
  frameUrl: (id) => `/gallery/frame/${id}`,
};

export const settings = {
  read: () => getJson("/settings.json"),
  // Only what the page sends is changed; library_path null unsets it.
  update: (patch) => postJson("/settings", patch),
};
