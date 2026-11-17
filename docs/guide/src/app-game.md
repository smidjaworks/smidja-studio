# Game

The open game's own setup: disk use, ComfyUI pipelines, footage folders and tags. Settings shared by every game stay in the title bar's settings.

## Tabs

- **disk**: how much room each frame set takes, and what can be cleared. See [Disk](app-disk.md).
- **pipelines**: every ComfyUI workflow the game can use: the game's own, the shared ones and the bundled starters. Each row says what it is used for and whether your ComfyUI has the nodes and model files it needs, and names what is missing. You can filter by kind, import, copy between the game and the shared folder, set the kind by hand, or remove. Generate's **manage pipelines…** opens this tab.
- **footage sources**: the footage folders the game reads. Removing one only stops listing it; nothing is deleted.
- **tags**: every tag the game uses, on catalog items, assets, saved prompts and renders, with how many of each carry it. Tags that look alike (`pixel-art`, `pixelart`, `pixel art`) are marked: **merge** them into one, or say **not the same**. **Rename** or **merge into** changes the tag everywhere at once and remembers the old spelling, so typing `pixelart` later saves `pixel-art`. **Remove** takes a tag off everything; **show in assets** opens the assets with that tag. Search the tags, show only the ones that look alike or are used once, or add a **new tag…** before anything carries it.
- **about**: the game's name and folder, and its **view**: side view (a platformer's camera, characters face left and right), top-down or isometric. The catalog's **sides** lays out each character by it, a new character is offered the direction counts that fit, and **change view** asks for each side from that camera.

When you import a pipeline, a message says if your ComfyUI is missing anything. The file is imported either way.

A pipeline that is already in the game (or already shared) is not imported a second time, even under another file name: the message names the file that has it. The game and the shared folder can each hold their own copy. A workflow saved with ComfyUI's plain **Save** is refused too: save it with **Save (API Format)**.
