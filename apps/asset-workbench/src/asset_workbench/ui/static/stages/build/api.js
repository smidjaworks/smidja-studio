"use strict";

// The wire, in two layers. Underneath: how the stages talk -- JSON in, JSON
// or an image out, a ServerError carrying the server's Error when it says no.
// On top: what they can say -- every stage route, named by the stage it
// belongs to, so no stage spells a path of its own.

// A no from the server: `message` its English sentence, `code` a stable word,
// `params` the values the sentence is built from, `errors` the problems behind it.
export class ServerError extends Error {
  constructor(status, body) {
    super(body.message || `HTTP ${status}`);
    this.name = "ServerError";
    this.status = status;
    this.code = body.code || "unknown";
    this.params = body.params || {};
    this.errors = body.errors || [];
  }
}

async function failure(response) {
  const data = await response.json().catch(() => ({}));
  return new ServerError(response.status, { ...data, message: data.message || response.statusText });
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

// Headers the host wants on every write (the "replace without asking" switch sets
// X-Overwrite through setExtraHeaders; see stages/build/build.js).
let extraHeaders = () => ({});
export function setExtraHeaders(headers) {
  extraHeaders = () => headers || {};
}

// The host's "replace?" question, set with onExists(fn): fn is handed the server's
// refusal of a save because an earlier one is in its way (a ServerError coded
// save.exists or save.not_empty, the path in its params) and returns a promise of
// true (send the same save again, allowed to overwrite) or false (write nothing;
// the save fails with "kept the earlier file"). Without one a refusal is shown as
// it is. Told apart by the code, never the sentence (docs/spec/errors.md).
const IN_THE_WAY = new Set(["save.exists", "save.not_empty"]);
let exists = null;
export function onExists(fn) {
  exists = fn;
  return () => { if (exists === fn) exists = null; };
}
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
  const ask = exists;
  if (response.status === 409 && ask && IN_THE_WAY.has(refusal.code)) {
    if (!(await ask(refusal))) throw new Error("kept the earlier file; nothing was written");
    response = await send({ "X-Overwrite": "1" });
    if (response.ok) return response;
    throw await failure(response);
  }
  throw refusal;
}

// Before something that cannot be undone. The host's question, set with
// onConfirm(fn): fn({ title, body, action }) is a promise of true (go on) or false;
// without one the step goes ahead, as it always did.
let confirm = null;
export function onConfirm(fn) {
  confirm = fn;
  return () => { if (confirm === fn) confirm = null; };
}
export function askFirst(question) {
  const ask = confirm;
  return ask ? Promise.resolve(ask(question)) : Promise.resolve(true);
}

export async function postJson(url, payload, headers) {
  return (await post(url, payload, headers)).json();
}

