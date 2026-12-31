# Pick

Picking is choosing which frames of a set to keep. A video clip gives many frames that look almost the same, and an animation needs only the ones that differ, so the first thing you do with a new set is thin it out.

Pick is not a place on the rail. It is one of the two sides of a set's tab on [Edit](app-edit.md): the switch **pick | edit** at the start of the bar under the tabs turns the open set's tab to **pick**, so you can change your mind later, and **edit** takes you back. The tab remembers which side it was on. On a clip in the [Assets](app-assets.md), **decode frames…** reads the clip's frames into a new frame set (a named group of frames, see [Build](app-build.md)) and opens it as a tab on Pick. To see it done, watch [Make her dance](guide.md#make-her-dance) in the guide.

## Choosing frames

The page opens with a suggestion already made, unless you chose **every frame** under **start the pick with** when decoding the clip: then every frame starts picked. The switch over the grid says how the suggestion is made:

- **a number** gives you as many frames as you ask for, the ones that show the movement best. This is how an animation is usually planned, a walk of eight frames or an attack of six, so the page opens on it.
- **what differs** gives you every frame that looks different from the one before, however many that is.

### Picking a set number

> help: The movement is split into as many parts as you ask for frames, and each part gives the frame that shows it best. A movement that loops is picked from one round of it.

Tell the page what the clip shows with **movement**, and it fills in how many frames a game usually gives it: eight for a walk or a run, six for an idle, an attack or a death, five for a jump, three for being hurt. When the set's name says the movement, as `cat-walk` does, it is chosen for you. Change the number in **frames** to whatever your game needs, and the page remembers it for that movement.

Turn **loops** on for a movement that repeats, such as a walk. A clip usually shows several rounds of it, and an animation needs one, so the app looks for one round that starts and ends in the same pose and picks only from that. The film band under the controls is your whole clip, with that round between its two ends and a line at every pick. The grid below shows only the frames of the round, so you compare a few dozen pictures and not hundreds.

You can choose the part yourself: drag either end of the band, or move to an end with **Tab** and press the arrow keys. **find one round** hands the search back to the app, and **whole clip** picks from every frame.

Each pick stands for the frames around it. A pose the character holds for a long time gets one frame, and a quick movement gets several, so none of your frames is spent on standing still. A pick in the tray says how many frames of the clip it stands for, as **×3**. When two frames show the same pose, the sharper one is picked, but a blurred frame that is the only one of its pose, such as the middle of a swing, is kept.

Sometimes the clip cannot give what you asked for, and a line over the grid says so:

- **Only 5 different poses here** means the other frames look the same as the ones picked. You get fewer frames, never the same one twice. Widen the range, or ask for fewer.
- **No round that repeats was found** means the app could not see the movement repeat. It picks from the whole clip, so drag the ends of the band around one round yourself.

This works best when the character moves on a still background. If the camera moves too, the background counts as movement.

### Picking what differs

The page shows every frame as a grid. The app groups neighbouring frames that look the same into **runs** and picks one frame from each run. Runs alternate between two tones along the bottom of the tiles, so you can see where one ends and the next begins. This is the same method the [`pick-frames`](tool-frame-picker.md) tool uses.

If this keeps too many or too few frames, change how the runs are made, with the controls over the grid:

- **near-duplicates** turns the grouping on or off. While it is off, frames are not grouped at all.
- **keep** says which frame of a run is picked: the **first**, the **middle** one or the **sharpest**.
- **skip blurred** leaves out the frames a quick move smeared, so a blurred frame is never suggested. It is on until you turn it off, and it rests while **near-duplicates** is off, since then every frame is suggested.
- The **runs** line unfolds the rest. **t** is how different a frame must look to end a run: a lower number makes more, shorter runs, and so more picks. **compare** is what each frame is measured against: the frame before it (**last**), the first frame of its run (**first**), or **all**, which also drops a run that repeats an earlier one. **scenes** ends a run at a hard cut, and **cut** is how big a change counts as one.
- **size** changes how large the tiles are drawn.

### Changing the picks by hand

The suggested picks follow the settings as you change them, until you change a pick by hand. From then on your own picks stay as they are while you change how runs are made. Asking for another number, movement or range makes a new suggestion in their place, and **Ctrl+Z** brings yours back. **back to suggestions** lets go of your changes and follows the settings again, **select all** picks every frame shown, and **deselect** unpicks everything. The settings are remembered for your next visit.

