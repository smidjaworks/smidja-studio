# Animate

A sprite sheet is only a picture full of frames. An **animation** says which of those frames play, in what order and for how long: idle, run, attack. One sheet can hold many animations, and one frame can play in several of them. This is the same idea as Godot's SpriteFrames or the tags in Aseprite.

You make animations on a saved sheet, in the **animations** view of the [Sheet](app-pack.md) place's preview. They are stored by name in the sheet's atlas, the data file beside the sheet picture, and the engine files you ticked on the sheet are written again to include them. So what your game loads already knows every animation.

Nothing works here until the sheet has been saved once. Until then the view says so and offers **back to the sheet**. To see an animation made, watch [Sheet and animation](guide.md#sheet-and-animation) in the guide.

## The list of animations

The view starts with the list of the sheet's animations, each with its number of frames, its length and whether it loops.

**+ new animation** adds one. It starts on every frame of the sheet, or, when other sets share the sheet, on the open set's own frames. **duplicate "run"** copies the one you have open, which is the quick way to a variant. To rename an animation, type over its **name**. This is the name your game will call it by, and no two animations on a sheet may share one.

The order of the list is the order the engine files list the animations in. Drag an animation by its grip to move it, or press **alt+↑** or **alt+↓** on it.

An animation you have changed and not saved is marked with a **•**. Unsaved changes survive a reload of the page, but they are gone once you close the app's tab. **save to sheet** keeps the animation.

While you work on an animation, **Ctrl+Z** takes your last change back and **Ctrl+Shift+Z** does it again. Each animation you have open has its own history, and it covers everything you set here: the timing, which frames play and how often, the runs, and a loop seam you said was fine.

## Choosing the frames

Under the player is a strip of every frame on the sheet. A switch over it says what a click on the strip does: **frames** or **runs**. On **frames**:

- Click a frame to put it in the animation or take it out. At least one frame stays.
- **+** and **−** on a frame play it more or fewer times in a row where it stands.
- Drag a frame (or press **alt+←** or **alt+→** on it) to play the frames in another order than the sheet's. A line under the strip then spells out the order. The sheet itself does not change.

## Timing

Timing says how long each frame is shown. There are three ways to set it, from simple to exact:

- **fps**: frames per second, the same for every frame.
- **duration**: milliseconds per frame, the same for every frame. Clear the fps field to use it.
- **durations**: the milliseconds spelled out frame by frame, such as `100x3,500,100x2` for three frames of 100, one of 500 and two more of 100.

Often only a frame or two need to differ, such as a pause at the top of a jump. For that there is **holds**, which makes some frames last longer and leaves the rest alone: `last=400, 5-8=200` holds the last frame for 400 milliseconds and the fifth to eighth for 200 each. The numbers are positions in the animation, counted from 1.

Three more settings shape the whole animation. **loop** is how many times it plays, with 0 for forever. **reverse** plays the frames backwards. **boomerang** adds the way back after the way there, for a loop that swings to and fro.

## Playing it

The row under the picture plays the animation. It steps a frame back, plays or pauses (**space** does the same), steps a frame on, and counts where it is.

![an animation open on the sheet: the player with the walk on a checker, the row under it that plays and steps and sets speed and zoom, what plays as a timeline with the playhead on frame 20, and the strip of the sheet's frames at the foot](../figures/place-animate.png)

The same row has settings for how you watch, none of which change the animation itself:

- **speed** (½×, 1×, 2×) is only how fast it plays here.
- **zoom** enlarges the picture.
- **onion skin** shows the frame before, faint, under the current one, so you can judge the movement between them.
- **pixel grid** draws the pixel grid when you are zoomed in.
- **behind** is what the animation plays on: a checker, dark or light.

## What plays

Under the player, **what plays** draws the animation as it will run. Choose between two drawings. The **timeline** shows each frame as wide as it lasts, so slow and fast parts are visible at a glance. **pictures** shows the frames as small pictures in the order they play. Under it, the frame numbers played and the total time are written out.

Drag the playhead or click anywhere to go to that moment. The player pauses there.

To hold one frame longer without typing into the holds field, go to it and use the row that reads **position 5 plays**. Type its milliseconds there, or press **×2** or **h** to double it. **shift+h**, or **as the timing says**, lets the hold go. What you do here is written into the holds field for you (as `5=160`). A column for each step shows its picture and how long it plays. Click a step to go to it, and **shift**-click to choose several and hold them all at once.

## Runs

A **run** is a stretch of frames that plays more than once before the animation moves on, such as the two frames of a sword swing repeated three times. It saves you from adding the same frames again and again.

To make one, switch the strip to **runs**, click the first frame and then the last. On **frames** you can do the same by **shift**-clicking the two frames, right-clicking, and choosing **play 3 – 6 more than once**. The same menu has **loop 3 – 6 until the game says**, described below, and **take 3 – 6 out**, which takes those frames out of the animation. The run is drawn as an outline around its frames with a badge such as `3 – 6 ×3`.

Click a run's outline to choose it. A row under the strip then sets how often it plays, **×2**, **×3**, **×4** or a number of your own, and **take the run off** removes it. **Esc** lets go of the run. Runs may not overlap.

You can also type runs in the **runs** field beside holds, with the frames numbered as the strip numbers them: `3-6x3, 8x2`. The field and the strip follow each other.

In what plays, a run's passes are tinted and labelled, and each pass is a group of its own among the pictures. With the strip on runs, clicking a run's part there chooses that run.

The engines get a run written out as plain frames, repeated. The sheet does not grow.

### Until the game says

Some movements have a middle that should last as long as the game needs: the hang of a jump, a charge that is held. For that, choose **until the game says** for a run instead of a count, or type it as `4-6x0`. One run in an animation can loop this way.

The player then goes round the loop until you press **play the end**, which plays the rest, as the game does when it moves on.

Saved, such an animation becomes three: `jump_start`, `jump_loop` and `jump_end`. Your game plays the start once, loops the loop for as long as it likes, and then plays the end. The list still shows them as one row, and renaming, saving and removing work on all three together. Reverse and boomerang must be off for it, and it cannot have a flip or a preview file.

## The loop seam

A looping animation jumps from its last frame back to its first, and a visible jerk there is the most common flaw in a loop. When the last and first frames differ much more than neighbouring frames usually do, a card shows the two frames and says how far apart they are. Usually the last frame is one too many and should be taken out, or the movement is one that should swing back instead of starting over.

**show the seam** goes to the last frame so you can look at the join. **play there and back** turns boomerang on, which closes the gap by playing the frames back to the start. If the loop looks right to you as it is, **it is fine** puts the card away.

## Flips

A character that runs right usually has to run left as well. **+ flip of "run"** makes `run_left`: the same frames mirrored. Choose under **mirror** whether it is mirrored **left – right** or **up – down**.

A flip has no settings of its own. It always plays at the timing of the animation it mirrors and changes when that one does. The mirrored frames are added to the sheet, so every engine plays the flip as a normal animation. You cannot flip a flip, and removing an animation removes its flips with it.

A flip is for the sheet only. The [Layers](app-compose.md) place does not offer one as a base or as a layer, and the catalog's game export does not pack one: give the catalog the animation the flip mirrors, and let the game mirror it.

## A preview file

An animation can also be written out as a file to look at or share: a gif, an apng or a webp. Unfold **preview file**, choose the format and, if you like, a scale, a size, a background and the format's quality settings, then press **write gif file**. The animation must be saved to the sheet first. The file is written into the game's folder, and the message says where; a copy goes into your [Assets](app-assets.md) as an animation. If a file of that name is already there, the write is refused unless **replace without asking** is on in the bar above. The file is a preview only. Your game uses the sheet and its atlas.

## Removing an animation

**remove "run" from the sheet…** asks first. The dialog says what goes with the animation (its flips) and what would be left without it: characters in the [Catalog](app-catalog.md) that use this animation, and the set's [Layers](app-compose.md) when they ride it. The frames themselves stay on the sheet.

## When the frames change

Animations play the saved sheet. If you edit the frames after the sheet was saved, a note says so, and the animations keep playing the old pictures until you save the sheet again. Saving the sheet again keeps the animations.

## Keys

| Key                        | What it does                                 |
| -------------------------- | -------------------------------------------- |
| **space**                  | play or pause                                |
| **alt+↑**, **alt+↓**       | move the focused animation in the list       |
| **alt+←**, **alt+→**       | move the focused frame in the play order     |
| **shift**-click two frames | pick a stretch of frames for a run           |
| **h**                      | hold the frame on show twice as long         |
| **shift+h**                | let the hold go                              |
| **Esc**                    | let go of the frames picked, then of the run |
| **Ctrl+Z**                 | undo the last change to the animation        |
| **Ctrl+Shift+Z**           | redo it                                      |

Most of these keys can be changed in settings › **keys** (see [Shell](app-shell.md#keys)).
