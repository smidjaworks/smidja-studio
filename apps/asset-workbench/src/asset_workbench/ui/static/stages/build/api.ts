// The build steps' routes, named by the step they belong to, so no step spells a path of its
// own. The transport is lib/api's (JSON in, JSON or an image out, a ServerError on a no, every
// write through its `send`, which names the game this window shows); what
// is the build pages' own is how a write is sent: the host's headers on every one, and the
// "replace?" question a save refused for an earlier file is answered with.

import { ServerError, addressOf, changingSet, failure, getBlob, getJson, query, send as sendChange } from "../../lib/api.js";
import type { QueryValue } from "../../lib/api.js";
import type { Plan } from "./animate/animate_model.js";
import type { Layout } from "./pack/pack_model.js";
import { t } from "../../lib/i18n.js";
import { changing, look } from "../../lib/looks.js";

export { ServerError, getBlob, getJson };

type Headers = Record<string, string>;
// The host's question before something that cannot be undone. A remove asks as every remove does
// (shared/remove_dialog.tsx), with `remove`: what goes along, who uses the thing and is left
// without it (read when the question opens), and what stays.
export type RemoveAsk = { goes?: [string, number][]; used: () => Promise<string[]>; usedLead: string; stays: string };
export type Question = { title: Children; body?: Children; action?: string; danger?: boolean; remove?: RemoveAsk };
type Ask = (refusal: ServerError) => Promise<boolean>;
type Confirm = (question: Question) => boolean | Promise<boolean>;

// Headers the host wants on every write (the "replace without asking" switch sets
// X-Overwrite through setExtraHeaders; see stages/build/build_host.tsx).
let extraHeaders = (): Headers => ({});
export function setExtraHeaders(headers: Headers | null): void {
  extraHeaders = () => headers || {};
}

// The host's "replace?" question, set with onExists(fn): fn is handed the server's
// refusal of a save because an earlier one's file is in its way (a ServerError coded
// save.exists, the path in its params) and returns a promise of
// true (send the same save again, allowed to overwrite) or false (write nothing;
// the save fails with "kept the earlier file"). Without one a refusal is shown as
// it is. Told apart by the code, never the sentence (docs/spec/errors.md). Only a sheet and a
// preview file ask: a pick or an edit is the set's next version.
let exists: Ask | null = null;
export function onExists(fn: Ask): () => void {
  exists = fn;
  return () => { if (exists === fn) exists = null; };
}
// `signal` aborts a request whose answer the page no longer wants (a preview it has moved past).
async function post(url: string, payload: unknown, headers: Headers = {}, signal?: AbortSignal): Promise<Response> {
  const send = (more: Headers) =>
    sendChange(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...extraHeaders(), ...headers, ...more },
      body: JSON.stringify(payload),
      signal,
    });
  let response = await send({});
  if (response.ok) return response;
  const refusal = await failure(response);
  const ask = exists;
  if (response.status === 409 && ask && refusal.code === "save.exists") {
    if (!(await ask(refusal))) throw new Error(t("kept the earlier file; nothing was written"));
    response = await send({ "X-Overwrite": "1" });
    if (response.ok) return response;
    throw await failure(response);
  }
  throw refusal;
}

// Before something that cannot be undone. The host's question, set with
// onConfirm(fn): fn({ title, body, action }) is a promise of true (go on) or false;
// without one the step goes ahead, as it always did.
let confirm: Confirm | null = null;
export function onConfirm(fn: Confirm): () => void {
  confirm = fn;
  return () => { if (confirm === fn) confirm = null; };
}
export function askFirst(question: Question): Promise<boolean> {
  const ask = confirm;
  return ask ? Promise.resolve(ask(question)) : Promise.resolve(true);
}

export async function postJson<T>(url: string, payload: unknown, headers: Headers = {}, signal?: AbortSignal): Promise<T> {
  return (await post(url, payload, headers, signal)).json();
}

