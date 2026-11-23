# Frame sets

A **frame set** is a named group of frames that [Edit](app-edit.md), [Sheet](app-pack.md) and [Layers](app-compose.md) work on, one set at a time (see [Build](app-build.md)). After a while a game has many of them: the set picked from a clip, the one with its background removed, a mirrored copy, a recoloured one. This is the overview of them all. You come here to find a set, to see what was made from what, to look through a set's frames and versions, and to rename or remove sets you no longer need.

The sets live in the [Assets](app-assets.md), under the **frame sets** chip, which appears once the game has a set. **this set ▾ › manage sets…** in the bar above edit, sheet and layers opens the same view. It shows every set of the open game, from its own folder and from any footage folders it reads.

## Finding a set

Each set is a card with its first frame, its name, and how many frames it has and how much room it takes on disk. A badge marks a set that was made from another one, with that set's name, and a set that is a folder of your own.

The bar over the cards narrows them down:

- The chips show **all** sets, only those **made from another**, or only the **unused** ones.
- The search finds sets by name, by source, or by the set they were made from.
- When the game reads footage folders, a **source** select shows the sets of one folder.
- **sort** orders them **newest first**, **largest first** or by **name**, and **size** changes how big the cards are.

The **layout** is one **grid**, or **by source**. By source groups the sets under the clip or folder their frames came from, with the first set leading and the sets made from it after. Each group ends with the sheets packed from its sets, and a click on a sheet opens it in the sheet place.

## Looking at a set

Click a card, or press **Enter** on it, and the set opens in place: a band appears under the card's row while the grid stays in view. The band plays the set's frames and shows them as a strip. It says where the frames came from and which set this one was made from. Its buttons are **open in edit**, **full viewer**, **rename…**, **remove…** and **close**.

The **full viewer** (also the ↗ on a card) shows the frames at full size. You can step through them, play them at 1 to 60 frames a second, and jump around with the strip of every frame under the picture. Beside the picture are the set's facts, its history, and **used by**: the entries in the [Catalog](app-catalog.md) that use this set, in any game that reads the set's folder.

### Versions

Both the band and the viewer have a **version** select. Every time picks or an edit are saved for a set, the set gets a new version (v1, v2, and so on), and the old ones are kept until you clear older versions in [Disk](app-disk.md). The select lists them, each with its first frame and what made it.

Choosing a version here only plays it, so you can look back without changing anything. If you want to return to an older one, press **make v<n> the current**. It switches the set to that version without making a new one, and the later versions stay, so you can switch back to them the same way.

## What you can do with a set

A card's **⋯** menu holds everything a set can do:

- **make from this set** starts something new from it: **edit with a pipeline…**, **mirrored copy…** and **make moves…**. These are the same rows as in **this set ▾** above the frame places, and they open over the assets. See [Build](app-build.md).
- **show frames** opens the viewer.
- **open the set** opens it in the frame places, on the step you would go on with: edit once its frames are picked, the sheet once it is cut out or packed.
- **duplicate** copies it unchanged, as `<set>-copy`.
- **assign to catalog…** gives the set's saved sheet to a character in the catalog. Save the sheet first.
- **rename…** and **remove…** are described below.

### Renaming

Renaming a set moves everything made from it along: its frames, versions, cutouts, sheet, animations and layers, the catalog entries that name it, and its history. The dialog lists what moves before you confirm. **this set ▾ › rename set…** above the frame places does the same.

### Removing

**remove…** asks first. The dialog counts what goes with the set: its frames, versions, cutouts, sheets and animations, and how much room that frees. Sets that were made from this one stay, and so do the renders the frames came from and any sheets and animations already kept in the assets.

When catalog entries link to the set, the dialog names them. They lose the set: their link says *removed*, and the game export holds them back until you give them another. Removing is still allowed. A set you make later under the same name is a new set: the old links do not pick it up, and neither do the old sheets or history.

To remove several sets at once, tick them on their cards (or press **x**) and use the bar that appears.

### A folder of your own

A folder that the app reads as it is, such as a footage folder, is listed with the other sets but cannot be renamed or removed here. It is your own folder, and it keeps its name.

## Keys

In the grid:

| Key             | What it does                                |
| --------------- | ------------------------------------------- |
| arrows          | move between cards                          |
| **x**           | tick or untick the card                     |
| **Enter**       | open the set in place                       |
| **Del**         | remove the ticked sets, or the one in focus |
| **Esc**         | close the open set, then clear the ticks    |
| **-** and **=** | smaller and larger cards                    |

In the viewer:

| Key               | What it does                 |
| ----------------- | ---------------------------- |
| **←** and **→**   | step a frame back or on      |
| **space**         | play or pause                |
| **Home**, **End** | the first and the last frame |
| **[** and **]**   | the previous and next set    |
| **Esc**           | close the viewer             |

Most of these keys can be changed in settings › **keys** (see [Shell](app-shell.md#keys)).
