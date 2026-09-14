---
name: sprite-prompt-variations
description: >
  Take one image-generation prompt for a game sprite (or a rough sprite idea) and return a
  series of finished variation prompts: smaller or older versions, missing or extra features,
  elemental and spirit forms, biome and rarity variants, and so on. Use when the user wants
  "variations", "iterations", "more ideas", "a set of", or "other versions" of a sprite
  prompt, for example "vary this prompt", "give me variants of this deer", or "iterate on
  this sprite".
---

# Sprite prompt variations

Take one sprite prompt and fan it out into a series of distinct, pasteable variation prompts.
The input prompt is the **anchor**: it fixes the art style, the framing, and the background
that every variation keeps. Only the subject changes.

Paths in this file are relative to the skill directory. Sibling prompt skills live next to this
one in `.claude/skills/`.

## Output contract

Non-negotiable. Violating this is the main way to fail this skill.

- Emit **8 variations** unless the user asks for a different number.
- Each variation is a bare one-line label (`Fawn — young, small, antlers not grown yet`)
  followed by one fenced code block holding the full prompt. Nothing else: no intro, no
  summary, no closing notes, no settings, no negative prompt.
- Every block is a **complete prompt**, pasteable on its own. Never a diff, never "same as
  above but…".
- **Do not ask clarifying questions.** Pick the axes yourself and generate. Sole exception: the
  input names no visual subject at all.
- If the user asks for more, continue from where the last batch stopped and do not repeat a
  variation already given in this conversation.
- If the user picks one variation to iterate on ("more like the spirit deer"), that variation
  becomes the new anchor.

## Step 1 — find the target model and load its skill

Formatting rules for a model belong to that model's prompt skill, not to this one. Before
writing anything, decide the target model and read its skill:

| Signal                                                                  | Target model         | Skill to read                                  |
|-------------------------------------------------------------------------|----------------------|------------------------------------------------|
| User names Qwen, or the prompt is 1–3 plain sentences for an image      | Qwen image           | `../qwen-image-prompt/SKILL.md`                |
| User names MiniMax, H3, or Hailuo, or the prompt has H3's named fields  | MiniMax H3 (video)   | `../minimax-h3-prompt/SKILL.md`                |
| User names another model and a matching `*-prompt` skill exists         | That model           | that skill's `SKILL.md`                        |
| Rough idea, no model named, no pasted prompt                            | Qwen image (default) | `../qwen-image-prompt/SKILL.md`                |
| User names a model with no sibling skill                                | That model           | none; mirror the pasted prompt's own structure |

List `.claude/skills/` if unsure what exists. When a sibling skill applies:

- Read its `SKILL.md` in full, plus any reference it says to read for sprite or game-asset work
  (for Qwen, `references/game-recipes.md`).
- Apply its method, rules, and strip list to **every** variation. Its word-count range, clause
  ordering, and banned constructions all hold.
- Its output contract is replaced by this one. Emit the labelled blocks described above, not its
  single block.
- If the input is a rough idea rather than a prompt, first build the anchor with that skill's
  method, then vary it. Do not emit the anchor itself.

## Step 2 — split the anchor

Separate the anchor prompt into two parts:

- **Locked:** artifact type (`2D pixel art sprite`), view and framing, background, lighting,
  palette or resolution cues, and the style-and-finish clause. These are copied into every
  variation word for word, so the set reads as one game's assets.
- **Variable:** the subject noun and everything that describes the subject itself: size, age,
  anatomy, colour, material, pose, props, and state.

If the anchor lacks a locked part the target skill expects, such as a background for a sprite,
add it once and reuse it identically in every variation.

## Step 3 — pick the variations

Choose from the axes in `references/variation-axes.md`. Rules:

- **Spread across axes.** A batch of eight touches at least five different axes. Eight colour
  swaps is a failure.
- **One or two changes per variation.** Enough to be a clearly different sprite, few enough to
  stay on-model. "Spirit deer" is one axis. "Tiny crystal spirit fawn in winter" is four and
  belongs in a later batch.
- **Silhouette first.** Prefer changes that alter the outline, such as size, antlers, wings, or a
  mount, over changes visible only in colour. At sprite scale the outline is what a player reads.
- **Keep the subject recognisable.** A variation of a deer is still a deer: a fawn, a skeletal
  deer, a moss-covered deer. A deer-shaped dragon is out unless the user asks for wild ideas.
- **Honour the user's hints.** If the request lists directions ("small deer, no antlers, spirit
  deer"), those come first and the remaining slots fill from other axes.
- **Order from near to far.** Start with grounded changes to size and anatomy, move through
  season, biome, and gear, and finish with fantasy forms.

## Step 4 — write each variation

- Rewrite only the subject part. Put the locked parts back unchanged, in the position the target
  skill's ordering gives them.
- Describe what **is** there, never what is missing, when the target skill forbids negation.
  Qwen does: "no antlers" makes it draw antlers. Write "a doe with a smooth rounded head and
  tall alert ears" instead.
- Name the concrete visual consequence of the idea. "Spirit deer" alone is vague. "A translucent
  pale-cyan deer whose legs fade to mist, faint glowing motes along its back" is a sprite.
- Keep the label short: a name, a dash, and a few words saying what changed.

## Before emitting, check

- Exactly the requested number of variations, each labelled, each a single fenced block.
- The locked clauses are word-for-word identical across all blocks.
- Every block passes the target skill's own rules: length, ordering, negation, stripped syntax.
- At least five axes across a batch of eight. No two variations differ by colour alone.
- Nothing outside the labels and blocks.

## References

- `references/variation-axes.md` — the axis catalogue for creatures, characters, items, and
  props, a silhouette ranking, and a worked deer example. Read it every time.