async function putJson<T>(url: string, payload: unknown): Promise<T> {
  const response = await sendChange(url, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...extraHeaders() },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await failure(response);
  return response.json();
}

// An image answer as an object URL; the caller revokes it when done.
async function postImage(url: string, payload: unknown): Promise<string> {
  return URL.createObjectURL(await (await post(url, payload)).blob());
}

// A Blob sent as it is, with the host's headers, answering JSON.
async function postBlob<T>(url: string, blob: Blob): Promise<T> {
  const response = await sendChange(url, {
    method: "POST",
    headers: { "Content-Type": blob.type || "application/octet-stream", ...extraHeaders() },
    body: blob,
  });
  if (!response.ok) throw await failure(response);
  return response.json();
}

// ---- the routes ------------------------------------------------------------

// Where the stage routes (pick, edit, pack, animate, compose) are mounted (web/app.py).
const BUILD = "/build";

// A cache-busting revision, as the routes take it in the query.
type Version = QueryValue;
// The body of a sheet, animate or compose write: the page's own model of it (pack_model.ts,
// animate_model.ts, compose_model.ts), whose fields are looser than the schema's (a format is a
// string there, a union here); the server validates it.
type SentBody = object;

export const pick = {
  frames: () => getJson<Answer<"getPickFrames">>(BUILD + "/pick/frames.json"),
  group: (knobs: BodyOf<"regroupFrames">) => postJson<Answer<"regroupFrames">>(BUILD + "/pick/group", knobs),
  // How tall the character is in every frame of the folder (see size.py).
  sizes: (flag: number, v?: Version) => getJson<Answer<"getPickSizes">>(BUILD + "/pick/sizes.json" + query({ flag, v })),
  // `revision` is the stage's: with another set open by now, the picks are refused, not saved on it.
  save: (indices: number[], revision: string | null = null) => postJson<Answer<"savePicks">>(BUILD + "/pick/save", { indices, revision }),
  // `v` as edit's: the set under the same folder can change, and these are cached.
  thumbUrl: (index: number, w: number, v?: Version): string => addressOf(`${BUILD}/pick/thumb/${index}${query({ w, v })}`),
  frameUrl: (index: number, v?: Version): string => addressOf(`${BUILD}/pick/frame/${index}${query({ v })}`),
};

type EditFrames = BodyOf<"saveCutouts">["frames"];
type Revision = string | null;

// A keyed frame as part of picking the kept work up: never dropped unanswered, which would leave
// the editor waiting for good, but refused (409) once its frames went.
const keyedAt = (index: number, knobs: Record<string, QueryValue>, revision: Version): Promise<Blob> =>
  getBlob(`${BUILD}/edit/frame/${index}${query({ ...knobs, v: revision })}`);