To pick by hand, click a frame, or move to it with the arrow keys and press **space**. **shift**-click picks a range, and **Ctrl+A** picks every frame. Press **l** or double-click a frame to see it large, where the arrows step through the frames and **space** still picks. Under the frame it says whether it is picked, with a **pick it** or **unpick it** button that does the same as **space**. **Ctrl+Z** undoes a pick.

## How runs are made

> help: Frames that look alike, one after another, are gathered into runs, and each run offers one frame. The frames the runs offer are the suggestion.

This is what **what differs** does. The app looks at every frame once and notes two things about it. The first is a tiny fingerprint of how the picture looks: small enough that compression noise or a one-pixel wobble leaves it alone, but a hand, a tail or the head moving changes it. The second is how sharp the frame is, which is how crisp its edges are. Blur softens edges, so a blurred frame scores lower than the same picture in focus. Each tile shows this score after its run, and the tile's tooltip names it. A picture with more in it has more edges and scores higher too, so this score only compares frames that show the same thing.

Then it goes through the frames in order. A frame whose fingerprint stays close to the frame before it joins that frame's run. When the fingerprint changes by more than **t**, a new run starts. A character standing still makes one long run, and a character moving starts a new run every frame or two.

Each run then offers one frame, the one **keep** names:

- **first** offers the frame that opened the run, the moment the picture changed.
- **middle** offers the frame halfway through the run.
- **sharpest** offers the frame with the crispest edges. The frames of a run show the same moment, so the sharpest is the one most in focus.

Turn **near-duplicates** off and nothing is grouped: every frame is a run of its own and every frame is suggested.

### Skipping blurred frames

> help: A frame blurrier than the frames near it, such as one a quick move smeared, is never suggested. A run made only of such frames offers nothing.

Grouping keeps what differs, and nothing differs more from the frame before it than a frame caught mid-move. A quick move smears the frames it passes through, and each of them changes enough to start a run of its own. Alone in its run, a smeared frame is offered whatever **keep** says, since there is nothing sharper beside it to choose. The frame that opens the still pose after the move is often still settling, and **first** offers exactly that one. So without help, the suggestion collects the blur.

**skip blurred** gives every frame a blur score of its own, from 0 for crisp to 1 for smeared. The app blurs the frame a little more and looks at how much that softens its edges: a crisp edge loses most of its contrast, an edge already smeared has little left to lose. Unlike sharpness, the score does not grow with how much the picture holds, so a small figure and a busy one, both in focus, score alike.

A frame whose score is more than 0.03 above the crispest frame of its own run counts as blurred and is never offered: **keep** chooses among the other frames of the run, so a pose still settling offers a frame from after it settled. A frame alone in its run is a moment that did not hold, so it is also compared with the nearest pose that did hold on each side, the runs of two or more frames it came from and went to. A lone frame that a move smeared scores well above those, so its run offers nothing, and the poses on either side still hold the two ends of the move.

Because each frame is compared with the frames near it, a clip that is a little soft all the way through keeps its frames, and so does a clip where every frame is different, such as a walk drawn frame by frame: there is no held pose for a frame to be blurrier than. A blink or something new appearing moves the score by about 0.01, far less than a smear, so those frames stay. Turn it off when the move itself is what you want, such as a fast swing whose every frame is smeared and belongs in the animation. A frame left out is still in the grid, and you can pick it by hand.

### An example

The sample clip of a fox girl has 124 frames. She stands still, moves quickly at frame 18 and settles into a new pose, then moves again at frame 40 and holds her last pose to the end. Here is what **what differs** suggests with the settings it starts on but **skip blurred** off: seven frames. The number under each frame is its blur score.

![the seven frames suggested with skip blurred off: 0, 18, 19, 20, 40, 41 and 42](../figures/pick-fox-first.png)

Only frame 0 is a still pose. Frames 18 and 19, and 40 and 41, are the two moves, each a run of its own. Frames 20 and 42 open the poses after the moves, and both are still settling. Their blur scores, 0.40 to 0.44, are well above the held poses' 0.35 to 0.38. Close up, frame 40 against frame 45, a few frames later in the same pose as frame 42:

![frame 40, smeared mid-move, beside frame 45, sharp](../figures/pick-fox-close.png)

With **skip blurred** on, the suggestion is three frames, one for each pose:

