# The agent's tools

These are the tools an agent connected over MCP can use, by the groups you choose with `--tools`. You never need the names: ask in your own words, as [Working with an agent](app-agents.md) shows.

The last column says what a call does. **reads** changes nothing. **changes** adds or changes something at once; on a board, **undo** takes it back. **removes** takes things away. **starts a job** puts work on a line that runs for minutes, and answers before it is done.

A group also brings the lists its tools need, so it works on its own: **tags** brings the characters and the pictures, and a look at a picture, **recipes** the boards and the pictures, **renders** the pictures and a look at them, **sprites** the pictures and the characters, **catalog** the tags, and **board** the characters.

## Which game

These two are always there, whatever groups you choose. The board's chat does not have them, since it belongs to the game its board is in.

| Tool          | What it does                                                           | Kind    |
| ------------- | ---------------------------------------------------------------------- | ------- |
| `list_games`  | Your games, which ones are open, and which one the agent is working on | reads   |
| `choose_game` | Goes on in another game; your windows and your games stay as they are  | changes |

In a terminal, `smidjactl games` lists them, and `--game` before a command names one.

## Board

| Tool              | What it does                                                                       | Kind    |
| ----------------- | ---------------------------------------------------------------------------------- | ------- |
| `list_boards`     | The game that is open and its boards                                               | reads   |
| `read_board`      | A board as text: groups, notes, pictures, relations                                | reads   |
| `new_board`       | A new board, opened                                                                | changes |
| `add_picture`     | A picture from a file, the assets or a render                                      | changes |
| `add_note`        | A note or a page                                                                   | changes |
| `add_swatch`      | A row of named colours                                                             | changes |
| `add_drawing`     | Strokes of a pen, marker or highlighter                                            | changes |
| `add_sound`       | A kept track, as a card                                                            | changes |
| `add_character`   | A catalog character's card                                                         | changes |
| `add_group`       | A named group round some things                                                    | changes |
| `relate`          | A labelled arrow between two things                                                | changes |
| `edit_note`       | A note's or page's text                                                            | changes |
| `move_into_group` | Things into a group, or out                                                        | changes |
| `remove`          | Things or relations off a board                                                    | removes |
| `list_pictures`   | What there is to put on a board: renders, kept pictures, clips, sounds; searchable | reads   |
| `view_picture`    | Looks at a picture: on a board, kept, or a render                                  | reads   |
| `read_palette`    | A picture's main colours                                                           | reads   |

## Catalog

| Tool                | What it does                                                                                            | Kind    |
| ------------------- | ------------------------------------------------------------------------------------------------------- | ------- |
| `list_characters`   | The characters, with their ties, items and tags; one by name with its notes, artist, licence and height | reads   |
| `create_character`  | A new character                                                                                         | changes |
| `add_variation`     | Another form of a character                                                                             | changes |
| `relate_characters` | A tie between two characters                                                                            | changes |
| `give_item`         | An item for a character to hold or wear                                                                 | changes |

What these write goes into the catalog at once, and the board's undo does not take it back.

## Tags

| Tool          | What it does                       | Kind    |
| ------------- | ---------------------------------- | ------- |
| `list_tags`   | The tags, most used first          | reads   |
| `find_tagged` | What carries some tags             | reads   |
| `tag`         | Tags on, or off                    | changes |
| `tidy_tags`   | Merges and renames tags everywhere | changes |

`tidy_tags` can also take a tag off everything that carries it. Like the catalog's tools, the tag tools write at once, and the board's undo does not take their changes back.

## Recipes

| Tool           | What it does                                    | Kind         |
| -------------- | ----------------------------------------------- | ------------ |
| `list_recipes` | The recipes it can run                          | reads        |
| `run_recipe`   | Starts a recipe on a board, a group or a render | starts a job |
| `list_runs`    | How the recipe runs went, and what each made    | reads        |

## Renders