export const edit = {
  frames: () => getJson<Answer<"getEditFrames">>(BUILD + "/edit/frames.json"),
  // `v` is the stage's revision: the same path holds other frames after a new
  // save upstream (a 409 then), and the originals are cached by the browser.
  source: (index: number, v?: Version) => getBlob(`${BUILD}/edit/source/${index}${query({ v })}`),
  // The looks below (lib/looks.ts) name the stage's revision they are for: one asked as the set or
  // game changes waits for the change, and is dropped if its frames went.
  keyed: (index: number, knobs: Record<string, QueryValue>, revision: Revision = null) =>
    look(revision, () => keyedAt(index, knobs, revision)),
  keyedAt,
  // The background methods that cannot key the frame (its edge already clear, no checkerboard), and why.
  methodsRefused: (index: number, color: string, border: number, revision: Revision = null) =>
    look(revision, () => getJson<Answer<"getEditMethodsRefused">>(`${BUILD}/edit/methods/${index}${query({ color, border })}`)),
  // `revision` is the stage's, so a write on frames that have changed since is refused.
  // `made` names what the page laid on the frames for this save ({op, knobs}), which the version says;
  // `replace` forgets the version current before the save, unless something keeps it (3A).
  save: (frames: EditFrames, size: BodyOf<"saveCutouts">["size"] = null, revision: Revision = null,
    anchors: BodyOf<"saveCutouts">["anchors"] = null, made: BodyOf<"saveCutouts">["made"] = null, replace = false) =>
    postJson<Answer<"saveCutouts">>(BUILD + "/edit/save",
      { frames, size, anchors, revision, ...(made ? { made } : {}), ...(replace ? { replace } : {}) }),
  // Frames taken out of the set (remove.py), by index: its next version without them. `anchors`
  // are the page's, as a save sends them; `replace` forgets the version current before (3A).
  // The frames move under the looks, so those wait for the version it makes (lib/looks.ts).
  remove: (indices: number[], anchors: BodyOf<"removeFrames">["anchors"] = null, revision: Revision = null, replace = false) =>
    changing(() => postJson<Answer<"removeFrames">>(BUILD + "/edit/remove", { indices, anchors, revision, replace })),
  // The hand work kept for the set (work.py), and keeping it: frames that changed since, null for
  // one that has none any more.
  work: (v?: Version) => getJson<Answer<"getEditWork">>(BUILD + "/edit/work.json" + query({ v })),
  // `layout` is the set's layer layout, sent when it changed (null leaves the kept one).
  keep: (frames: BodyOf<"keepEditWork">["frames"], revision: Revision = null, layout: BodyOf<"keepEditWork">["layout"] | null = null) =>
    postJson<Answer<"keepEditWork">>(BUILD + "/edit/work", layout ? { frames, revision, layout } : { frames, revision }),
  // The two looks below are dropped when the page moves past them: `signal` aborts the request.
  resized: (index: number, frames: EditFrames, size: BodyOf<"previewResize">["size"], revision: Revision = null, signal?: AbortSignal) =>
    look(revision, () => postJson<Answer<"previewResize">>(BUILD + "/edit/resize", { index, frames, size, revision }, {}, signal)),
  // The character's height in every frame, and with `normalise` knobs the scale each would get.
  size: (frames: EditFrames, normalise: BodyOf<"surveySize">["normalise"] = null, revision: Revision = null, signal?: AbortSignal) =>
    look(revision, () => postJson<Answer<"surveySize">>(BUILD + "/edit/size", { frames, normalise, revision }, {}, signal)),
  // Each frame's box and their union, for the crop dialog (sprite_workbench.crop).
  cropFind: (body: BodyOf<"findCropBox">) =>
    look(body.revision ?? null, () => postJson<Answer<"findCropBox">>(BUILD + "/edit/crop/find", body)),
  // The strays a clean would take out of each frame, and one frame cleaned (sprite_workbench.strays).
  strays: (body: BodyOf<"findStrays">, signal?: AbortSignal) =>
    look(body.revision ?? null, () => postJson<Answer<"findStrays">>(BUILD + "/edit/strays", body, {}, signal)),
  // `w` null is the frame at its own size.
  sourceUrl: (index: number, w: number | null, v?: Version): string => addressOf(`${BUILD}/edit/source/${index}${query({ w, v })}`),
};

export const pack = {
  // The page's Layout (pack_model.ts) is what the server sends; the schema leaves its sheet's
  // fields optional, so the answer is named by the page's type rather than Answer<"layoutSheet">.
  layout: (body: SentBody) => postJson<Layout>(BUILD + "/pack/layout", body),
  preview: (body: SentBody) => postImage(BUILD + "/pack/preview", body),
  snapPreview: (body: SentBody) => postImage(BUILD + "/pack/snap-preview", body),
  save: (body: SentBody) => postJson<Answer<"saveSheet">>(BUILD + "/pack/save", body),
  // The sets the saved sheet carries besides the open one, and those that may join it.
  sets: () => getJson<Answer<"getPackSets">>(BUILD + "/pack/sets"),
  // One picture (a Blob) kept to go on the sheet, named after `name` (a file name); answers
  // {picture, width, height}, `picture` being what a `sets` row names.
  keepPicture: (name: string, blob: Blob) =>
    postBlob<Answer<"keepPackPicture">>(`${BUILD}/pack/pictures/${encodeURIComponent(name)}`, blob),
  pictureUrl: (name: string): string => addressOf(`${BUILD}/pack/pictures/${encodeURIComponent(name)}`),
};


