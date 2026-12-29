// What the effects side of the sound place reads off its answer (panels/sound/effects/model.ts): the
// sounds and the actions with none as one list, how an address names one, how they are grouped, what
// the game plays of each, and which typed sounds can be added.

import assert from "node:assert/strict";
import { test } from "node:test";
import { actionGroups, effectAt, effectsOf, heardIn, lacksOf, lengthText, owedText, personGroups, srcOf, typedSound, withAdded, withNamed } from "../../../src/asset_workbench/ui/static/panels/sound/effects/model.js";
import type { EffectsAnswer, Take } from "../../../src/asset_workbench/ui/static/panels/sound/effects/model.js";

type Sound = EffectsAnswer["sounds"][number];
type Action = EffectsAnswer["actions"][number];

const take = (id: string, more: Partial<Take> = {}): Take => ({ id, description: "", asked_seconds: 1, seconds: 0.8, in_use: false, dropped: false, frame: null, library_id: null, checks: {}, processing: {}, original_level_db: null, ...more } as Take);
const sound = (id: string, more: Partial<Sound> = {}): Sound =>
  ({ id, character_id: null, character: null, anim_type_id: null, animation: null, name: id, description: "A thud.", seconds: 1, state: "to_make", why: [], takes: [], tracks: [], plays_seconds: null, processing: {}, ...more });
const action = (name: string, more: Partial<Action> = {}): Action =>
  ({ character_id: "imp", anim_type_id: name, name, description: `its ${name}`, seconds: 0.7, plays_seconds: 0.7, tracks: [], ...more });
const track = { library_id: "file1", name: "moss step 1", frame: null };

const answer: EffectsAnswer = {
  characters: [{ character_id: "imp", name: "Moss Imp", about: "enemy" }, { character_id: "ember", name: "Ember", about: "" }],
  sounds: [
    sound("door_open", { state: "ready", takes: [take("t1", { in_use: true }), take("t2")] }),
    sound("s1", { character_id: "imp", character: "Moss Imp", anim_type_id: "attack", animation: "attack", state: "to_pick", takes: [take("t3")] }),
    sound("s2", { character_id: "ember", character: "Ember", anim_type_id: "attack", animation: "attack" }),
  ],
  actions: [action("idle"), action("walk", { tracks: [track] })],
  states: { to_make: 1, to_pick: 1, ready: 1, stale: 0 },
};
const effects = effectsOf(answer);

test("an action with no sound written is listed with the words it starts from, one with files is ready", () => {
  const idle = effectAt(effects, "imp:idle");
  assert.deepEqual([idle?.state, idle?.description, idle?.draft, idle?.who], ["none", "", "its idle", "Moss Imp"]);
  assert.equal(effectAt(effects, "imp:walk")?.state, "ready");
});

test("an address names an action the same before and after its sound is written", () => {
  assert.equal(effectAt(effects, "imp:attack")?.id, "s1");
  assert.equal(effectAt(effects, "s1")?.id, "s1");
  assert.equal(effectAt(effects, "imp:jump"), undefined);
});

test("a sound named in the catalog and not there yet is added for the address, one that is there is not", () => {
  assert.equal(withNamed(effects, answer.characters, "imp:~laugh").at(-1)?.name, "laugh");
  assert.equal(withNamed(effects, answer.characters, "imp:attack").length, effects.length);
  assert.equal(withNamed(effects, answer.characters, "nobody-here:~laugh").length, effects.length);
});

test("by character the sounds outside one come last, and whom one is written for comes first", () => {
  assert.deepEqual(personGroups(answer.characters, effects, null).map((group) => group.id), ["imp", "ember", "nobody"]);
  assert.deepEqual(personGroups(answer.characters, [], "nobody").map((group) => group.id), ["nobody"]);
  assert.equal(personGroups(answer.characters, effects, "nobody")[0].id, "nobody");
});

test("by action everybody's attack is one group", () => {
  const attack = actionGroups(effects).find((group) => group.id === "attack");
  assert.deepEqual(attack?.effects.map((effect) => effect.who), ["Moss Imp", "Ember"]);
  assert.equal(owedText(attack?.effects ?? []), "2 sounds · 1 to make · 1 to pick");
});

test("what is heard of each is its first take in use, or its first file", () => {
  assert.deepEqual(heardIn(effects).map(({ row, seconds }) => [row, seconds]), [["door_open", 0.8], ["imp:walk", null]]);
});

test("a typed sound may say how long it is, and is refused without a name, words or a length it can be", () => {
  assert.deepEqual(typedSound("cart_wheel (2 s): A wooden cart wheel."), { name: "cart_wheel", description: "A wooden cart wheel.", seconds: 2 });
  assert.deepEqual(typedSound("coin (0,5): One ring."), { name: "coin", description: "One ring.", seconds: 0.5 });
  assert.deepEqual(typedSound("coin: One ring."), { name: "coin", description: "One ring." });
  assert.equal(lacksOf("coin"), "it needs a name, a colon and what is heard");
  assert.equal(lacksOf("coin (40 s): One ring."), "a sound is 0.5 to 30 s long");
  assert.equal(lacksOf("coin (2 s): One ring."), null);
});

test("what is added to each is added once", () => {
  const once = withAdded("A thud.", " Close and dry. ");
  assert.equal(once, "A thud. Close and dry.");
  assert.equal(withAdded(once, "Close and dry."), once);
});

test("a take done anew has another address, whatever order its options come in", () => {
  const made = take("t9");
  const louder = take("t9", { processing: { level: -20, loop: true } });
  assert(srcOf(made).endsWith("/t9.wav"));
  assert.notEqual(srcOf(louder), srcOf(made));
  assert.equal(srcOf(take("t9", { processing: { loop: true, level: -20 } })), srcOf(louder));
});

test("a sound that loops says so where it says how long it is", () => {
  const [rain] = effectsOf({ ...answer, sounds: [sound("rain", { seconds: 12, processing: { loop: true } })] });
  assert.equal(lengthText(rain), "asked for 12 s, loops");
});
