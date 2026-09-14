# Variation axes

Pick from these when fanning out a sprite anchor. Each axis is one kind of change. A variation
uses one or two axes. A batch of eight uses at least five.

## Creatures and characters

| Axis               | What changes                        | Examples                                                          |
|--------------------|-------------------------------------|-------------------------------------------------------------------|
| Size and age       | scale, proportions, maturity        | fawn, yearling, massive elder, runt, titan                        |
| Anatomy            | features added, removed, or resized | antlerless doe, huge branching rack, one broken antler, six legs  |
| Build              | body type                           | slender, heavy-necked, lanky, stocky                              |
| Coat and pattern   | markings, not base colour           | spotted, striped, piebald, albino, melanistic                     |
| Season             | seasonal state of body and props    | frosted winter coat, velvet antlers, autumn leaves in the antlers |
| Biome              | adaptation to a place               | desert sandy, swamp mossy, tundra shaggy, pale cave-dwelling      |
| Element            | elemental infusion                  | fire, ice crystal, storm, stone, water                            |
| Spirit and myth    | supernatural form                   | translucent spirit, glowing forest guardian, star-speckled        |
| Undead and corrupt | decay or taint                      | skeletal, rotting, void-corrupted with dark cracks                |
| Material           | made of something else              | crystal, carved wood, clockwork, stone statue, origami            |
| Rarity tier        | escalating ornament for loot tiers  | plain common, rare with gold trim, legendary with an aura         |
| Role and gear      | tamed, equipped, domesticated       | saddled mount, armoured war stag, pack animal with bags           |
| State and mood     | temporary condition                 | wounded, sleeping, enraged, starving, glowing eyes                |
| Faction            | culture or allegiance marks         | druid runes, royal banner, bandit war paint                       |

## Items and props

| Axis      | Examples                                           |
|-----------|----------------------------------------------------|
| Condition | pristine, worn, rusted, broken, repaired with rope |
| Tier      | wooden, iron, steel, gold, enchanted               |
| Element   | flaming, frozen, electrified, poisoned             |
| Size      | miniature, oversized, two-handed                   |
| Culture   | elven curved, dwarven blocky, orcish crude, sci-fi |
| Contents  | empty, half-full, overflowing, glowing             |

## Silhouette ranking

At sprite resolution only the outline and one or two colour masses read. Rank candidates by how
much they change the outline:

| Outline change | Examples                                            |
|----------------|-----------------------------------------------------|
| Strong         | size, antlers or horns, wings, mount or rider, pose |
| Medium         | mane, tail, armour, props held or carried           |
| Weak           | colour, pattern, small markings, eye colour         |

A batch should be mostly strong and medium changes. Use a weak change only paired with another
axis.

## Worked example

**Anchor (Qwen):**
```
A 2D pixel art game sprite of a deer with large branching antlers, full body in side view facing
right, centered on a flat white background. Even flat lighting. Crisp 16-bit era pixel art with
a limited earthy palette and a dark one-pixel outline.
```

**Locked:** "A 2D pixel art game sprite of" and "full body in side view facing right, centered
on a flat white background. Even flat lighting. Crisp 16-bit era pixel art with a limited earthy
palette and a dark one-pixel outline."

**Variable:** "a deer with large branching antlers".

**Eight picks, near to far:**

| Label         | Axes            | Subject text                                                                  |
|---------------|-----------------|-------------------------------------------------------------------------------|
| Fawn          | size and age    | a small spotted fawn with oversized ears and short thin legs                  |
| Doe           | anatomy, build  | a slender doe with a smooth rounded head and tall alert ears                  |
| Elder stag    | size, anatomy   | a massive elder stag with a huge many-pointed rack and a grey muzzle          |
| Winter stag   | season          | a deer in a thick frosted winter coat with icicles hanging from its antlers   |
| Moss deer     | biome, material | a deer covered in green moss with small ferns growing from its antlers        |
| War mount     | role and gear   | a deer wearing a leather saddle and a bronze chest plate                      |
| Spirit deer   | spirit and myth | a translucent pale-cyan spirit deer whose legs fade to mist, glowing motes    |
| Skeletal deer | undead          | a skeletal deer of bleached bones with faint green light in its eye sockets   |

**One finished block, as emitted:**

Spirit deer — translucent, glowing, legs fade to mist

```
A 2D pixel art game sprite of a translucent pale-cyan spirit deer whose legs fade to mist, with
faint glowing motes along its back and antlers, full body in side view facing right, centered on
a flat white background. Even flat lighting. Crisp 16-bit era pixel art with a limited earthy
palette and a dark one-pixel outline.
```
