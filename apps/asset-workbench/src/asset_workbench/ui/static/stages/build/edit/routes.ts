// Edit's routes (stages/build/api.js `edit`) as edit's typed modules call them: the same functions,
// their arguments and answers said (types/api.d.ts names the answers).

import * as api from "../api.js";
import type { ResizeKnobs, NormaliseKnobs } from "./settings.js";
import type { FrameWork } from "./model/types.js";

type Knobs = Record<string, unknown>;
type AnchorsBody = { points: string[]; frames: Record<string, Schema<"FrameAnchors">> };
// What a save laid on the frames, which its version says it was made by (the background removal).
export type Made = { op: string; knobs: Knobs };

type EditRoutes = {
  frames: () => Promise<Answer<"getEditFrames">>;
  source: (index: number, revision?: string) => Promise<Blob>;
  // `revision` is the stage's the frames are read at: a look (lib/looks.ts) the page moved past is dropped.
  keyed: (index: number, knobs?: Knobs, revision?: string) => Promise<Blob>;
  methodsRefused: (index: number, color: string, border: number, revision?: string) => Promise<Answer<"getEditMethodsRefused">>;
  save: (frames: Record<number, FrameWork>, size: ResizeKnobs | null, revision: string, anchors: AnchorsBody | null, made?: Made | null,
    replace?: boolean) => Promise<Answer<"saveCutouts">>;
  remove: (indices: number[], anchors: AnchorsBody | null, revision: string, replace: boolean) => Promise<Answer<"removeFrames">>;
  work: () => Promise<Answer<"getEditWork">>;
  keep: (frames: Record<number, FrameWork | null>, revision: string, layout: Schema<"EditLayout"> | null) => Promise<Answer<"keepEditWork">>;
  resized: (index: number, frames: Record<number, FrameWork>, size: ResizeKnobs | null, revision: string, signal?: AbortSignal) => Promise<Answer<"previewResize">>;
  size: (frames: Record<number, FrameWork>, normalise: NormaliseKnobs, revision: string, signal?: AbortSignal) => Promise<Answer<"surveySize">>;
  sourceUrl: (index: number, width: number | null, revision?: string) => string;
};

// The page's own models of what it sends are looser than the schema's (a layer's kind and a
// normalise's anchor are strings there, a resize to the art's own size leaves fit, anchor and
// resample out), so these are said as the page sends them; the server validates the bodies.
export const routes = api.edit as unknown as EditRoutes;
