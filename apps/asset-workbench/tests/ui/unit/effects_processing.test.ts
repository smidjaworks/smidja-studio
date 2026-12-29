// What is said of how loud sounds are and of the rest done to them once made
// (panels/sound/effects/processing.ts), of one sound and of several.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { Effect, Take } from "../../../src/asset_workbench/ui/static/panels/sound/effects/model.js";
import { commonOf, isRestSet, isShort, levelNow, loudGiven, loudNote, loudnessOf, redoneText, restText, stepsFrom, stopsAt } from "../../../src/asset_workbench/ui/static/panels/sound/effects/processing.js";
import type { Processing } from "../../../src/asset_workbench/ui/static/panels/sound/effects/processing.js";

// Takes as they were made and as they are now, in dB.
const take = (made: number | null, now?: number, dropped = false): Take => ({ id: "t", dropped, original_level_db: made, checks: now === undefined ? {} : { level_db: now }, processing: {} } as unknown as Take);
const effect = (name: string, processing: Processing, ...takes: Take[]): Effect => ({ id: name, who: "", name, processing, takes, tracks: [] } as unknown as Effect);

test("nothing set says how loud the takes were made, about, without those put aside", () => {
  assert.equal(loudGiven([effect("door", {}, take(-30.6), take(-33.2), take(-10, undefined, true))]), "\u221232 as made");
  assert.equal(loudGiven([effect("door", {})]), "as made");
  // The first step is one off what the field says, whatever was measured.
  assert.equal(stepsFrom([effect("door", {}, take(-31.5))]), -31);
  assert.equal(loudGiven([effect("door", {}, take(-32)), effect("coin", {}, take(-19))]), "\u221232 to \u221219 as made");
});

test("set differently, several say how loud they are now", () => {
  const some = [effect("door", { level: -20 }, take(-32, -20)), effect("coin", {}, take(-19))];
  assert.equal(commonOf(some, "level"), undefined);
  assert.equal(loudGiven(some), "\u221220 to \u221219 now");
});

test("takes that stop short of the level say where, one within a dB of it does not", () => {
  const knock = effect("knock", { level: -14 }, take(-30, -21), take(-30, -21.4));
  assert.equal(isShort(knock), true);
  assert.equal(loudNote([knock]), "These stop at about \u221221 dB: any louder and they would distort.");
  const some = effect("knock", { level: -14 }, take(-30, -21), take(-30, -14.6));
  assert.equal(loudNote([some]), "Some stop at about \u221221 dB: any louder and they would distort.");
  assert.equal(stopsAt(some.takes[1], some), null);
  assert.equal(loudNote([effect("rain", { level: -30 }, take(-23, -30))]), "made at about \u221223 dB");
});

test("what more holds is said on its line, the fades not while it loops", () => {
  assert.equal(restText([effect("door", {})]), "silence cut off");
  assert.equal(restText([effect("door", { trim: false, fade_out: 0.3 })]), "fades out 0.3 s, silence kept");
  assert.equal(restText([effect("rain", { loop: true, fade_out: 0.3 })]), "loops, silence cut off");
  assert.equal(restText([effect("rain", { loop: true }), effect("door", {})]), "not the same in all");
  assert.deepEqual([isRestSet([effect("door", { level: -20, loop: false })]), isRestSet([effect("door", { fade_in: 1 })])], [false, true]);
});

test("several are listed the loudest first, one nobody measured last", () => {
  const listed = loudnessOf([effect("new", {}), effect("door", {}, take(-32)), effect("knock", { level: -14 }, take(-30, -21))]);
  assert.deepEqual(listed.map(({ words, level }) => `${words} ${level}`), ["knock \u00b7 as loud as it gets \u221221 dB", "door \u221232 dB", "new no take yet"]);
  assert.equal(levelNow(effect("new", {})), null);
});

test("what was done to several says to how many, and how loud", () => {
  assert.equal(redoneText(5, { level: -20 }), "5 sounds redone at \u221220 dB");
  assert.equal(redoneText(1, { level: null }), "1 sound redone, as loud as it was made");
  assert.equal(redoneText(2, { loop: true }), "2 sounds redone");
  assert.equal(redoneText(0, { level: -20 }), "Kept for the takes you make next");
});
