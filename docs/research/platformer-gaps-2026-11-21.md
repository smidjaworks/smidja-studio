# Smidja Studio: what a 2D platformer studio still needs (2026-11-21)

A research report, not a spec. What was picked from it is in [next-steps](../next-steps.md),
§2, *From the platformer gap report*; each item still goes through a design canvas first.

## Context
Question asked: what does Smidja Studio lack before it is a full product for making game assets, judged
against how indie studios actually make 2D platformers. Sources: the repo (`README.md`,
`docs/next-steps.md`, `docs/spec/sections/{edit,level,game}.md`) and a web search (studio tool
chains, AI asset tools in 2026, Steam's rules).

## How indie studios make a platformer (2026)
- **Art:** Aseprite (pixel) or Krita/Photoshop (HD), with a fixed palette and a fixed pixel size.
  Characters are frame animation, or skeletal (Spine / DragonBones / Godot Skeleton2D) for HD.
- **Levels:** LDtk or Tiled with **auto-tile rules** (an IntGrid/terrain layer gets edge tiles picked
  for it: 16-tile and 47-tile "blob" sets), or the engine's own TileMap terrains. Collision is a
  separate layer: solid, one-way, slopes, hazards.
- **Engine:** Godot, Unity or GameMaker. Defold, Phaser and Bevy are smaller.
- **Game feel data on the frames:** per-frame hitboxes and hurtboxes, frame events (footstep, spawn
  a hit, cancel window), and animation states that link up (idle → run → jump_start/loop/land).
- **AI tools in 2026** (PixelLab, Ludo, Scenario, Sprite Fusion): good at single stills. Weak at
  **frames that stay the same character**, **seamless tilesets** and **staying in one style**.
  The usual way to work is to generate many and keep a few, then clean up by hand.
- **Shipping:** Steam's AI form (Jan 2026) asks for a declaration of *pre-generated* AI content that
  players see or hear, so the studio has to know which shipped assets came from a model.

## What Smidja already covers
Ideas board and chat, prompts, ComfyUI renders (stills, clips, music), the video → frames →
cutouts → sheet chain, a pixel editor with layers, anchors (pivot, hitbox, hurtbox, points), a
catalog of what the game needs, levels (parallax, tile layers with solid/one-way, play mode),
story, recolour, palettes, exports for Godot, Unity, Aseprite, Tiled and JSON, and an MCP server.
That is broader than any of the AI tools above. The gaps are in the last steps: what makes assets
usable in a real game.

## Gaps, ranked for a platformer

### Direction: work with Tiled, do not replace it (user, 2026-11-21)
Tiled lays out the levels. Smidja makes what goes into them and carries the result to the
engine. The level place keeps parallax, play mode and the Godot export, and does not grow into a
tile editor. In practice:
- **Smidja → Tiled:** each tileset is written as its own `.tsx`, with **Wang sets** (terrain) so
  Tiled's terrain brush autotiles. Each tile gets a collision object and a `collision` custom
  property (solid, one_way, hazard). Characters, props and enemies go out as **object templates**
  (`.tx`) using their sprites. The catalog's kinds go out as custom types in a `.tiled-project`.
  All of this is written into the game folder through `GameFolder`, beside the `.tmx` that
  `export_tiled` already writes.
- **Tiled → Smidja:** read a `.tmx` back (watch its mtime) into the level place, for play mode and
  the Godot export. Tiled is the source for the tile layers and objects. Smidja stays the source
  for the pictures.
- **Inside Tiled (later):** a Tiled JS extension calls the app's local API: *render a tile here*,
  *open this sprite in Smidja*, *refresh tilesets*.
- An LDtk exporter drops off the list. Tiled is the one level editor we support.

### Tier 1: without these a platformer studio cannot work in it day to day
1. **Tilesets made for autotiling.** level.md lists it as not built: terrain, *render a
   tileset…*, *make one from a sheet*. Needed: a 16-tile and a 47-tile blob template, a ComfyUI
   pipeline that renders a seamless tileset to fit the template (using the existing seam mend and
   edge check), then the Tiled `.tsx` with Wang sets described above, and Godot `TileSet` terrains
   for the direct export. This is board 4 (tiles, scene, 9-slice), still open.
2. **Hitboxes and frame events out to the engine.** The anchors are drawn and packed into the atlas,
   but `export-model` carries no per-frame points or shapes, so they never reach Godot or Unity.
   Add per-frame shapes, points and events (board 5B) to export-model, then write Godot
   `Area2D`/`CollisionShape2D` keyed in an `AnimationPlayer`, method tracks for the events, and the
   same in the Unity and JSON adapters.
3. **Animation states and chained parts.** A run kept in parts (`jump_start`, `_loop`, `_end`) goes
   out as one played-once animation. Export the parts chained, plus a starter state machine
   (a Godot `AnimationTree`, a Unity Animator controller).
4. **Frames that stay the same character, and one style.** The market's main weak point and the
   place to stand out. Already designed: 9A character LoRA, 11B Style tab (palette drift ΔE),
   11C pixel-art fold (grid, stray pixels, outline), 8B compare downscales, 5A in-betweens.
   Order: 11C → 11B → 9A.

### Tier 2: the integrations studios ask for
5. **The Tiled round trip**, as in the direction above: tilesets, templates and project types
   out; the `.tmx` read back. Opening an exported `.tmx` in Tiled by hand is owed already
   (next-steps §6).
6. **Aseprite round trip** (13C): write a `.aseprite`, watch for changes, bring the changed frames
   back as a derive. Most pixel artists will not give Aseprite up.
7. **More engines**: a GameMaker adapter (big in platformers), then Defold or Phaser. Each is one
   adapter, model in and text out, with golden files.
8. **Sounds out to the game**: sounds are kept but never exported; also an SFX pipeline
   (jump, hit, coin) next to the music one.
9. **One Godot folder with a live link for the whole game** (game.md, open), not a folder asked
   for on each export. *Picked and built 2026-11-21* (canvas 4EPkR2t7, 1A + 2A + 2B + 5A): a game
   opened on its Godot project keeps its work in `smidja/` and syncs its art into the art folder
   ([ADR 0006](../adr/0006-a-game-inside-its-godot-project.md)).

### Tier 3: product and shipping
10. **AI provenance report**: from the lineage already kept, list which shipped assets came from a
    model (which model and pipeline) and which were drawn by hand. This answers Steam's AI form.
11. **Normal maps (2A/2B) and effects sheets (7A)**: lit 2D and VFX, which most platformers now have.
12. **UI kit**: 9-slice (12B), an icon set from a list (7B), bitmap font from a picture.
13. **Store assets**: Steam capsule sizes, GIF and trailer clips from the existing H3 pipeline.
14. **Release basics** (next-steps §0): tag 1.0, first-run docs naming each workflow's models
    and custom nodes, third-party notices. A product needs these before any new feature.

### AI we could use more (all local, through ComfyUI pipelines or the LLM we already call)
What we use today: Qwen-Image / Edit / Layered, MiniMax H3 (video) and Music 3, an LLM for
prompts, describe, chat and the recipes planner. What else would close the gaps above:

**Generation models (new pipeline kinds)**
- **Image → 3D → sprites** (TRELLIS.2 / Pixal3D are native in ComfyUI 0.34): make a mesh from the
  character's portrait, then render 8 directions and any pose with the same camera and light.
  This fixes the turnaround problem (Qwen Edit makes up the hidden side) and gives true
  directions. It also bakes normal and AO maps, which feeds normal maps (2A/2B) for free.
- **Pose-driven frames** (DWPose + ControlNet, board 4B): one walk becomes every character's walk.
  This is the open-model answer to keeping frames on one character.
- **Character and style LoRAs** (9A): one trained per character or per game style. Community
  sprite-sheet LoRAs for FLUX.2-klein already exist as a base.
- **In-betweens** (RIFE/FILM, 5A) and **depth/normals** (DSINE, Marigold) for lit 2D.
- **SFX** (Stable Audio Open, MMAudio, which syncs sound to a clip): jump, hit, coin, footsteps.
  The music pipeline's shape can be reused for this.
- **Voices** (Kokoro, Chatterbox TTS): bark lines and dialogue from the story place.
- **Better cutouts** (BiRefNet / RMBG-2.0, SAM 2): segmentation beside the keying methods, and
  splitting a character into parts (arm, weapon) for attach layers.
- **Seamless tiles**: tiling-mode sampling (circular padding) plus Qwen Edit filling the 47-blob
  template one edge at a time.

**The LLM and vision side (no new models)**
- **A QA reviewer**: a vision model scores each frame against the character's portrait (likeness
  already exists), checks palette drift, and flags off-model frames before pack (8A, automated).
