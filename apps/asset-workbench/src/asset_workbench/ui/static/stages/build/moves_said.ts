// The words every move of make moves shares (make from canvas 2026-11-15, 3B): where the
// character's words are read from (the picture's own prompt, the catalog's description), and the
// game's moves setup, kept so the next character's dialog starts from it.

import * as api from "../../lib/api.js";
import { pref, setPref } from "../../lib/prefs.js";
import { KEEPS } from "./moves_model.js";
import { keptCanvas } from "./moves_canvas.js";
import type { ClipCanvas } from "./moves_canvas.js";
import type { MovesCatalog, MovesCharacter, MovesSession, MovesSource, Said, SaidFrom } from "./moves_model.js";

// The game's moves setup (pref `moves.setup`): where the character's words come from, the ticks,
// what is not wanted in every move, and the clip's canvas. Words read from a prompt or the catalog
// belong to one character, so only where they came from is kept; words written by hand are kept
// as they are.
export type MovesSetup = { from: SaidFrom; text?: string; keeps: Record<string, boolean>; unwanted: string; canvas?: ClipCanvas };

const SETUP = "moves.setup";
const FROMS: ReadonlyArray<SaidFrom> = ["prompt", "catalog", "none", "own"];

const isSetup = (value: unknown): boolean =>
  !!value && typeof value === "object" && FROMS.includes((value as MovesSetup).from) && typeof (value as MovesSetup).keeps === "object";

export const readSetup = (): MovesSetup | null => pref<MovesSetup | null>(SETUP, null, isSetup);

export function setupOf(session: MovesSession): MovesSetup {
  const { from, text } = session.said;
  return { from, ...(from === "own" ? { text } : {}), keeps: session.keeps, unwanted: session.unwanted, canvas: session.canvas };
}

export const keepSetup = (session: MovesSession): void => setPref(SETUP, setupOf(session));

// A setup as one line, whatever order it was written in: a tick left alone reads as on, and a
// setup kept before the canvas was one reads as the picture's own.
const setupLine = (setup: MovesSetup): string => {
  const canvas = keptCanvas(setup.canvas);
  return JSON.stringify([setup.from, setup.text || "", setup.unwanted || "", KEEPS.map((keep) => setup.keeps[keep.id] !== false),
    canvas.preset, canvas.preset === "own" ? [canvas.own.w, canvas.own.h] : [], canvas.anchor, canvas.fill]);
};

// Whether the dialog stands as the game's setup says.
export function isSetupKept(session: MovesSession): boolean {
  const kept = readSetup();
  return !!kept && setupLine(kept) === setupLine(setupOf(session));
}

type Node = Schema<"ItemHistoryNode">;

// The nearest thing a picture was made from that is a picture itself.
const madeFrom = (node: Node): Node | undefined =>
  (node.parents || []).map((link) => link.node).find((parent) => parent.kind !== "frameset");

// Back from a picture to the nearest prompt that describes it: an edit's own prompt is its
// instruction, and a kept picture's is its render's, so those are walked through.
function describedBy(node: Node, edits: Set<string>): string {
  let at = node;
  for (let steps = 0; steps < 8; steps += 1) {
    const from = madeFrom(at);
    const isPassed = at.kind === "library" ? !!from && edits.has(from.id) : edits.has(at.id);
    if (!from || !isPassed) break;
    at = from;
  }
  return at.prompt || "";
}

/** The picture's own prompt: its render's, or, for the result of an edit, the prompt of the
 * picture the edit was made from (walked back through its history). Empty when it has none. */
export async function sourcePrompt(source: MovesSource): Promise<string> {
  const [history, held] = await Promise.all([
    source.render ? api.lineage.history("render", source.render) : api.lineage.history("library", source.library || ""),
    api.generate.images(),
  ]);
  const edits = new Set(held.images.filter((image) => image.edit).map((image) => image.id));
  const own = held.images.find((image) => image.id === source.render);
  if (history.item) return describedBy(history.item, edits).trim();
  return (own && !own.edit ? own.prompt : "").trim();
}

/** The catalog's description of the character the dialog was opened for, or of the one whose
 * portrait this picture is. Empty when there is neither. */
export function catalogWords(catalog: MovesCatalog | null, source: MovesSource, character: MovesCharacter | null): string {
  const characters = catalog ? catalog.characters : [];
  const found = characters.find((one) => (character ? one.id === character.id
    : !!source.library && one.portrait?.kind === "library" && one.portrait.ref === source.library));
  return (found?.description || "").trim();
}

/** The words the writer is told the picture shows: the character said in every move, else the
 * picture's own prompt, else the catalog's description, else the picture's name. */
export async function stillWords(said: Said, source: MovesSource, described: string): Promise<string> {
  if (said.text.trim()) return said.text.trim();
  const prompt = await sourcePrompt(source).catch(() => "");
  return prompt || described || source.name;
}

// What a new dialog starts from: the game's setup, with the catalog's words when it says so
// (the prompt's are read after, see moves_shared.tsx).
export function startOf(setup: MovesSetup | null, described: string): Pick<MovesSession, "keeps" | "unwanted" | "said" | "canvas"> | null {
  if (!setup) return null;
  const said: Said = setup.from === "own" ? { from: "own", text: setup.text || "" }
    : setup.from === "catalog" ? (described ? { from: "catalog", text: described } : { from: "none", text: "" })
    : { from: setup.from, text: "" };
  return { keeps: setup.keeps, unwanted: setup.unwanted || "", said, canvas: keptCanvas(setup.canvas) };
}
