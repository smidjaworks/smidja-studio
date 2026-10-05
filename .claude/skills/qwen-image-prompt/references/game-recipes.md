# Game asset recipes

One template plus a worked before/after per asset type. Imitate the finished prompts — they are
the pattern, the rules in SKILL.md are just the reasoning behind them.

---

## Item / UI icon

**Template:** `a game icon of {subject with materials and wear}, {single centered framing},
{background}, {lighting}, {style and finish}`

Key moves: artifact type first, exactly one subject, flat background named positively, no cast
shadow (say "evenly lit, no cast shadow" — not "no shadow" alone), consistent line weight so a
set stays coherent.

**In:** rusty sci-fi supply crate icon

**Out:**
```
A game icon of a dented steel supply crate with oxidized copper hinges and peeling orange
stencil paint, shown as a single object centered in frame at a slight three-quarter angle,
on a flat neutral white background. Even diffuse studio lighting, no cast shadow. Clean
semi-realistic 3D render with crisp edges and a consistent medium outline.
```

---

## Character concept / turnaround

**Template:** `a character concept sheet showing {N} full-body views of {character}, in a row
left to right: {view order}, {pose}, {background}, {lighting}, {style}`

Key moves: state the view count and the left-to-right order explicitly — vague counts get
whatever the model feels like. Name the pose ("relaxed A-pose") so views stay comparable.

**In:** three views of a goblin scout for a turnaround

**Out:**
```
A character concept sheet showing three full-body views of a wiry goblin scout in patched
leather armor with a bone-handled shortbow, arranged in a row left to right: front view,
three-quarter view, side view. Relaxed A-pose, identical scale and eye line across all three,
on a flat light grey background. Even neutral lighting. Painterly stylized fantasy concept art.
```

---

## Environment concept

**Template:** `environment concept art of {place}, {shot size and angle}, foreground {x},
midground {y}, background {z}, {time of day and weather}, {lighting}, {style and mood}`

Key moves: name the three depth planes separately — that is what buys you real depth instead of
a flat matte. Time of day does more work than any adjective.

**In:** abandoned overgrown space station corridor

**Out:**
```
Environment concept art of an abandoned space station corridor reclaimed by vegetation, wide
eye-level shot down the length of the hall. Foreground: a toppled maintenance drone half buried
in moss. Midground: buckled floor plating and hanging vines. Background: a shattered viewport
opening onto a pale gas giant. Cold blue daylight from the viewport against warm failing
emergency strips. Moody painterly sci-fi concept art.
```

---

## Seamless tileable texture

**Template:** `a seamless tileable texture of {material}, flat top-down orthographic view,
{scale cue}, even diffuse lighting, uniform across the whole frame, {style}`

Key moves: say "seamless tileable" and "orthographic" — perspective and vignetting are what break
tiling. "Uniform across the whole frame" suppresses the model's urge to add a focal point.

**In:** mossy stone wall texture

**Out:**
```
A seamless tileable texture of a mortared stone wall with damp moss in the joints, flat top-down
orthographic view with no perspective. Irregular grey granite blocks roughly hand-sized, evenly
distributed across the whole frame with no focal point and no vignette. Flat even diffuse
lighting. Photorealistic material scan.
```

---

## Sprite sheet / grid

**Template:** `a {rows}x{cols} grid of {subject variants}, uniform scale and framing in every
cell, even gutters, {background}, {lighting}, {style}`

Key moves: give the grid dimensions as digits. State that scale and framing are uniform, or the
cells drift. Describe the gutter so cells do not bleed together.

**In:** sprite sheet of potion bottles, a few colours

**Out:**
```
A 2x4 grid of fantasy potion bottles in eight colours: red, orange, yellow, green, cyan, blue,
violet, and white. Every bottle is the same corked round-bottomed flask shape, identical scale
and front-on framing in each cell, separated by even empty gutters, on a flat white background.
Even diffuse lighting, no cast shadows. Clean stylized game-asset render with a consistent
dark outline.
```

---

## Splash screen / key art with text

**Template:** `key art for {thing}, {scene}, {framing}, "{headline}" {placement and font class},
"{subline}" {placement}, {lighting}, {style}, no other text`

Key moves: every rendered word in double quotes, placement relational, font by class not brand,
lines short, and `no other text` at the end so the margins stay clean.

**In:** game over screen that says Game Over and Press Start

**Out:**
```
Key art for a game over screen: a cracked knight's helmet lying in ash, low three-quarter angle,
heavy negative space above. "GAME OVER" in large bold condensed sans-serif capitals across the
upper third, deep red. "PRESS START" in small widely-spaced sans-serif capitals at the bottom
edge, pale grey. Dim red rim light from the left against near-black. Grim stylized dark fantasy.
No other text.
```

---

## Quick reference

| Asset            | Non-negotiable moves                                                                     |
| ---------------- | ---------------------------------------------------------------------------------------- |
| Icon             | artifact type first, one subject, flat background, evenly lit, consistent outline weight |
| Character sheet  | explicit view count + left-to-right order, named pose, identical scale and eye line      |
| Environment      | shot size, three named depth planes, time of day                                         |
| Tileable texture | "seamless tileable", orthographic, uniform frame, no vignette                            |
| Sprite sheet     | grid dimensions as digits, uniform scale and framing, gutters described                  |
| Key art          | every string quoted, relational placement, font by class, `no other text`                |
