// What the game's licences tab says of its answer (canvas 2026-11-21, C2): each file's verdict as a
// chip, the body the check is asked with (the game export's remembered options), and the credits
// and the store's AI disclosure in words. The server reads the files and the licences
// (features/catalog/exports/licences.py); this module only words them.

import { pref } from "../lib/prefs.js";
import { t, tn } from "../lib/i18n.js";
import { placeHref } from "../lib/route.js";
import { EXPORT_PREF, ID_PATTERN, VARIATION_IDS } from "./export_options.js";

export type Licences = Answer<"checkGameLicences">;
export type LicenceFile = Licences["files"][number];
type LicencePipeline = LicenceFile["pipelines"][number];
export type FileVerdict = LicenceFile["verdict"];
type Body = BodyOf<"checkGameLicences">;

// The verdicts a file is looked at for before a game is sold.
export const LOOK: FileVerdict[] = ["unknown", "not_commercial", "not_here"];
export const needsLook = (file: LicenceFile): boolean => LOOK.includes(file.verdict);

// A verdict's chip: its tone (a `.chip` class) and its words, for a studio in `region`.
export function chipOf(verdict: FileVerdict, region: string): { tone: string; word: string } | null {
  if (verdict === "ok") return { tone: "ok", word: t("commercial ok") };
  if (verdict === "condition") return { tone: "warn", word: t("with a condition") };
  if (verdict === "unknown") return { tone: "warn", word: t("model not known") };
  if (verdict === "not_commercial") return { tone: "danger", word: t("not for games you sell") };
  if (verdict === "not_here") return { tone: "danger", word: region === "eu" ? t("not in the EU") : t("not where you are") };
  return null;
}

// A pipeline's models in a line each, for its chip's title: name, licence and terms (as read).
export const modelsLine = (pipeline: LicencePipeline): string => (pipeline.gone
  ? t("{name} is no longer here, so its models are not known", { name: pipeline.name })
  : pipeline.models.map((m) => (m.model ? `${m.model}: ${m.licence}${m.terms ? ` (${m.terms})` : ""}` : t("{file}: not a model the app knows", { file: m.file }))).join("\n"));

type Stored = { engine?: unknown; folder?: unknown; pattern?: unknown; variations?: unknown; write_followed?: unknown };

// The check's body: the folder, engine and names the game export was last run with.
export function exportBody(): Body | null {
  const stored = pref<Stored | null>(EXPORT_PREF, null);
  const folder = typeof stored?.folder === "string" ? stored.folder.trim() : "";
  if (!stored || !folder) return null;
  const pattern = typeof stored.pattern === "string" && stored.pattern.trim() ? stored.pattern.trim() : ID_PATTERN;
  return {
    ...CHECKED, folder, pattern,
    engine: oneOf(stored.engine, ENGINES, "godot"),
    variations: oneOf(stored.variations, VARIATION_IDS, "each"),
    write_followed: stored.write_followed === true,
  };
}

const ENGINES = ["godot", "unity", "plain"] as const;
// What the check sends of the rest: every sheet whatever its status, nothing written. The sounds and
// the lines the export wrote are listed whatever `sounds` says.
const CHECKED = { sounds: false, which: "all", frame_data: true, manifest: true, hold_drift: false, conflicts: null, replace: false } as const;
const oneOf = <T extends string>(value: unknown, allowed: readonly T[], fallback: T): T =>
  (allowed as readonly unknown[]).includes(value) ? (value as T) : fallback;

// How many files are clear, under the files to look at.
export function clearLine(counts: Licences["counts"]): string {
  const clear = counts.ok + counts.condition + counts.none;
  const parts = [
    counts.ok && tn(counts.ok, "{n} made with a model marked commercial ok", "{n} made with models marked commercial ok"),
    counts.condition && tn(counts.condition, "{n} with a condition (below)", "{n} with a condition (below)"),
    counts.none && tn(counts.none, "{n} no model made", "{n} no model made"),
  ].filter(Boolean);
  return tn(clear, "{n} more file is clear: {parts}", "{n} more files are clear: {parts}", { parts: parts.join(", ") });
}

// What the files' renders were, in the disclosure's words.
const MEDIA_WORDS: Record<string, () => string> = { image: () => t("pictures"), video: () => t("animation frames from clips"), audio: () => t("sounds") };

// The store's AI disclosure: what was made with which models, and that nothing is made in play.
export function disclosureText(licences: Licences): string {
  const what = licences.media.map((m) => (MEDIA_WORDS[m] ? MEDIA_WORDS[m]() : m)).join(", ") || t("pictures");
  return t("The game's {what} were made with AI models ({models}) and edited by hand. The game makes nothing with AI while it is played.",
    { what, models: licences.models.join(", ") });
}

// The credits the models ask for, a line each.
export const creditsText = (licences: Licences): string => licences.credits.map((name) => t("Made with {name}.", { name })).join("\n");

// The assets on the set's frame sets, where its history is.
export const setHref = (name: string): string => placeHref("assets", { state: "all", kind: "frameset", set: name });

// A sound's or a line's track, open in the assets.
export const trackHref = (id: string): string => placeHref("assets", { state: "all", item: id });
