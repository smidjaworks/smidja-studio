# Disk

Disk is the first tab of the [game place](app-game.md). Come here when you want to know where the room on your drive went, or when you want some of it back. It shows what the open game and its footage folders take on disk, set by set, and it can remove the things the app is able to make again.

A footage folder is a folder outside the game that the game reads frames from. A frame set is one group of frames you work on together, such as the frames of one walk, with everything made from them along the way.

## The table

The table has a row for each source: the game's own folder, and each footage folder. A source's row shows its total and has its own **prune…** button, which says how much it could free. Under each source are its frame sets, largest first. While the folders are being read, the place says *measuring the folders…*.

The columns say what holds the bytes:

- **frames**: the set's frames as they came in.
- **versions**: the set's later versions. Every time you save picked or edited frames the set gets a new version, and the older ones stay on disk. When a set has any, the cell also has **remove older versions…**, which opens the same list the set bar's **this set** menu does: each version with its size, the ones that can go ticked, and the ones that stay greyed out with the reason (see [Build](app-build.md)).
- **cutouts**: the frames with their background removed.
- **sheet**: the sprite sheets and animations made from the set.
- **total**: everything the set takes.
- **can be made again**: how much a prune would tick for you. An extra note, such as *12 MB source, not ticked*, is the part that is the only way back to something. A prune lists it but never ticks it for you.

A set that holds nothing in a column shows a dash. A footage folder that was opened as it is shows *a folder*. The last row, *caches the stages keep*, holds what belongs to no set.

## Prune

**prune…** above the table opens a list of everything that can be removed. There is one row for each kind of thing: what it is, what it costs you to make it again, how many items there are, their size, and a tick. Opened from a source's row, the list holds only that source.

Nothing is removed until you press the red button. The button says how much it frees (*remove 3 MB*), and it removes only what is ticked. Afterwards a line says how much went, and the table is read again.

What starts ticked depends on how hard the thing is to get back:

- **Safe**, ticked for you. These are made again the next time they are needed, or are only a way back you rarely need: the drawn frames the layers place keeps, the thumbnails the page keeps, and the older versions of every set. Versions that are in use are never offered: the first version, the current one, the one the editor works on, and any version a sheet, a catalog entry or something you kept in the assets uses.
- **Costly**, ticked for you. Getting these back takes a run: the cutouts of a set that already has a sheet or an animation. They are not offered when the editor keeps hand work there, or when they hold points you placed by hand.
- **The only way back**, never ticked for you. Once these go, they cannot be made again: a frame set that other sets were made from and that nothing uses, pictures that were taken off every board, and drawings that no board holds any more. Tick them yourself only when you are sure.

The older versions row has a **keep newest** number, 2 to begin with. Each set keeps that many of its newest versions besides the ones in use, and only the rest are offered. Set it to 0 to offer every version that is not in use, or higher to keep more; the list is worked out again as you change it. Under the row, the sets are listed largest first, with which versions would go (*v2 v3 v5*), how many of the set's versions that is (*3 of 6*), and their size. Nothing is ever pruned on its own: versions only go when you press the red button.

Some things are never offered at all: your renders, everything you kept in the assets, and any frame set a catalog entry uses. A footage folder can be read by more than one game, so a set is left alone when a catalog entry uses it in any game that reads its folder.

When there is nothing to remove, the place says *nothing to make again*.