- **Level drafting into Tiled**: the agent places platforms, enemies and pickups in a `.tmx` from a
  description or the story's beat, and a person finishes it in Tiled. This uses the agent tools
  and MCP we already have.
- **A Tiled MCP / extension bridge**: Claude or the board chat working on the open Tiled map.
- **Game data writing**: item stats, enemy descriptions, dialogue and localisation from the
  catalog, out as JSON beside the assets.
- **Recipes as AI pipelines**: *character from one picture → 3D → 8 directions → walk, jump,
  attack → sheet → Godot*. This is the planner's job (R9) and the product's headline.

Order for the AI side: image→3D directions (it unblocks the most), then SFX, then the QA reviewer,
then pose transfer and LoRA.

### Beyond characters: draw first, the pipeline renders on top
The idea: a person sets the layout with a rough drawing, and the model only paints it. This fixes
the main weakness of AI art (no control over composition) and reuses what exists: the board's
drawing, edit's pixel pencil and layers, the Qwen Edit pipelines, and the seam mend.
1. **Sketch → asset** (any kind): a scribble or lineart on the board or in edit, plus a prompt,
   goes to Qwen-Image-Edit or a scribble/lineart ControlNet, with a *how much to follow the
   drawing* slider. Pixel art: draw low-res, render high, then downscale and snap to the palette.
   Later, a live mode with a turbo model (Z-Image Turbo) that redraws as you sketch.
