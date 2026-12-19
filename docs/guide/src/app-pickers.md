# Pickers

A picker is the dialog that opens whenever the app asks you to choose a picture it already holds: a source image to generate from, a portrait for a character, a picture for the board. It looks and works the same in every place, so once you know it here you know it everywhere.

## Choosing a picture

The picker opens with tabs along the top, one for each place a picture can come from. Each tab shows how many pictures it has, and the picker opens on the first tab that has any.

- **renders** are the pictures this game has rendered, grouped by the run that made them, newest run first.
- **assets** are the pictures you have kept.
- **frame sets** are sets of animation frames, grouped by the folder they belong to.
- **from disk** takes a file from your computer: drop it on the tab, paste it, or press **choose files…**. A file can be up to 12 MB.

Only the tabs that make sense for the job are offered. A character's portrait, for example, is chosen from assets and frame sets only.

Click a picture to choose it. In a dialog, a pane beside the pictures shows the picture you are pointing at with the prompt and seed it was made from (the seed is the number a render starts from), so you can tell near-identical pictures apart. Then press the button at the foot of the dialog to use your choice, or double-click the picture, or press **Enter**. To look at a picture closely first, press **space** to enlarge it.

The picture dialogs of the sheet, the board and the levels are laid out a little differently: two lines above the pictures, first where they come from (**renders** or **assets**) with a **from disk…** button at the end, which opens your computer's own file window (you can also drop or paste a picture onto the pictures instead), then the search, the filter and the tile size. The picture you choose stands on the right with its prompt; until you choose one, the right side says what it will show and the button at the foot waits.

A few pickers are quicker: when you choose generate's source image, one click picks the picture and closes the dialog.

Some pickers keep a short row named *used before* above the pictures, with the ones you used last. Click one to use it again.

## Choosing several pictures

Where a job takes more than one picture, such as the source pictures for a batch of clip prompts, each picture you click gets a number, and the numbers are the order they will be used in. Click a numbered picture again to take it out. **Shift**-click picks the whole range between your last click and this one.

The foot of the dialog says how many are chosen, and its button uses them all.

## Finding the one you want

Above the pictures is the same filter bar on every tab: a search box, a switch between all pictures and only the starred ones, and tags. On **renders** you can also narrow to one pipeline or one run.

The tiles come in three sizes, S, M and L. At the smallest size a tile is the picture alone; larger tiles add a caption. **Show…** picks what the caption says (for example the title, the kind, and the star). Your choice holds for every picker, and settings › **tiles and viewer** sets the starting point.

A file the job cannot use, such as a video clip where a still picture is needed, is greyed out and says *not a picture*.

## Files from disk

A file you bring in from disk is used once for the job at hand and is not kept by the app.

The one exception is generate's source image: that file is kept in the game, because the render it starts needs it again.

## Where it appears

You meet the picker in these places:

- [Generate](app-generate.md): the source image, and the pictures a batch of clip prompts starts from.
- Refine's picture to match, and describe an image.
- [Layers](app-compose.md): the assets tab of the source drawer, where it sits in the page instead of a dialog.
- [Catalog](app-catalog.md): a character's portrait and reference pictures.
- [The idea board](app-board.md): a picture, which may also be a kept animation, or a sound, which offers only the tracks kept in assets.
- [Levels](app-level.md): a picture for the level.

## Keys

| Key                 | What it does                                |
| ------------------- | ------------------------------------------- |
| click               | choose the picture                          |
| double-click, Enter | use the chosen picture                      |
| space               | enlarge the picture                         |
| Shift-click         | choose a range, where several can be chosen |