| Tool           | What it does                                                                                                                   | Kind         |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| `queue_render` | A render again with a new prompt or seed, an edit of a picture (with a second picture to go by), or a clip that starts from it | starts a job |
| `list_renders` | The render line: what waits, runs and is done, and on which ComfyUI                                                            | reads        |

If you have saved more than one ComfyUI, you can tell the agent which one to use ("make that clip in the cloud"). Unless you do, a render goes where its pipeline runs.

While the render line is paused (you paused it, the app restarted, or ComfyUI stopped answering), a render the agent asks for waits with the rest until you resume the line in jobs, and the agent is told so.

These four are for an agent only; the board's chat does not have them.

| Tool             | What it does                                                                                         | Kind         |
| ---------------- | ---------------------------------------------------------------------------------------------------- | ------------ |
| `generate`       | Something new from a prompt: a picture, a clip or a track                                            | starts a job |
| `list_pipelines` | The pipelines you have, what each makes, whether it needs a picture, and the ComfyUIs you have saved | reads        |
| `stop_render`    | Stops one job on the render line                                                                     | removes      |
| `keep_pictures`  | Keeps renders in your assets, as **keep** does                                                       | changes      |

An agent can also look up what else one pipeline can be set to, such as a song's tempo and key, and change it for what it generates. The pipeline itself stays as you saved it.

What an agent generates waits in assets with your other renders. Your own prompts and settings stay as you left them.

## Sprites

Everything it takes to turn a kept clip into a sprite sheet a character uses, one step at a time, as the frames places do. Each step is kept at once as the frame set's next version, so you can open the set and go back to any of them.

| Tool                 | What it does                                                                   | Kind    |
| -------------------- | ------------------------------------------------------------------------------ | ------- |
| `list_frame_sets`    | The frame sets: their frames, versions, and the sheets made from each          | reads   |
| `make_frame_set`     | A frame set from a clip (or a part of it), some pictures or a folder           | changes |
| `pick_frames`        | Keeps the frames that make the movement                                        | changes |
| `sequence_frames`    | Takes the frames you name, in the order they play, one more than once          | changes |
| `remove_background`  | Cuts every frame out of its background                                         | changes |
| `clean_frames`       | Takes out the stray pixels a cut leaves behind                                 | changes |
| `place_frames`       | Cuts every frame to one box, each at its own place, for a jump                 | changes |
| `size_frames`        | Every frame at one height with the feet on one line, so the sprite stays still | changes |
| `warp_frames`        | Lays a flat drawing on the floor or a wall of a room seen from a high corner   | changes |
| `make_sheet`         | Packs the frames into a sheet with their animation, kept in your assets        | changes |
| `assign_animation`   | Puts a sheet's animation into a character's walk, idle or any other slot       | changes |
| `unassign_animation` | Takes a character's animation of one kind out of the catalog                   | removes |

An agent also gets these two, which the board's chat does not have:

| Tool                | What it does                                             | Kind    |
| ------------------- | -------------------------------------------------------- | ------- |
| `view_frames`       | Looks at a set's frames side by side, to check each step | reads   |
| `set_frame_version` | Goes back to an earlier version of a set, or forward     | changes |

`assign_animation` and `unassign_animation` come with **catalog** too.

## The rest of the app

These are for an agent only. They do what you would do by hand in the app, and follow the same rules.

| Tool                 | What it does                                                                                                  | Kind         |
| -------------------- | ------------------------------------------------------------------------------------------------------------- | ------------ |
| `read_catalog`       | Lists areas, backgrounds, assets and ties with their notes, artist and licence, or what your game still needs | reads        |
| `edit_character`     | Changes a character, or gives it reference pictures and a portrait                                            | changes      |
| `save_catalog_entry` | Makes or changes an area, a background or an asset                                                            | changes      |
| `take_back`          | Takes an item back from a character, or unties two characters                                                 | removes      |
| `export_game`        | Says what an export into your game would write, then writes it when told to                                   | changes      |
| `list_saved`         | Lists your saved prompts or palettes                                                                          | reads        |
| `save_prompt`        | Saves a prompt, or changes a saved one                                                                        | changes      |
| `save_palette`       | Saves a palette                                                                                               | changes      |
| `rename_board`       | Gives a board a new name                                                                                      | changes      |
| `retry_render`       | Renders again only what a failed job did not make                                                             | starts a job |
| `read_colour_groups` | Finds which colours belong together in a picture or a frame set                                               | reads        |
| `edit_picture`       | Turns, flips, crops or recolours a picture, as a new one unless you say otherwise                             | changes      |
| `import_files`       | Brings pictures and sounds from your computer into your assets                                                | changes      |
| `change_frame_set`   | Copies, mirrors, recolours or renames a frame set                                                             | changes      |

