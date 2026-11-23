# Pick

Picking is choosing which frames of a set to keep. A video clip gives many frames that look almost the same, and an animation needs only the ones that differ, so the first thing you do with a new set is thin it out.

Pick is not a place on the rail. You reach it in two ways. On a clip in the [Assets](app-assets.md), **pick frames…** reads the clip's frames into a new frame set (a named group of frames, see [Build](app-build.md)) and opens Pick on it. On [Edit](app-edit.md), **this set ▾ › pick again…** opens it on the set that is open, so you can change your mind later. To see it done, watch [Make her walk](guide.md#make-her-walk) in the guide.

## Choosing frames

The page shows every frame as a grid, and it opens with a suggestion already made. The app groups neighbouring frames that look the same into **runs** and picks one frame from each run. Runs alternate between two tones along the bottom of the tiles, so you can see where one ends and the next begins. This is the same method the [`pick-frames`](tool-frame-picker.md) tool uses.

If the suggestion keeps too many or too few frames, change how the runs are made, with the controls over the grid:

- **near-duplicates** turns the grouping on or off. While it is off, frames are not grouped at all.
- **keep** says which frame of a run is picked: the **first**, the **middle** one or the **sharpest**.
- **skip blurred** leaves out the frames a quick move smeared, so a blurred frame is never suggested. It is on until you turn it off.
- The **runs** line unfolds the rest. **t** is how different a frame must look to end a run: a lower number makes more, shorter runs, and so more picks. **compare** is what each frame is measured against: the frame before it (**last**), the first frame of its run (**first**), or **all**, which also drops a run that repeats an earlier one. **scenes** ends a run at a hard cut, and **cut** is how big a change counts as one.
- **size** changes how large the tiles are drawn.

The suggested picks follow these settings as you change them, until you change a pick by hand. From then on your own picks stay as they are. **back to suggestions** lets go of your changes and follows the settings again, **select all** picks every frame, and **deselect** unpicks everything. The settings are remembered for your next visit.

To pick by hand, click a frame, or move to it with the arrow keys and press **space**. **shift**-click picks a range, and **Ctrl+A** picks every frame. Press **l** or double-click a frame to see it large, where the arrows step through the frames and **space** still picks. **Ctrl+Z** undoes a pick.

## How the suggestion is made

> help: Frames that look alike, one after another, are gathered into runs, and each run offers one frame. The frames the runs offer are the suggestion.

The app looks at every frame once and notes two things about it. The first is a tiny fingerprint of how the picture looks: small enough that compression noise or a one-pixel wobble leaves it alone, but a hand, a tail or the head moving changes it. The second is how sharp the frame is, which is how crisp its edges are. Blur softens edges, so a blurred frame scores lower than the same picture in focus. Each tile shows this score after its run, and the tile's tooltip names it.

Then it goes through the frames in order. A frame whose fingerprint stays close to the frame before it joins that frame's run. When the fingerprint changes by more than **t**, a new run starts. A character standing still makes one long run, and a character moving starts a new run every frame or two.

Each run then offers one frame, the one **keep** names:

- **first** offers the frame that opened the run, the moment the picture changed.
- **middle** offers the frame halfway through the run.
- **sharpest** offers the frame with the crispest edges. The frames of a run show the same moment, so the sharpest is the one most in focus.

Turn **near-duplicates** off and nothing is grouped: every frame is a run of its own and every frame is suggested.

### Skipping blurred frames

> help: A frame blurrier than the frames near it, such as one a quick move smeared, is never suggested. A run made only of such frames offers nothing.

Grouping keeps what differs, and nothing differs more from the frame before it than a frame caught mid-move. A quick move smears the frames it passes through, and each of them changes enough to start a run of its own. Alone in its run, a smeared frame is offered whatever **keep** says, since there is nothing sharper beside it to choose. The frame that opens the still pose after the move is often still settling, and **first** offers exactly that one. So without help, the suggestion collects the blur.

**skip blurred** compares each frame's sharpness with the sharpest frame of its own run. A frame with less than four fifths of that sharpness counts as blurred and is never offered: **keep** chooses among the other frames of the run, so a pose still settling offers a frame from after it settled. A frame alone in its run has nothing of its own to be compared with, so it is compared with the runs on either side too, which show the same character a moment before and a moment after. A lone frame that a move smeared is far less sharp than those, so its run offers nothing, and the runs on either side still hold the two poses the move went between. Two longer runs are never compared with each other, so a plain picture next to a busy one is not mistaken for blur.

Because each frame is compared with the frames near it, a clip that is a little soft all the way through keeps its frames: only a frame blurrier than its neighbours is left out. A blink or something new appearing changes the score far less than a smear does, so those frames stay. Turn it off when the move itself is what you want, such as a fast swing whose every frame is smeared and belongs in the animation. A frame left out is still in the grid, and you can pick it by hand.

### An example

The sample clip of a fox girl has 124 frames. She stands still, moves quickly at frame 18 and settles into a new pose, then moves again at frame 40 and holds her last pose to the end. Here is what the page suggests with the settings it opens on but **skip blurred** off: seven frames. The number under each frame is its sharpness.

![the seven frames suggested with skip blurred off: 0, 18, 19, 20, 40, 41 and 42](../figures/pick-fox-first.png)

Only frame 0 is a still pose. Frames 18 and 19, and 40 and 41, are the two moves, each a run of its own. Frames 20 and 42 open the poses after the moves, and both are still settling. Their sharpness, 213 to 329, is well under the still poses' 430 or so. Close up, frame 40 against frame 45, a few frames later in the same pose as frame 42:

![frame 40, smeared mid-move, beside frame 45, sharp](../figures/pick-fox-close.png)

With **skip blurred** on, the suggestion is three frames, one for each pose:

![the three frames suggested with skip blurred on: 0, 22 and 45](../figures/pick-fox-skip-blur.png)

The runs of frames 18, 19, 40 and 41 were nothing but blur, so they offer nothing. The run that frame 20 opened offers frame 22, its first frame sharp enough, and the run that frame 42 opened offers frame 45. With **keep** set to **sharpest** the three are frames 4, 32 and 64, the crispest of each pose. With **skip blurred** off, **sharpest** still offers frames 18, 19, 40 and 41, since each is the only frame of its run.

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
