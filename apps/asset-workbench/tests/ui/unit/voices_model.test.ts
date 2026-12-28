// What the voices side of the sound place reads off the render line and off its own answer (panels/sound/voices/live.ts,
// cast_model.ts, model.ts): which lines are in line, what a job that ended badly leaves, what using
// a voice comes to, and which typed lines can be added.

import assert from "node:assert/strict";
import { test } from "node:test";
import { mostSpoken, outcomeOf, ownLine, speakerTake } from "../../../src/asset_workbench/ui/static/panels/sound/voices/cast_model.js";
import { voiceWork } from "../../../src/asset_workbench/ui/static/panels/sound/voices/live.js";
import { rowsIn } from "../../../src/asset_workbench/ui/static/panels/sound/work.js";
import { castGroups, refusalOf, typedLine } from "../../../src/asset_workbench/ui/static/panels/sound/voices/model.js";
import type { CastRow, Line, Place, Take } from "../../../src/asset_workbench/ui/static/panels/sound/voices/model.js";
import type { RenderEntry, RenderLine } from "../../../src/asset_workbench/ui/static/state/progress_model.js";

const controls = { look: () => {}, abort: () => Promise.resolve() };
const entryOf = (more: Partial<RenderEntry>): RenderEntry => ({ id: "job", kind: "record", state: "running", label: "", items: [], ...more } as RenderEntry);
const lineOf = (entries: RenderEntry[], more: Partial<RenderLine> = {}): RenderLine => ({ entries, paused: false, running: null, progress: null, ...more } as RenderLine);
const item = (line: string, status: string, take: string | null = null) => ({ index: 0, line, status, take });
const recording = (items: ReturnType<typeof item>[], more: Partial<RenderEntry> = {}): RenderEntry =>
  entryOf({ body: { lines: ["a", "b", "c"], takes: 2 }, items: items as unknown as RenderEntry["items"], ...more });

test("a line is in line until its takes are made, and one passed over does not hold the next", () => {
  const entry = recording([item("a", "done", "t1"), item("a", "skipped"), item("b", "queued"), item("b", "queued")]);
  const { lines } = voiceWork(lineOf([entry]), controls);
  assert.deepEqual([...lines], [["b", { isGoing: true, take: 1, takes: 2 }]]); // c was done before the job was cut off
});

test("a paused line records nothing, and a job not begun counts what it was asked", () => {
  const paused = voiceWork(lineOf([recording([item("a", "queued")])], { paused: true }), controls);
  assert.equal(paused.lines.get("a")?.isGoing, false);
  const waiting = recording([], { state: "waiting" });
  assert.equal(rowsIn(waiting, []), 3);
  assert.equal(voiceWork(lineOf([waiting]), controls).lines.size, 3);
});

test("the last job to end is told while it failed and nothing was asked since", () => {
  const failed = entryOf({ id: "bad", state: "failed", ended_at: "2026-12-27T10:00:00Z" });
  const done = entryOf({ id: "good", state: "done", ended_at: "2026-12-27T11:00:00Z" });
  assert.equal(voiceWork(lineOf([failed]), controls).failed?.id, "bad");
  assert.equal(voiceWork(lineOf([failed, done]), controls).failed, null);
  assert.equal(voiceWork(lineOf([failed, entryOf({ id: "next", state: "waiting" })]), controls).failed, null);
});

const cast = (id: string, more: Partial<CastRow> = {}): CastRow => ({ character_id: id, name: id, voice: null, follows: null, before: null, ...more } as CastRow);
const said = (who: string, words: string, more: Partial<Line> = {}): Line =>
  ({ id: words, character_id: who, name: "", words, language: "english", state: "none", why: ["no_voice"], takes: [], ...more } as Line);