## Voices and sound effects

These come while **sound** is on in settings › **features**, which is still being tried; the three for sounds need **sound effects** on there too. An agent cannot hear a recording, so it can check that the right words were said, but the choosing is yours.

| Tool           | What it does                                                                                        | Kind         |
| -------------- | --------------------------------------------------------------------------------------------------- | ------------ |
| `design_voice` | Makes a few voices for a character to choose from, from your description                            | starts a job |
| `list_lines`   | Lists the lines characters say, which still need recording, and their takes                         | reads        |
| `write_lines`  | Writes a character's lines, with the emotion and the intent each is said with                       | changes      |
| `record_lines` | Records lines, a few takes of each                                                                  | starts a job |
| `list_sounds`  | Lists the sound effects, which still need making, their takes, and the animations with no sound yet | reads        |
| `write_sounds` | Writes sound effects: a name, what is heard and how long                                            | changes      |
| `make_sounds`  | Makes sound effects, a few takes of each                                                            | starts a job |
| `pick_takes`   | Says which takes a line or a sound uses, and puts the bad ones aside                                | changes      |

`edit_character` gives a character one of the voices made for it, or the one it had before.

## Files

These work on files and folders on your computer rather than on a game, so an agent can use them in any folder you are working in. The app has to be running, but no game has to be open. The board's chat does not have them. They never write over what is already there unless the agent asks for that outright.

| Tool                      | What it does                                                                                                      | Kind    |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------- | ------- |
| `files_extract_frames`    | Writes a video's frames into a folder                                                                             | changes |
| `files_pick_frames`       | Copies out the frames that make the movement                                                                      | changes |
| `files_sequence_frames`   | Copies out the frames you name, in the order they play                                                            | changes |
| `files_remove_background` | Cuts images out of their background                                                                               | changes |
| `files_clean_sprites`     | Takes out the stray pixels a cut leaves behind                                                                    | changes |
| `files_place_frames`      | Cuts every frame to one box, each at its own place                                                                | changes |
| `files_size_frames`       | Measures how tall the frames are, or brings them all to one size                                                  | changes |
| `files_warp_frames`       | Lays flat pictures on an isometric floor or wall, or pulls their corners                                          | changes |
| `files_pack_sprites`      | Packs a folder into a sprite sheet, with files for Godot, Unity or Aseprite                                       | changes |
| `files_build_animation`   | Makes an animated GIF, APNG or WebP                                                                               | changes |
| `files_colour_groups`     | Finds which colours belong together, before a recolour                                                            | reads   |
| `files_recolour_sprites`  | Writes a copy of a folder in other colours                                                                        | changes |
| `files_contact_sheet`     | Lays a folder of images out on one sheet to look over, in a grid or standing at one scale                         | changes |
| `files_cut_list`          | Cuts a whole list of pictures into game pieces, as a [list file](app-terminal.md#cutting-a-list-of-pictures) says | changes |
| `files_tiled_set`         | Writes tilesets and object types for the level editor Tiled, as a [list file](app-terminal.md#tilesets-for-tiled) says | changes |
| `files_extract_palette`   | Saves the colours of an image, or of a whole folder                                                               | changes |

## In the chat only

`web_search`, `web_read` and `add_web_picture` find references on the web for the board's chat. An agent from outside has web tools of its own, so it is not offered these.
