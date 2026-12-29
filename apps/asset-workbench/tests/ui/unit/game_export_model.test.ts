// What the game export and the Godot tab say of a game's sounds (shared/game_export/sound_model.ts,
// shared/game_words.ts, shared/godot_model.ts): the groups and their counts, a row's files, when it
// plays and its state, and which files of a sync belong together.

import assert from "node:assert/strict";
import { test } from "node:test";
import { takeFeatures } from "../../../src/asset_workbench/ui/static/lib/flags.js";
import { isKept } from "../../../src/asset_workbench/ui/static/shared/game_export/options.js";
import type { Plan, SoundRow } from "../../../src/asset_workbench/ui/static/shared/game_export/options.js";
import { filesText, groupCount, playsText, soundGroups, soundName, soundState, soundTabOf } from "../../../src/asset_workbench/ui/static/shared/game_export/sound_model.js";
import { countsText, wroteText } from "../../../src/asset_workbench/ui/static/shared/game_export/said.js";
import { reasonOf } from "../../../src/asset_workbench/ui/static/shared/game_words.js";
import { filesLine, sourceName, sourcesOf, sourceWord } from "../../../src/asset_workbench/ui/static/shared/godot_model.js";
import type { SyncRow } from "../../../src/asset_workbench/ui/static/shared/godot_model.js";

const takes = (id: string, count: number): SoundRow["takes"] => Array.from({ length: count }, (_, at) => ({ track: `t${at}`, path: `${id}_${at + 1}.wav` }));
const row = (id: string, more: Partial<SoundRow> = {}): SoundRow => ({
  id, shelf: "actions", owner: "Ember", variation: null, name: id.slice(id.lastIndexOf("/") + 1), frame: 0, loop: false, gain_db: 0,
  takes: takes(id, 1), file: `${id}.tres`, sheets: [], warnings: [], state: "ready", tone: "ok", said: { state: "ready", params: {} }, on: true, exportable: true, ...more,
});
const line = (id: string, words: string, more: Partial<SoundRow> = {}): SoundRow =>
  row(`voices/dialogs/the_mill/${id}`, { shelf: "dialogs", frame: null, words, language: "english", dialog: "the mill", ...more });

const jump = row("sounds/characters/ember/jump", { frame: 2 });
const door = row("sounds/game/door_knock", { shelf: "game", owner: "", frame: null, takes: takes("sounds/game/door_knock", 2) });
const bridge = line("7c81", "The bridge is out.");
const greet = row("voices/lines/ember/greet", { shelf: "lines", frame: null, words: "Hello." });

test("the sounds stand by the folder they go to, each named by whose it is", () => {
  const groups = soundGroups([jump, door, bridge, line("9f3e", "Go around."), greet]);
  assert.deepEqual(groups.map(({ name, folder, rows }) => [name, folder, rows.length]), [
    ["Ember", "sounds/characters/ember/", 1], ["outside a character", "sounds/game/", 1],
    ["the mill", "voices/dialogs/the_mill/", 2], ["Ember, outside dialogs", "voices/lines/ember/", 1],
  ]);
});

test("a group counts what goes of it", () => {
  assert.equal(groupCount([jump, door], 2), "2");
  assert.equal(groupCount([jump, door], 1), "1 of 2");
  assert.equal(groupCount([bridge, bridge], 1), "1 of 2 lines");
  assert.equal(groupCount([bridge], 1), "1 line");
});

test("a row says its file and how many takes, and when the game plays it", () => {
  assert.equal(filesText(door), "door_knock.tres · 2 takes");
  assert.equal(filesText({ ...jump, file: undefined }), "jump_1.wav");
  assert.equal(filesText({ ...door, file: undefined }), "door_knock_1.wav · 2 takes");
  assert.equal(filesText({ ...jump, takes: [] }), "");
  assert.equal(playsText(jump), "from frame 3");
  assert.equal(playsText({ ...jump, frame: 0, loop: true }), "as it starts, loops");
  assert.deepEqual([playsText(door), playsText(greet), playsText(bridge)], ["by name", "by name", ""]);
  assert.deepEqual([soundName(jump), soundName(bridge)], ["jump", "The bridge is out."]);
});

test("a row's badge is short and its title says everything", () => {
  assert.deepEqual(soundState(jump), { word: "ready", tone: "ok", note: "" });
  const late = soundState({ ...jump, tone: "warn", warnings: ["frame_past_end", "stale"], said: { state: "ready", note: "frame_past_end", params: { frame: 11, frames: 8 } } });
  assert.deepEqual([late.word, late.tone], ["past the end", "warn"]);
  assert.equal(late.note, "starts on frame 12, and its animation has 8; made from another description, or for another length");
  const changed = (what: string) => soundState({ ...bridge, on: false, tone: "warn", warnings: ["stale"], said: { state: "stale", note: "stale", params: { changed: what } } });
  assert.deepEqual(changed("words"), { word: "its words changed", tone: "warn", note: "its words changed since it was recorded" });
  assert.equal(changed("words, voice").word, "recorded before a change");
  assert.equal(soundState({ ...bridge, takes: [], tone: "warn", said: { state: "sound_gone", params: {} } }).tone, "danger");
});

