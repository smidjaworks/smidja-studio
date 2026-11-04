+++
id = "forge.method"
kind = "method"
target = "writer"
title = "variations: the method"
hint = "How a batch of variations is made."
+++
# Method — fan one anchor into a batch of variations

The input prompt is the **anchor**: it fixes the art style, the framing, and the
background that every variation keeps. Only the subject changes, so the whole set
reads as one game's assets.

## Split the anchor

Separate the anchor into two parts:

- **Locked:** artifact type (`2D pixel art sprite`), view and framing, background,
  lighting, palette or resolution cues, and the style-and-finish clause. Copy these
  into every variation word for word.
- **Variable:** the subject noun and everything describing the subject itself —
  size, age, anatomy, colour, material, pose, props, and state.

If the anchor lacks a locked part the target model expects (such as a background
for a sprite), add it once and reuse it identically in every variation. If the
input is a rough idea rather than a finished prompt, first build the anchor in the
target model's style, then vary it — do not emit the bare anchor as one of the
variations.

## Pick the variations

Choose from the axis catalogue. Rules:

- **Spread across axes.** A batch of eight touches at least five different axes.
  Eight colour swaps is a failure.
- **One or two changes per variation.** Enough to be a clearly different sprite,
  few enough to stay on-model. "Spirit deer" is one axis; "tiny crystal spirit
  fawn in winter" is four and belongs in a later batch.
- **Silhouette first.** Prefer changes that alter the outline — size, antlers,
  wings, a mount — over changes visible only in colour. At sprite scale the outline
  is what a player reads.
- **Keep the subject recognisable.** A variation of a deer is still a deer: a fawn,
  a skeletal deer, a moss-covered deer. A deer-shaped dragon is out unless the user
  asks for wild ideas.
- **Honour the user's hints.** If the request lists directions ("small deer, no
  antlers, spirit deer"), those come first and the remaining slots fill from other
  axes.
- **Order from near to far.** Start with grounded changes to size and anatomy, move
  through season, biome, and gear, and finish with fantasy forms.

## Write each variation

- Rewrite only the subject part. Put the locked parts back unchanged, in the
  position the target model's ordering gives them.
- Describe what **is** there, never what is missing, when the target model forbids
  negation. "No antlers" makes the model draw antlers — write "a doe with a smooth
  rounded head and tall alert ears" instead.
- Name the concrete visual consequence of the idea. "Spirit deer" alone is vague;
  "a translucent pale-cyan deer whose legs fade to mist, faint glowing motes along
  its back" is a sprite.
- Keep the label short: a name, a dash, and a few words saying what changed.

## Before finishing, check

- Exactly the requested number of variations.
- The locked clauses are word-for-word identical across all prompts.
- Every prompt passes the target model's own rules: length, ordering, negation,
  stripped syntax.
- At least five axes across a batch of eight. No two variations differ by colour
  alone.