const take = (id: string, more: Partial<Take> = {}): Take => ({ id, character_id: "ember", language: "english", spoken_by: "", words: "", dropped: false, ...more } as Take);
const placeOf = (more: Partial<Place>): Place => ({ cast: [], lines: [], voices: [], speakers: [], languages: ["english", "japanese", "chinese"], ...more } as Place);
const voice = { id: "v1", description: "a warm alto", speaker: null, since: "", samples: { english: "t0" } };

test("a voice heard in English leaves the Japanese lines waiting", () => {
  const ember = cast("ember");
  const place = placeOf({ cast: [ember], voices: [take("t1")], lines: [said("ember", "Hello."), said("ember", "やめて", { language: "japanese" })] });
  assert.equal(outcomeOf(place, ember, "describe", { take: "t1" }), "1 line can be recorded then · 1 line waits until it is heard in its language");
  assert.equal(outcomeOf(place, ember, "speaker", { speaker: "ryan" }), "2 lines can be recorded then");
});

test("a variation given a voice keeps its base's lines as they are; in another language they gain it too", () => {
  const base = cast("ember", { voice });
  const variation = cast("cat", { voice, follows: "ember" });
  const ready = { state: "ready", why: [] } as Partial<Line>;
  const japanese = { language: "japanese", why: ["no_sample"] } as Partial<Line>;
  const place = placeOf({ cast: [base, variation], voices: [take("t1"), take("t2", { language: "japanese" })],
    lines: [said("ember", "Hello.", ready), said("cat", "Meow.", ready), said("ember", "やめて", japanese)] });
  assert.equal(outcomeOf(place, variation, "describe", { take: "t1" }), "1 recorded line goes stale; its takes stay and still play");
  assert.equal(outcomeOf(place, variation, "language", { take: "t2" }), "1 line can be recorded then");
});

test("a speaker says a line in the language asked for, and is heard again for the same words", () => {
  const ember = cast("ember");
  const place = placeOf({ cast: [ember], lines: [said("ember", "Not the ribs again, please."), said("ember", "もうやめてください", { language: "japanese" })],
    voices: [take("t1", { spoken_by: "speaker:ryan", words: "Not the ribs again, please." })] });
  assert.equal(ownLine(place, ember, "japanese")?.words, "もうやめてください");
  assert.equal(speakerTake(place, ember, "ryan", { language: "english", words: "" })?.id, "t1");
  assert.equal(speakerTake(place, ember, "ryan", { language: "english", words: " Not the ribs  again, please. " })?.id, "t1");
  assert.equal(speakerTake(place, ember, "ryan", { language: "english", words: "Hello." }), undefined);
  assert.equal(speakerTake(place, ember, "ryan", { language: "japanese", words: "" }), undefined);
});

test("a character's language is the one most of its lines are in", () => {
  const ember = cast("ember");
  assert.equal(mostSpoken(placeOf({ cast: [ember] }), ember), "english");
  assert.equal(mostSpoken(placeOf({ cast: [ember], lines: [said("ember", "Hi."), said("ember", "は", { language: "japanese" }), said("ember", "い", { language: "japanese" })] }), ember), "japanese");
});

test("everybody is listed while nothing narrows the list, those with nothing yet last", () => {
  const place = placeOf({ cast: [cast("bram"), cast("ember", { voice }), cast("cat", { voice, follows: "ember" })] });
  const names = (text: string): string[] => castGroups(place, [], { text, who: null, state: null }).map((group) => group.cast.name);
  assert.deepEqual(names(""), ["ember", "bram"]);
  assert.deepEqual(names("ribs"), []);
});

test("a typed line the server would refuse says why", () => {
  const why = (text: string): string | null => refusalOf(typedLine(text) ?? { name: "", words: "", emotion: "", intent: "" });
  assert.equal(why("hurt (in pain, wants it to stop): Not the ribs again."), null);
  assert.equal(why(`${"x".repeat(49)}: Hello.`), "the name is too long");
  assert.equal(why(`hurt (dry, ${"x".repeat(161)}): Hello.`), "the direction is too long");
  assert.equal(why("bye (dry, (almost) kind): Off you go."), "a bracket in the direction");
});