test("what a sync leaves out says the same reasons", () => {
  assert.equal(reasonOf({ state: "stale", note: "stale", params: { changed: "words, voice" } }, "x"), "its words and its voice changed since it was recorded");
  assert.equal(reasonOf({ state: "sound_gone", params: {} }, "x"), "its file is gone");
  assert.equal(reasonOf({ state: "new_one", note: "new_note", params: {} }, "the server's words"), "the server's words");
});

const planOf = (rows: SoundRow[], sounds = 0, lines = 0) => ({ rows: [], sounds: { rows, manifest: "", to_pick: { sounds, lines } } }) as unknown as Plan;

test("with the sound place off the sounds are offered only while the game has some, or was told no", () => {
  const off = ["voices", "sound-effects"].map((id) => ({ id, enabled: false }));
  takeFeatures(off);
  assert.deepEqual(soundTabOf(planOf([]), true), { isOffered: false, isShown: false, hasLines: false });
  assert.deepEqual(soundTabOf(planOf([jump]), true), { isOffered: true, isShown: true, hasLines: false });
  assert.equal(soundTabOf(planOf([greet]), true).hasLines, true);
  assert.equal(soundTabOf(planOf([], 0, 2), true).isShown, true);
  assert.deepEqual(soundTabOf(null, false), { isOffered: true, isShown: false, hasLines: false });
  takeFeatures([]);
});

test("a preference with the sounds' choice alone is kept, a broken one is not", () => {
  assert.equal(isKept({ sounds: false }), true);
  assert.equal(isKept({ engine: "unity", which: "all" }), true);
  assert.equal(isKept({ engine: 3 }), false);
  assert.equal(isKept({ which: "gone" }), false);
});

test("the commit and the toast count the sheets and the sounds", () => {
  assert.deepEqual([countsText(4, 14), countsText(0, 1), countsText(0, 0)], ["4 sheets, 14 sounds", "1 sound", "0 sheets"]);
  const done = { written: [{ id: "a", files: [] }], manifest: "D:/game/assets.json", skipped: [], sounds: null } as unknown as Parameters<typeof wroteText>[0];
  assert.equal(wroteText(done, "D:/game"), "wrote 1 sheet and assets.json to D:/game");
  const heard = { ...done, sounds: { written: [{ id: "b", files: [] }], skipped: [{ id: "c", why: "unchanged" }], manifest: "D:/game/sounds.json" } };
  assert.equal(wroteText(heard, "D:/game"), "wrote 1 sheet, 1 sound, assets.json and sounds.json to D:/game; 1 sound not written again");
});

const hit = (label: string) => ({ kind: "character", id: "ember", label }) as SyncRow["made_by"];
const file = (path: string, what: SyncRow["what"], label: string | null): SyncRow => ({ path: `res://art/${path}`, what, state: "new", recorded: false, made_by: label === null ? null : hit(label) });

test("a sync's files are one source by what made them, a sheet and a sound of one name two", () => {
  const sources = sourcesOf([
    file("assets.json", "manifest", null), file("ember/jump.png", "sheet", "Ember · jump"), file("ember/jump.tres", "SpriteFrames", "Ember · jump"), file("sounds.json", "manifest", null),
    file("sounds/characters/ember/jump.tres", "sound", "Ember · jump"), file("sounds/characters/ember/jump_1.wav", "take", "Ember · jump"),
    file("voices/lines/ember/jump.tres", "line", "Ember · jump"), file("voices/lines/ember/jump_1.wav", "take", "Ember · jump"),
    file("voices/dialogs/the_mill/7c81.tres", "line", "Ember · the mill"), file("voices/dialogs/the_mill/7c81_1.wav", "take", "Ember · the mill"),
    file("voices/dialogs/the_mill/9f3e.tres", "line", "Ember · the mill"), file("voices/dialogs/the_mill/9f3e_1.wav", "take", "Ember · the mill"),
  ]);
  assert.deepEqual(sources.map((source) => [sourceName(source), sourceWord(source), filesLine(source.rows)]), [
    ["every sheet", "manifest", "res://art/assets.json"], ["Ember · jump", "sheet", "res://art/ember/jump .png .tres"], ["every sound", "manifest", "res://art/sounds.json"],
    ["Ember · jump", "sound", "res://art/sounds/characters/ember/jump.tres · 1 take"], ["Ember · jump", "line", "res://art/voices/lines/ember/jump.tres · 1 take"],
    ["Ember · the mill", "lines", "res://art/voices/dialogs/the_mill/ · 2 lines · 2 takes"],
  ]);
});
