// Typed views of the shared `.js` modules the typed dialogs and the picker use but that are not
// converted yet. tsc reads a `.js` module's `x = null` default as only null and a prop without one
// as required, so a `.tsx` caller could not pass what the page does pass. Each view goes once its
// module converts (thumb.js, edit_render.js); nothing here changes what the module does.

import type { JSX } from "preact";
import { Thumb as UntypedThumb } from "./thumb.js";
import { EditTiles as UntypedEditTiles, useEditRun as untypedUseEditRun } from "./edit_render.js";

// ---- thumb.js -------------------------------------------------------------------------------------

// What a thumbnail is of: a render, a library file or a frame set (thumb.js renderRef, libraryRef,
// thumbRef make them).
export type ThumbItem = { kind: string; id?: string; ref?: string; project?: string; media?: string };

export type ThumbProps = {
  item?: ThumbItem | null;
  src?: string | null;
  w?: number;
  alt?: string;
  lazy?: boolean;
  className?: string;
  fallback?: string | null;
  title?: string;
  onError?: () => void;
};

export const Thumb = UntypedThumb as unknown as (props: ThumbProps) => JSX.Element;

// ---- edit_render.js -------------------------------------------------------------------------------

// A pipeline the workbench knows.
export type Workflow = Answer<"listWorkflows">["workflows"][number];

// One image of an edit run, queued, rendering or done.
export type EditItem = { index: number; status: string; image_id?: string; seed?: number | null; error?: string };

// An edit on the render line under its key: its items, what it made once it ended (`ids` so far),
// why it failed, and how many it did not make.
export type EditRun = {
  id: string | null;
  total: number;
  items: EditItem[];
  made: string[] | null;
  failed: string | null;
  ids: string[];
  done: boolean;
  lost: number;
};

export const useEditRun = untypedUseEditRun as unknown as (key: string) => EditRun | null;

type EditTilesProps = { run: EditRun; chosen?: string | null; onChoose?: (imageId: string) => void; className?: string };
export const EditTiles = UntypedEditTiles as unknown as (props: EditTilesProps) => JSX.Element;
