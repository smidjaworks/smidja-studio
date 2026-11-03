// What the build sheet (handoff.tsx) works out from the renders it was given, apart from drawing:
// the order the frames arrive in, a note when their sizes differ, and a free name for the set.

// A render as the sheet reads it.
export type HandoffImage = {
  id: string;
  prompt: string;
  seed: number | null;
  starred: boolean;
  prompt_index?: number | null;
  params?: { width?: number | null; height?: number | null } | null;
};

export type OrderId = "prompt" | "seed" | "given";

export const ORDERS: { id: OrderId; label: string; hint: string }[] = [
  { id: "prompt", label: "prompt order", hint: "the order the prompts were written in" },
  { id: "seed", label: "seed", hint: "lowest seed first" },
  { id: "given", label: "as selected", hint: "the order they are in assets" },
];
export const THEN = [
  { id: "pick", title: "Pick frames", body: "Every frame, ready to thin out near-duplicates. For a walk cycle." },
  { id: "edit", title: "Cut out", body: "Straight to edit, to key out the background. For a single character or item." },
  { id: "pack", title: "Pack as a set", body: "Skips pick and edit. For tiles and icons already on a flat background." },
];
export const MODES: Segment[] = [["new", "new set"], ["add", "add to it"], ["replace", "replace it"]];

// The frames in the order the set will hold them, as the server will order them.
export function ordered<Image extends HandoffImage>(images: ReadonlyArray<Image>, order: string): Image[] {
  const last = Number.MAX_SAFE_INTEGER;
  const copy = [...images];
  if (order === "prompt") {
    copy.sort((a, b) => (a.prompt_index ?? last) - (b.prompt_index ?? last) || (a.seed ?? last) - (b.seed ?? last));
  } else if (order === "seed") {
    copy.sort((a, b) => (a.seed ?? last) - (b.seed ?? last));
  }
  return copy;
}

// "2 of 6 are 768 x 1024 ..." when the renders were not all the same size, else "".
export function sizeNote(images: ReadonlyArray<HandoffImage>): string {
  const sizes = new Map<string, number>();
  for (const image of images) {
    const { width, height } = image.params || {};
    if (!width || !height) continue;
    const key = `${width}x${height}`;
    sizes.set(key, (sizes.get(key) || 0) + 1);
  }
  if (sizes.size < 2) return "";
  const parts = [...sizes.entries()].sort((a, b) => b[1] - a[1]).map(([size, count]) => `${count} are ${size.replace("x", "×")}`);
  return `${parts.join(" and ")}. They are copied as they are; pack and animate will place them as they can.`;
}

// A name that is free: "frames", or "frames-2", ... when those are taken.
export function freeName(taken: ReadonlySet<string>): string {
  if (!taken.has("frames")) return "frames";
  for (let n = 2; ; n += 1) if (!taken.has(`frames-${n}`)) return `frames-${n}`;
}
