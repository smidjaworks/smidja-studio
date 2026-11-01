# Game

The open game's own setup: disk use, ComfyUI pipelines and footage folders. Settings shared by every game stay in the title bar's settings.

## Tabs

- **disk**: how much room each frame set takes, and what can be cleared. See [Disk](app-disk.md).
- **pipelines**: every ComfyUI workflow the game can use: the game's own, the shared ones and the bundled starters. Each row says whether your ComfyUI has the nodes and model files it needs, and names what is missing. You can import, copy between the game and the shared folder, set the kind by hand, or remove.
- **footage sources**: the footage folders the game reads. Removing one only stops listing it; nothing is deleted.
- **about**: the game's name and folder, and its **view**: side view (a platformer's camera, characters face left and right), top-down or isometric. The catalog's **sides** lays out each character by it, a new character is offered the direction counts that fit, and **change view** asks for each side from that camera.

When you import a pipeline, a message says if your ComfyUI is missing anything. The file is imported either way.
