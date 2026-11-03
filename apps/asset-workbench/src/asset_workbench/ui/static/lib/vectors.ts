// Vector drawings kept by their content (vectors.py on the server): a vector is `{vw, vh,
// strokes}`, stored once and named by a ref that never changes. This loads a ref once per page
// and stores a drawing only when its strokes are new, so a holder that saves often (the board,
// every moment after a change) sends refs, not points.

import * as api from "./api.js";

// What a drawing is to the page: its box and strokes (the stored one also says its format).
export type Vector = BodyOf<"storeVector">;
type StoredAs = { ref: string; vw: number; vh: number };

// ref -> the promise of its vector.
const loaded = new Map<string, Promise<Vector>>();
// A strokes array the page holds -> {ref, vw, vh} it was stored or loaded as. Strokes are never
// changed in place (a change is a new array), so the same array in the same box is the same ref.
const stored = new WeakMap<object, StoredAs>();

const remember = (ref: string, vector: Vector): void => {
  stored.set(vector.strokes, { ref, vw: vector.vw, vh: vector.vh });
};

// The vector a ref names, loaded once.
export const loadVector = (ref: string): Promise<Vector> => {
  const known = loaded.get(ref);
  if (known) return known;
  const loading = api.vectors.read(ref).then((vector) => { remember(ref, vector); return vector; });
  loading.catch(() => loaded.delete(ref));
  loaded.set(ref, loading);
  return loading;
};

// The ref of `{vw, vh, strokes}`, storing it first when these strokes in this box are not stored.
export const storeVector = (vector: Vector): Promise<string> => {
  const known = stored.get(vector.strokes);
  if (known && known.vw === vector.vw && known.vh === vector.vh) return Promise.resolve(known.ref);
  return api.vectors.store(vector).then(({ ref }) => {
    remember(ref, vector);
    loaded.set(ref, Promise.resolve(vector));
    return ref;
  });
};