// Compose: layers attached to the open set. `put` is the layers document as the page holds it.
export const compose = {
  state: () => getJson<Answer<"getComposeState">>(BUILD + "/compose/state.json"),
  // `base` is the sheet animation the layers ride (null: the sheet's first); `revision` the
  // stage's, so layers sent late are refused rather than laid on another set.
  setLayers: (layers: SentBody[], base?: string | null, holds?: SentBody | null, revision: Revision = null) =>
    putJson<Answer<"putComposeLayers">>(BUILD + "/compose/layers", { layers, base: base ?? null, holds: holds || {}, revision }),
  // One picture (a Blob) as the next frame of the pictures set `image:<name>`.
  addImage: (name: string, blob: Blob) =>
    postBlob<Answer<"addComposeImage">>(`${BUILD}/compose/images/${encodeURIComponent(name)}`, blob),
  plan: (body: SentBody) => postJson<Answer<"planCompose">>(BUILD + "/compose/plan", body),
  // The layers place's way out (build places rethink canvas 2026-11-17): the base with its
  // layers drawn on, as a new set, made and opened. The layers still to be sent go first.
  makeSet: (name: string, revision: Revision = null) =>
    changingSet(() => postJson<Answer<"makeLayeredSet">>(BUILD + "/layers/make-set", { name, revision })),
  layerUrl: (set: string, index: number, v?: Version): string =>
    addressOf(`${BUILD}/compose/layer/${encodeURIComponent(set)}/${index}${query({ v })}`),
  // The base animation's frames, by played position: the frames the sheet is packed from.
  baseUrl: (index: number, v?: Version): string => addressOf(`${BUILD}/compose/base/${index}${query({ v })}`),
  baseThumbUrl: (index: number, w: number, v?: Version): string => addressOf(`${BUILD}/compose/base-thumb/${index}${query({ w, v })}`),
};

// A saved sheet's named animations. `save` is {name, previous, knobs}: the timing stored in
// the atlas, renaming `previous`; `export` is {name, knobs}: a preview file of one. Each write
// names the sheet's `revision` the page shows, so it is refused on another set's sheet.
export const animate = {
  state: () => getJson<Answer<"getAnimateState">>(BUILD + "/animate/state.json"),
  // The page's Plan (animate_model.ts), as pack's layout: the schema leaves the parts' fields optional.
  plan: (body: SentBody) => postJson<Plan>(BUILD + "/animate/plan", body),
  save: (body: SentBody) => postJson<Answer<"saveAnimation">>(BUILD + "/animate/save", body),
  remove: (body: SentBody) => postJson<Answer<"removeAnimation">>(BUILD + "/animate/remove", body),
  // `names`: every row of the list, in the order to keep them.
  order: (names: string[], revision: Revision = null) =>
    postJson<Answer<"orderAnimations">>(BUILD + "/animate/order", { names, revision }),
  export: (body: SentBody) => postJson<Answer<"exportAnimation">>(BUILD + "/animate/export", body),
  // `v` is the sheet's revision: it is written over in place when packed again.
  thumbUrl: (index: number, w: number, v?: Version): string => addressOf(`${BUILD}/animate/thumb/${index}${query({ w, v })}`),
  frameUrl: (index: number, v?: Version): string => addressOf(`${BUILD}/animate/frame/${index}${query({ v })}`),
};