async function putJson(url, payload) {
  const response = await fetch(url, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...extraHeaders() },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await failure(response);
  return response.json();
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

// Where the stage routes (pick, edit, pack, animate, compose) are mounted (web/app.py).
const BUILD = "/build";

export const pick = {
  frames: () => getJson(BUILD + "/pick/frames.json"),
  group: (knobs) => postJson(BUILD + "/pick/group", knobs),
  // How tall the character is in every frame of the folder (see size.py).
  sizes: (flag) => getJson(BUILD + "/pick/sizes.json" + query({ flag })),
  save: (indices) => postJson(BUILD + "/pick/save", { indices }),
  // `v` as edit's: the set under the same folder can change, and these are cached.
  thumbUrl: (index, w, v) => `${BUILD}/pick/thumb/${index}${query({ w, v })}`,
  frameUrl: (index, v) => `${BUILD}/pick/frame/${index}${query({ v })}`,
};

export const edit = {
  frames: () => getJson(BUILD + "/edit/frames.json"),
  // `v` is the stage's revision: the same path holds other frames after a new
  // save upstream, and the originals are cached by the browser.
  source: (index, v) => getBlob(`${BUILD}/edit/source/${index}${query({ v })}`),
  keyed: (index, knobs) => getBlob(`${BUILD}/edit/frame/${index}${query(knobs)}`),
  // `revision` is the stage's, so a write on frames that have changed since is refused.
  save: (frames, size = null, revision = null, anchors = null) =>
    postJson(BUILD + "/edit/save", { frames, size, anchors, revision }),
  // The hand work kept for the set (work.py), and keeping it: frames that changed since, null for
  // one that has none any more.
  work: () => getJson(BUILD + "/edit/work.json"),
  // `layout` is the set's layer layout, sent when it changed (null leaves the kept one).
  keep: (frames, revision = null, layout = null) =>
    postJson(BUILD + "/edit/work", layout ? { frames, revision, layout } : { frames, revision }),
  resized: (index, frames, size, revision = null) =>
    postJson(BUILD + "/edit/resize", { index, frames, size, revision }),
  // The character's height in every frame, and with `normalise` knobs the scale each would get.
  size: (frames, normalise = null, revision = null) =>
    postJson(BUILD + "/edit/size", { frames, normalise, revision }),
  sourceUrl: (index, w, v) => `${BUILD}/edit/source/${index}${query({ w, v })}`,
};

export const pack = {
  layout: (body) => postJson(BUILD + "/pack/layout", body),
  preview: (body) => postImage(BUILD + "/pack/preview", body),
  snapPreview: (body) => postImage(BUILD + "/pack/snap-preview", body),
  save: (body) => postJson(BUILD + "/pack/save", body),
  // The sets the saved sheet carries besides the open one, and those that may join it.
  sets: () => getJson(BUILD + "/pack/sets"),
};

// Compose: layers attached to the open set. `put` is the layers document as the page holds it.
export const compose = {
  state: () => getJson(BUILD + "/compose/state.json"),
  // `base` is the sheet animation the layers ride (null: the sheet's first).
  setLayers: (layers, base, holds) => putJson(BUILD + "/compose/layers", { layers, base: base ?? null, holds: holds || {} }),
  // One picture (a Blob) as the next frame of the pictures set `image:<name>`.
  addImage: async (name, blob) => {
    const response = await fetch(`${BUILD}/compose/images/${encodeURIComponent(name)}`, {
      method: "POST",
      headers: { "Content-Type": blob.type || "application/octet-stream", ...extraHeaders() },
      body: blob,
    });
    if (!response.ok) throw await failure(response);
    return response.json();
  },
  plan: (body) => postJson(BUILD + "/compose/plan", body),
  save: (body) => postJson(BUILD + "/compose/save", body),
  layerUrl: (set, index, v) => `${BUILD}/compose/layer/${encodeURIComponent(set)}/${index}${query({ v })}`,
  // The base animation's frames, by played position: the frames the sheet is packed from.
  baseUrl: (index, v) => `${BUILD}/compose/base/${index}${query({ v })}`,
  baseThumbUrl: (index, w, v) => `${BUILD}/compose/base-thumb/${index}${query({ w, v })}`,
};

// A saved sheet's named animations. `save` is {name, previous, knobs}: the timing stored in
// the atlas, renaming `previous`; `export` is {name, knobs}: a preview file of one.
export const animate = {
  state: () => getJson(BUILD + "/animate/state.json"),
  plan: (body) => postJson(BUILD + "/animate/plan", body),
  save: (body) => postJson(BUILD + "/animate/save", body),
  remove: (body) => postJson(BUILD + "/animate/remove", body),
  export: (body) => postJson(BUILD + "/animate/export", body),
  // `v` is the sheet's revision: it is written over in place when packed again.
  thumbUrl: (index, w, v) => `${BUILD}/animate/thumb/${index}${query({ w, v })}`,
  frameUrl: (index, v) => `${BUILD}/animate/frame/${index}${query({ v })}`,
};
