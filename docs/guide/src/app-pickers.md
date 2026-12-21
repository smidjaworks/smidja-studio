# Pickers

A picker is the dialog that opens whenever the app asks you to choose a picture it already holds: a source image to generate from, a portrait for a character, another picture for a prop. It looks and works the same in every place, so once you know it here you know it everywhere.

The board and a level are filled from a shelf instead, which stays open beside them while you add things: see [the board](app-board.md#the-shelf).

## Choosing a picture

The pictures fill the left of the dialog, with two lines above them. The first says where they come from, as tabs, one for each place a picture can come from. Each tab shows how many pictures it has, and the picker opens on the first tab that has any.

- **renders** are the pictures this game has rendered, grouped by the run that made them, newest run first.
- **assets** are the pictures you have kept.
- **frame sets** are sets of animation frames, grouped by the folder they belong to.

At the end of that line, **from disk…** opens your computer's own file window, so you can take a file from your computer instead. You can also drop a picture onto the pictures, or paste one. A file can be up to 12 MB. The second line holds the search, the filter and the tile size.

Only the places that make sense for the job are offered. A character's portrait, for example, is chosen from assets and frame sets only.

Click a picture to choose it. The right side of the dialog shows the picture you chose, or the one you are pointing at, with the prompt and seed it was made from (the seed is the number a render starts from), so you can tell near-identical pictures apart. Until you choose one, it says what it will show and the button at the foot waits. Then press that button to use your choice, or double-click the picture, or press **Enter**. To look at a picture closely first, press **space** to enlarge it.

A few pickers are quicker: when you choose generate's source image, or the picture to match a size to, one click picks the picture and closes the dialog.

Some pickers keep a short row named *used before* above the pictures, with the ones you used last. Click one to use it again.

## Choosing several pictures

Where a job takes more than one picture, such as the source pictures for a batch of clip prompts, each picture you click gets a number, and the numbers are the order they will be used in. Click a numbered picture again to take it out. **Shift**-click picks the whole range between your last click and this one.

The foot of the dialog says how many are chosen, and how many of them came from disk, and its button uses them all.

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
- [Prompts](app-prompts.md): the picture **from an image** describes, and the reference picture refine matches.
- [Layers](app-compose.md): the assets tab of the source drawer, where it sits in the page instead of a dialog.
- [Sheet](app-pack.md): a picture to put on the sheet.
- [Catalog](app-catalog.md): a character's portrait and reference pictures, and a sheet to assign to a slot.
- [The idea board](app-board.md): a picture, which may also be a kept animation, or a sound, which offers only the tracks kept in assets.
- [Levels](app-level.md): a picture for the level, and the picture to split into layers.

## Keys

| Key                 | What it does                                |
| ------------------- | ------------------------------------------- |
| click               | choose the picture                          |
| double-click, Enter | use the chosen picture                      |
| space               | enlarge the picture                         |
| Shift-click         | choose a range, where several can be chosen |