![the three frames suggested with skip blurred on: 0, 22 and 45](../figures/pick-fox-skip-blur.png)

Frames 18, 19, 40 and 41 each score 0.07 to 0.09 above the crispest held pose beside them, so their runs offer nothing. The run that frame 20 opened is at its crispest 0.38, so frames 20 and 21 (0.43 and 0.42) are left out and it offers frame 22 (0.41), its first frame close enough. The run that frame 42 opened is at its crispest 0.35, and it offers frame 45 (0.37). With **keep** set to **sharpest** the three are frames 4, 32 and 64, the crispest of each pose. With **skip blurred** off, **sharpest** still offers frames 18, 19, 40 and 41, since each is the only frame of its run.

## The picks tray

A tray along the bottom of the page shows your picks in order and plays them as a loop, so you see the animation they would make while you choose. Click a pick in the tray to find it in the grid. The **x** on a pick unpicks it.

To look at the picks large, on their own, click **view…** in the tray's top corner, or double-click a pick to start at that one. The viewer shows one pick big with all the picks as a strip under it, in the order they play. The arrow keys step from pick to pick, **space** plays them, and you can set how many frames a second it plays. Beside the picture it says which frame of the set this is, its run, how sharp it is, how tall the character stands (once the size check has measured) and the file's name. The viewer is for looking, but **unpick it** takes the pick you are looking at out of your picks, and the viewer moves on to the next. **find it in the grid** closes it with the grid's cursor on the pick you were looking at, and **Esc** or **close** just closes it.

## Checking the picks

Two checks help you catch frames that would look wrong in an animation.

The **size check** measures how tall the character is in each frame. A pick where the character is taller or shorter than in the rest is flagged, and a line says which picks are off and by how much, because in an animation the character would seem to grow or shrink for a frame. **off size** shows only those frames. If you turn on **normalise on save**, saving the picks opens edit's normalise dialog for them, which saves the set's next version with the character at one height in every frame.

The **likeness check** asks a language model whether the frames show the same character. Press **check likeness**, which reads **check likeness of N picked** once you have picks, to start it. It describes each of the frames (3 to 32 at a time) and marks the ones that look different from the rest as **odd**, with what differs. A switch then shows **all** the frames or only the **odd ones out**, with their count, and for each odd frame you choose **it is fine** or **unpick it**. After you change the picks, **check again** runs it anew. The check needs a describe pipeline to be set up, and you can stop it while it runs.
## Making something from a frame

Right-click a frame for **make from this picture**, the same list any picture in the [Assets](app-assets.md) has, such as **edit…**, **change view…**, **make moves…** and **recolour…**. When you start one of these from a frame, the frame is kept in your assets first, so what you make has a picture to point back to.

## A set just made from a clip

When you come here from a clip's **decode frames…**, a line at the top says which set was made, from which part of the clip, and how many frames it holds. It offers:

- **change the range…** takes the set away and opens the clip's player again, so you can set a different range and pick frames from it.
- **remove** takes the set away and brings you back to the assets as you left them.
- **or a new version of**, when you made a set from this clip before: the new set goes, that one opens, and the picks you save become its next version.

The line goes away once you save your picks, or when you close it with its ×.

## Saving

The save button is in the tray and says how many picks it saves, **save 5 picks →**, and saving takes you on to edit. Saving makes the set's next version (see [Build](app-build.md)), and edit, the sheet and layers use it from then on. Nothing is thrown away: picking again offers every frame the picks were made from, not only the ones you kept.

Your hand work in edit survives a new pick too. Work on a frame you still pick is laid on it again, and work on a frame you dropped waits and comes back if you pick that frame again.

## Keys

| Key                   | What it does                  |
| --------------------- | ----------------------------- |
| arrows                | move between frames           |
| **space** or click    | pick or unpick the frame      |
| **shift**-click       | pick a range                  |
| **Ctrl+A**            | pick every frame              |
| **l** or double-click | show the frame large          |
| **Ctrl+Z**            | undo the last change of picks |
| **Esc**               | close the large view          |

In the viewer of your picks:

| Key        | What it does                 |
| ---------- | ---------------------------- |
| arrows     | step to the previous or next |
| **space**  | play or pause the picks      |
| **Esc**    | close the viewer             |

Most of these keys can be changed in settings › **keys** (see [Shell](app-shell.md#keys)).
