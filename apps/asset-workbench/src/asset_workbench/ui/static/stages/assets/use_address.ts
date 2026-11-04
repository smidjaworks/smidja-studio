// What the assets place shows, held in the address (?state=&kind=&q=&sort=&layout=&item=): the
// state, kind, search and sort, written back as they change, and followed when the address is
// changed from outside.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { hashParams, onHashParams, setHashParams } from "../../lib/route.js";
import { isSort, isState } from "./assets_model.js";
import type { FullFacets, StateId } from "./assets_model.js";

type Written = Record<string, string | null>;

// The choices as the address first holds them. With no state asked for it opens on what waits
// (below); an old ?image= link on every state.
function useAsked() {
  const asked = hashParams();
  const [state, setState] = useState<StateId | null>(isState(asked.state) ? asked.state : asked.image ? "all" : null);
  // The gallery's ?image=<id> named a render, whose asset has its id.
  useEffect(() => { if (asked.image) setHashParams({ image: null, item: asked.image }); }, []);
  const [kind, setKind] = useState(asked.kind || "all");
  const [query, setQuery] = useState(asked.q || "");
  const [sort, setSort] = useState(isSort(asked.sort) ? asked.sort : "newest");
  return { state, setState, kind, setKind, query, setQuery, sort, setSort };
}

export type Address = ReturnType<typeof useAsked>;

// With none asked for, the place opens on what waits for review, else on what is kept.
export function useOpeningState({ state, setState }: Address, facets: FullFacets | null): void {
  useEffect(() => {
    if (state === null && facets) setState(facets.states.to_review > 0 ? "to_review" : "kept");
  }, [state, !!facets]);
}

export function useAddress(): Address {
  const address = useAsked();
  const { state, setState, kind, setKind, query, setQuery, sort, setSort } = address;
  const wrote = useRef<Written>({});
  useEffect(() => {
    const params = { state, kind: kind === "all" ? null : kind, q: query || null, sort: sort === "newest" ? null : sort };
    wrote.current = params;
    setHashParams(params);
  }, [state, kind, query, sort]);
  // An address written from outside while the place is open (a toast's "review N →", an old link,
  // Back) is followed. It is told apart as it changes: what this page wrote itself is what it
  // last wrote, so typing ahead of the address is never undone.
  useEffect(() => onHashParams(() => {
    const now = hashParams();
    const isOutside = (key: string) => (now[key] ?? null) !== (wrote.current[key] ?? null);
    if (isOutside("state") && isState(now.state)) setState(now.state);
    if (isOutside("kind")) setKind(now.kind || "all");
    if (isOutside("q")) setQuery(now.q || "");
    if (isOutside("sort")) setSort(isSort(now.sort) ? now.sort : "newest");
  }), []);
  return address;
}
