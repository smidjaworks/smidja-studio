# Pick

Picking is choosing which frames of a set to keep. A video clip gives many frames that look almost the same, and an animation needs only the ones that differ, so the first thing you do with a new set is thin it out.

Pick is not a place on the rail. You reach it in two ways. On a clip in the [Assets](app-assets.md), **pick frames…** reads the clip's frames into a new frame set (a named group of frames, see [Build](app-build.md)) and opens Pick on it. On [Edit](app-edit.md), **this set ▾ › pick again…** opens it on the set that is open, so you can change your mind later. To see it done, watch [Make her walk](guide.md#make-her-walk) in the guide.

## Choosing frames

The page shows every frame as a grid, and it opens with a suggestion already made. The app groups neighbouring frames that look the same into **runs** and picks one frame from each run. Runs alternate between two tones along the bottom of the tiles, so you can see where one ends and the next begins. This is the same method the [`pick-frames`](tool-frame-picker.md) tool uses.

If the suggestion keeps too many or too few frames, change how the runs are made, with the controls over the grid:

- **near-duplicates** turns the grouping on or off. While it is off, frames are not grouped at all.
- **keep** says which frame of a run is picked: the **first**, the **middle** one or the **sharpest**.
- The **runs** line unfolds the rest. **t** is how different a frame must look to end a run: a lower number makes more, shorter runs, and so more picks. **compare** is what each frame is measured against: the frame before it (**last**), the first frame of its run (**first**), or **all**, which also drops a run that repeats an earlier one. **scenes** ends a run at a hard cut, and **cut** is how big a change counts as one.
- **size** changes how large the tiles are drawn.

The suggested picks follow these settings as you change them, until you change a pick by hand. From then on your own picks stay as they are. **back to suggestions** lets go of your changes and follows the settings again, **select all** picks every frame, and **deselect** unpicks everything. The settings are remembered for your next visit.

To pick by hand, click a frame, or move to it with the arrow keys and press **space**. **shift**-click picks a range, and **Ctrl+A** picks every frame. Press **l** or double-click a frame to see it large, where the arrows step through the frames and **space** still picks. **Ctrl+Z** undoes a pick.

## The picks tray

A tray along the bottom of the page shows your picks in order and plays them as a loop, so you see the animation they would make while you choose. Click a pick in the tray to find it in the grid. The **x** on a pick unpicks it.

## Checking the picks

Two checks help you catch frames that would look wrong in an animation.

The **size check** measures how tall the character is in each frame. A pick where the character is taller or shorter than in the rest is flagged, and a line says which picks are off and by how much, because in an animation the character would seem to grow or shrink for a frame. **off size** shows only those frames. If you turn on **normalise on save**, saving the picks opens edit's normalise dialog for them, which makes a new set with the character at one height in every frame.

The **likeness check** asks a language model whether the frames show the same character. Press **check likeness**, which reads **check likeness of N picked** once you have picks, to start it. It describes each of the frames (3 to 32 at a time) and marks the ones that look different from the rest as **odd**, with what differs. A switch then shows **all** the frames or only the **odd ones out**, with their count, and for each odd frame you choose **it is fine** or **unpick it**. After you change the picks, **check again** runs it anew. The check needs a describe pipeline to be set up, and you can stop it while it runs.
## Making something from a frame

Right-click a frame for **make from this picture**, the same list any picture in the [Assets](app-assets.md) has: edit, change view, make moves and recolour. When you start one of these from a frame, the frame is kept in your assets first, so what you make has a picture to point back to.

## Saving

The save button is in the tray, and it says how many picks it saves.

## A set just made from a clip

When you come here from a clip's **pick frames…**, a line at the top says which set was made, from which part of the clip, and how many frames it holds. It offers:

- **change the range…** takes the set away and opens the clip's player again, so you can set a different range and pick frames from it.
- **remove** takes the set away and brings you back to the assets as you left them.
- **or a new version of**, when you made a set from this clip before: the new set goes, that one opens, and the picks you save become its next version.

The line goes away once you save your picks, or when you close it with its ×.

Saving makes the set's next version (see [Build](app-build.md)), and edit, the sheet and layers use it from then on. Nothing is thrown away: picking again offers every frame the picks were made from, not only the ones you kept.

Your hand work in edit survives a new pick too. Work on a frame you still pick is laid on it again, and work on a frame you dropped waits and comes back if you pick that frame again.

## Keys

| Key                   | What it does                  |
| --------------------- | ----------------------------- |
| arrows                | move between frames           |
| **space** or click    | pick or unpick the frame      |
| **shift**-click       | pick a range                  |
| **l** or double-click | show the frame large          |
| **Ctrl+Z**            | undo the last change of picks |
| **Esc**               | close the large view          |

Most of these keys can be changed in settings › **keys** (see [Shell](app-shell.md#keys)).
