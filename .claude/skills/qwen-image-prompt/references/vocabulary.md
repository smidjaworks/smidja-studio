# Vocabulary

Terms Qwen responds to reliably. Drawn from Alibaba's official text-to-image prompt guide, plus
game-art additions. Pick the smallest set that changes the image — stacking synonyms does nothing.

## Shot size

| Term                      | Use for                                             |
| ------------------------- | --------------------------------------------------- |
| `extreme close-up`        | facial detail, material texture, a single mechanism |
| `close-up`                | one subject filling the frame                       |
| `medium shot`             | subject balanced against its setting                |
| `long shot` / `wide shot` | environment dominant, subject for scale             |

## Perspective and angle

`eye level` (natural, neutral) · `low angle` (imposing, heroic) · `high angle` (diminished) ·
`bird's eye` (overhead, layout legibility) · `aerial` (landscape geography) ·
`orthographic front view` (flat, no perspective — icons and textures) ·
`isometric view` (game-board and tile art) · `three-quarter angle` (default for objects)

## Lens

| Term                    | Effect                             |
| ----------------------- | ---------------------------------- |
| `macro lens`            | tiny detail, shallow depth         |
| `ultra-wide angle lens` | expansive space, edge distortion   |
| `telephoto lens`        | compressed depth, isolated subject |
| `fisheye lens`          | deliberate barrel distortion       |

Skip lens terms entirely for flat asset work — they fight orthographic framing.

## Lighting

`sunlight` · `moonlight` · `starlight` · `golden hour` · `overcast diffuse light` ·
`backlight` (silhouette, halo) · `rim light` (edge separation) · `neon light` (urban, cyberpunk) ·
`ambient light` (soft, directionless) · `even diffuse studio lighting` (the asset default) ·
`three-point lighting` · `volumetric god rays`

Always name a direction when it matters: "hard rim light from the upper left".

## Style

`realistic` · `photorealistic` · `cinematic` · `painterly` · `stylized concept art` ·
`cel-shaded` · `3D cartoon style` · `C4D rendering` · `clay style` · `ceramic` ·
`pixel art` · `isometric game art` · `watercolor` · `ink painting` · `Chinese ink style` ·
`Gongbi painting` · `pointillism` · `origami` · `surrealist style` · `post-apocalyptic style`

## Material and surface

`brushed metal` · `oxidized copper` · `patinated bronze` · `worn leather` · `frosted glass` ·
`rough-hewn stone` · `damp moss` · `peeling paint` · `hammered iron` · `woven linen` ·
`polished lacquer` · `matte plastic` · `chipped enamel`

Materials outperform adjectives. "oxidized copper hinges" beats "old-looking hinges".

## Terms that conflict — never combine

- `photorealistic` + any illustration style (`cel-shaded`, `watercolor`, `pixel art`)
- `orthographic` / `flat` + any lens term or `depth of field`
- `seamless tileable` + `vignette`, `dramatic lighting`, or a named focal point
- `even diffuse lighting` + `hard rim light` / `dramatic shadows`
- More than one art-movement style at once — the model averages them into mush

## Words that do nothing here

`masterpiece`, `best quality`, `8k`, `ultra detailed`, `award winning`, `trending on artstation`,
`highly detailed`. These are CLIP-era tokens. Qwen's encoder reads them as literal claims and
they buy no quality. Describe the actual detail instead.
