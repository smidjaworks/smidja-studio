# Godot half: shot list

The second half of the `godot-import` video, recorded by hand in the Godot editor after the app
half (`scenario.yaml`) has written into `J:/smidja-demo/godot-sample`. That sample project is
outside the repo; its README says which node takes what.

One shot per row, in order. The caption is what the viewer reads under the shot: `join.py`
reads this table for the combined subtitles, so keep a caption to one line and the `#` column
numbered. Record at 1440x860 or anything 16:10-ish; `join.py` scales and pads to the app half.

| #   | caption                                                 | what to do                                                                                                                                                                                  |
| --- | ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | The export's files appear in Godot's FileSystem dock    | Open the project (imported once beforehand, off camera). Unfold `sii/` and `levels/meadow/` in the FileSystem dock; hover `assets.json`.                                                    |
| 2   | walk.tres is a SpriteFrames with one animation, walk    | Double-click `res://sii/walk.tres`. The SpriteFrames panel opens: the `walk` animation, its frames, its speed.                                                                              |
| 3   | Drop it on the player's AnimatedSprite2D                | Open `main.tscn`, select `Player/Sprite`, drag `walk.tres` from the dock onto *Sprite Frames* in the Inspector.                                                                             |
| 4   | Sii walks right in the editor                           | In the SpriteFrames panel press ▶ (play) on `walk`; let it loop twice.                                                                                                                      |
| 5   | The level comes as a Godot scene                        | Open `res://levels/meadow/meadow.tscn`: the Scene dock shows `Sii` (AnimatedSprite2D), `Spawn` and `Camera2D`.                                                                              |
| 6   | Its sprite autoplays the same walk                      | Press F6 (run current scene); Sii walks in place in the level. Close the window.                                                                                                            |
| 7   | Run the game: arrow keys walk her across the floor      | Press F5 (run project, `main.tscn`). Walk right, then left, then stop. Close the window.                                                                                                    |
| 8   | Tune the walk in Godot, so the file changes in the game | Back in `walk.tres`, raise the walk's FPS by two; Ctrl+S.                                                                                                                                   |
| 9   | Export again: the app sees what was changed in the game | Switch to the app, catalog › Coverage › export › game assets…, folder already chosen. The row says *changed in game*; the count line says *1 changed in the game*.                          |
| 10  | Keep the game's copy, or replace it                     | Hover *keep the game's* (chosen), then *replace*, under *files changed since the workbench wrote them*. Leave it on *keep the game's*, export, and show the toast saying the copy was kept. |

## Before recording

- Reset the sample: delete everything in `J:/smidja-demo/godot-sample` but `project.godot`,
  `main.tscn`, `player.gd` and `README.md`, then record the app half, then open the project in
  Godot once so the pictures import before the camera rolls.
- Godot's editor scale and theme as you use them; hide the Output panel's import noise.
- Shot 9 and 10 are the app again, recorded by hand in the same take, since the recorder cannot
  change a file in Godot between its scenes.
- Note where each shot starts in your recording: `join.py` spreads the captions evenly over it
  unless you give it the times (see the README).