2. **Colour-region painting → background**: paint flat areas (sky, hills, trees, water) with a
   legend, and a segmentation-conditioned pipeline turns them into a painted background.
3. **Tiled blockout → art**: the solid and one-way tiles of a `.tmx` become a mask, and a
   depth/lineart pipeline paints the level over it, so the art matches the collision. Two outputs:
   (a) a painted level (big painted pieces, as in Ori or Hollow Knight) as a Tiled image layer, or
   (b) the material regions turned into a 47-blob tileset.
4. **Tileset from one tile**: one sample tile, or a small drawing of it, becomes a seamless tile
   (circular padding), then edge and corner tiles are inpainted into the blob template.
5. **Parallax backgrounds**: a panorama outpainted sideways until it loops, split by depth (a depth
   model or Qwen-Image-Layered) into far, middle and near layers, with the seam mended.
6. **Variants of one asset**: night, rain, autumn, ruined, through Qwen Edit, so a level gets a new
   biome without a new layout. Tiles keep their grid.
7. **Props from the catalog's list**: barrels, crates, chests, signs in one style-locked batch,
   each fit to the tile grid. The same machinery as the icon set (7B).
8. **Living scenery**: water, torches, grass, waterfalls as short H3 clips made to loop, then frames
   and an animated tile or sprite.

My recommendation: 1 first, since every other item reuses it. Then 3 and 4 together, because
they are where Tiled and tilesets meet. Then 5.

### Left out on purpose
Skeletal animation (Spine-like rigs) is a product of its own; an exporter would come later. Not
needed yet: version control or team features (local, single user) and gameplay or physics tuning
(the engine's job).

## Recommended order
§0 release basics → 1 autotile tilesets → 5 Tiled round trip → 2 hitboxes/events out → 3 states → 11C/11B
→ 10 provenance → 6 Aseprite round trip → the rest.


## Sources
- [Autotiling, Unity 2D Tilemap Extras](https://docs.unity3d.com/Packages/com.unity.2d.tilemap.extras@4.3/manual/AutoTile.html)
- [LDtk tutorial, bevy_ecs_ldtk](https://trouv.github.io/bevy_ecs_ldtk/main/tutorials/tile-based-game/create-your-ldtk-project.html)
- [A Practical Guide to Tiles, GameMaker](https://www.yoyogames.com:443/en/blog/practical-guide-tiles)
- [AI 2D Game Asset Generator: What Works in 2026](https://www.summerengine.com/blog/ai-2d-game-asset-generator)
- [AI pixel art generation 2026](https://freegamesprites.com/news/ai-pixel-art-generation-2026-tools-and-workflows)
- [Sprite Fusion, Phaser news](https://phaser.io/news/2026/08/sprite-fusion-tilemap-editor-phaser)
- [TRELLIS.2 and Pixal3D native in ComfyUI](https://blog.comfy.org/p/trellis2-and-pixal3d-are-now-native)
- [ComfyUI v0.34 adds Pixal3D and TRELLIS.2](https://magica.com/news/comfyui-native-pixal3d-trellis2-image-to-3d)
- [Pixel sprite sheet LoRA (32x48 walk/combat)](https://huggingface.co/Leon1000/pixel_spritesheet_4walk_combat_32x48_v1)
- [ComfyUI game asset pipeline for indies, 2026](https://www.strayspark.studio/blog/comfyui-game-asset-pipeline-indie-2026)
- [Steam AI disclosure update, PC Gamer](https://www.pcgamer.com/software/ai/steam-updates-ai-disclosure-form-to-specify-that-its-focused-on-ai-generated-content-that-is-consumed-by-players-not-efficiency-tools-used-behind-the-scenes/)
- [Steam AI rules rewritten, VGC](https://www.videogameschronicle.com/news/valve-has-significantly-rewritten-steams-rules-for-how-developers-much-disclose-ai-use)
