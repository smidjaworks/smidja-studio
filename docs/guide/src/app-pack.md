# Sheet

The sheet place packs a frame set's frames into a **sprite sheet**: one picture that holds every frame, which is how most game engines want to load an animated character. Beside the picture it writes an **atlas**, a small data file that says where on the sheet each frame sits. You come here once the frames are picked and cleaned up in [Edit](app-edit.md), and from here you go on to make the sheet's animations (see [Animate](app-animate.md)).

The page has two halves. On the left are the settings, and on the right a preview that redraws as you change them, so you see the sheet before anything is written. Both halves keep the window's height: the settings scroll inside their half, with **save sheet** always at its foot, and the sheet is shrunk to fit the preview however tall or wide it comes out, so nothing on the page jumps as you change things. Nothing is kept until you save. The packing itself is the same as the [`pack-sprites`](tool-sprite-packer.md) tool does. To see it done, watch [Sheet and animation](guide.md#sheet-and-animation) in the guide.

![the sheet place: on the left the sets on the sheet, the layout settings, pixel snap and the engine files; on the right the preview of a walk's 29 frames packed as a grid of numbered cells, 97% of the sheet used](../figures/place-sheet.png)

## Which sheet is open

The sheet packs the frames of the set that is open in the bar above the page, in its current version (see [Build](app-build.md)). Every set has a sheet of its own, named after the set. The **sheet** select in that bar lists the game's sheets by name and opens the one you choose, along with its set. **+ new sheet from <set>…** asks for a name and starts another sheet from the same set, for when you want the same frames packed a second way.

## Sets on this sheet

A sheet does not have to hold only one set. Other frame sets can join it, so one character's idle, run and attack share one picture, one atlas and one set of engine files. This is the first part of the settings.

**+ add** lists the game's other sets. Each set you add gets a row, with a colour that tints its frames on the preview so you can tell the sets apart. Each set also brings an animation, named in its row. Leave the name empty and the animation is named after the set. The **×** on a row takes that set off the sheet.

The sheet packs the sets' frames in the order of the rows. To change the order, drag a row by its grip, or press **alt+↑** or **alt+↓** on it. The open set's own row moves like the others.

When you save, every set that has no animation on the sheet yet gets one that plays its frames in order, and a line by the save button names the animations the save will add. An animation you already made keeps its timing and moves with its set, wherever the set's frames end up on the sheet. The sets on a sheet are remembered with it and are back when you open it again.

A single picture can join the sheet too, such as a fireball or an icon. **+ add › a picture…** picks one from your renders, the assets or the disk, or you can drop a picture file on the list. The picture is copied into the game, so the sheet finds it again later. It gets a row like a set's, with one frame and an animation named after the file.

## Frame order

Frames go on the sheet in the order of their files. To change that, use the **sheet** view of the preview: drag a frame's cell onto another to put it before that one, or focus a cell and press **alt+←** or **alt+→**. A frame moves only among the frames of its own set.

Moving a frame does not rename any file. The order is kept with the sheet, and saving moves every animation along, so an animation still plays the same pictures as before. While the order differs from the files', a line under the preview says so and offers **back to file order**.

You can also leave a frame off the sheet. The **×** on a cell, or **delete** on a focused cell, takes that frame off. It stays in its frame set, and an animation that played it loses it when you save. **bring back N frames**, beside the order line, puts every frame you took off back on. A set's last frame cannot be taken off.

## Settings

### Layout

The **layout** is either a **grid** or **packed**.

A grid gives every frame a cell of the same size, which is what most engines expect for an animation. You can set the number of **columns** or **rows**. Leave both empty and the sheet comes out close to square. The **cell** is the size of one cell. The list offers sizes worked out from your frames: the frames' own size (the default, with nothing to spare), a square, a power of two, or a size with some room for frames that grow later. **a size of mine…** lets you type one. A cell must be at least as large as the largest frame, and each frame sits in the middle of its cell. Two switches come with the grid: **power-of-two** rounds the sheet's sides up to a power of two for engines and graphics cards that want that, and **square** makes the sheet square.

A packed layout fits the frames together by size to waste less space. **max width** is where it wraps.

Both layouts share four settings. **padding** is the gap in pixels between frames, which keeps neighbours from bleeding into each other when the game scales the sprite. **margin** is the border around the whole sheet. **background** fills the sheet with a colour instead of leaving it see-through. **trim** crops the see-through border off each frame before packing. The atlas records how much was cropped, so the frame is put back in the right place.

### Pixel snap

Pixel art that went through an image model often comes back with blurry, uneven "pixels". **snap to the art's grid** puts it back on real pixels: one colour for each block, at the art's true size.

**pixel size** is how large one block of the art is. Leave it empty and it is found for you. **colours** makes every frame share one palette of at most that many colours. Leave it empty to keep them all. **keep size** scales the cleaned pixels back up to about the old size, for when you want the frames no smaller than before. A before and after of the first frame shows what the snap does.

### Exports

The sheet and its atlas are always written. Under the exports you can also tick files that an engine reads directly:

- **Godot**: a `.tres` file, a SpriteFrames resource with one entry for each animation.
- **Aseprite**: a `.aseprite.json` file in Aseprite's export format, which many engine loaders read, with one tag for each animation.
- **Unity**: a `.png.meta` file, the importer settings that cut the sheet into named sprites.

They are written beside the sheet, and the save button counts them (**save sheet + 2 exports**). The engine files carry every animation the sheet has. A sheet with no animations yet is exported as one animation of all its frames, named after the set.

### Frame data

The **frame data** switch adds each frame's anchors to the atlas: its pivot, its boxes and its named points, as you placed them in edit. Turn it on when your game reads those from the atlas. While it is off, the preview's **data** view says so and has a **write frame data** button that turns it on from there. A pivot is written for every frame, also for one where you placed none. It then sits at the bottom centre.

Frame data cannot be combined with pixel snap, because the snap resizes the frames the anchors sit on. It is also written only for a sheet of one set.

## Preview

The preview has three views:

- **sheet**: the packed sheet, with a bar that shows how much of it the frames cover. A grid sheet has its cells drawn over it and numbered. This is the view where you move frames and take them off.
- **animations**: the saved sheet's named animations, played. This is where you make them. See [Animate](app-animate.md).
- **data**: a check of the atlas the save would write. It says whether every frame is found, in packing order, and how many were trimmed, so a wrong order or a misplaced frame shows before you save. Under the check it lists where each frame sits, with its pivot, boxes and points.

## Saving

**save sheet** writes the sheet picture and its atlas, plus the engine files you ticked. If the sheet was saved before, the app asks before writing over it, unless **replace without asking** is on in the bar above.

Saving a sheet again keeps its animations. Only when frames are gone from the sheet do the animations that played them lose those frames, and the message names the animations to check.

After a save, a message says where the sheet went. When characters in the [Catalog](app-catalog.md) were waiting for a sheet from this set, it also says that they now show it. The message's button leads on: **assign to catalog…** for a sheet no character uses yet, otherwise **make an animation →**, which opens the animations view.
