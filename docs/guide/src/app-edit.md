# Edit

Edit is where a frame set's frames become clean sprites. A frame set is a named group of frames, usually picked from a clip (see [Build](app-build.md)). Fresh frames still have their background, may differ in size, and often carry stray pixels. In edit you remove the background, paint out what does not belong, bring every frame to one size, and mark the spots your game needs, such as where the feet stand or where a hand holds a sword.

The result is a **cutout** of every frame: the frame as a picture with a see-through background. You come here after picking frames and before packing a sheet. The [Sheet](app-pack.md) and [Layers](app-compose.md) places use what you save here. To see the page used from start to finish, watch [On the edit page](guide.md#on-the-edit-page) in the guide.

## The workspace

The sets you have open are tabs in a row at the top, one per set: click one to work on it, and **open a set ▾** opens another. Under them, the bar's **pick | edit** switch turns the open set's tab to [Pick](app-pick.md) and back. See [Build](app-build.md#tabs) for what the tabs keep.

The frame you are working on fills the middle, on a checkerboard that stands for see-through. Around it:

- the **tool rail** on the left, and beside it the **layers** strip;
- the **options bar** on top, which changes with the tool in hand and holds undo and redo;
- the **panel** of tabs on the right, with the save button at its foot;
- the **filmstrip** along the bottom, with a picture of every frame of the set.

Click a frame in the filmstrip to work on it. Under each frame are its number, its character's height, and small marks when you have worked on it or it has anchors.

Each frame also has a check box. What you do goes to the frame you see and to every checked one, so checking frames is how you do a thing to many at once. Hold **shift** and click to check everything between two frames. **check** at the left end of the filmstrip's head checks **every frame**, the ones **off size**, or the ones **not cleaned** yet, and can turn the checks round. **uncheck** clears them all.

The top of the panel says the same thing under **work on**: **this frame**, the **checked** ones or **all** of them. Choosing one there checks the frames for you.

In the middle of the filmstrip's head, the play button plays the set on the picture itself, so you can watch the motion while you fix it. Next to it are the frame shown out of how many play, the speed in frames per second (6, 12 or 24), and **all** or **checked**: with two or more frames checked, only those play. **K** plays and pauses (Space is the hand). Clicking or painting on the picture, picking another tool or another frame stops it on the frame it was showing, ready to work on.

Small chips in the corners of the picture tell you the frame's size, the character's height, how many pixels are selected, and the position and colour of the pixel under the pointer. The line at the foot of the window says what the tool in your hand does.

## A usual order of work

Nothing forces an order, but this one works for most sets:

1. Remove the background, in the **background** tab.
2. Clean up what the removal left: the **strays** tab finds stray pixels and takes them out. For the rest, paint with the eraser and the restore brush, or select a fringe in the **selection** tab and erase it.
3. If the character changes height between frames, even it out with **normalise…** on the filmstrip.
4. If the game needs a fixed frame size, resize in the **size** tab.
5. Place anchors in the **anchors** tab.
6. Save.

Removing the background, resizing and normalising save the open set's next version. Nothing is written over: the versions before it stay, and choosing one in the bar above takes you back (see [Build](app-build.md)). Each of their buttons has an arrow at its end with **save as a new set…**, for when you want the result as a set of its own instead. Place anchors after resizing, because anchors are positions in the frame as it is.

## Tools

The tool rail holds ten tools. Click one or press its key. The options bar on top then shows that tool's settings: the size, hardness and opacity of a brush, its colour, whether pen pressure counts, and so on.

| Tool          | Key   | What it does                                                    |
| ------------- | ----- | --------------------------------------------------------------- |
| hand          | **h** | drags the picture around; scrolling zooms                       |
| restore brush | **b** | paints the frame's original pixels back where they were removed |
| eraser        | **e** | paints pixels away                                              |
| colour brush  | **c** | paints a colour                                                 |
| magic wand    | **w** | selects the area of one colour that you click                   |
| lasso         | **l** | selects what you draw a loop around                             |
| pencil        | **p** | draws whole pixels, 1 to 4 wide                                 |
| picker        | **i** | takes the colour of the pixel you click                         |
| anchors       | **a** | places a pivot, boxes and named points                          |
| transform     | **t** | flips and turns the frame                                       |

A few shortcuts work with any tool in hand. Hold **space**, or use the middle mouse button, to drag the picture. **[** and **]** make the brush smaller and larger. Holding **alt** turns the eraser into the restore brush, and the pencil and the colour brush into the picker, so you can fix a slip or take a colour without changing tools.

### Painting

The **eraser** and the **restore brush** are a pair. One removes pixels, the other brings the original ones back, so you can cut close to an edge without fear of going too far.

The **colour brush** paints strokes in a colour of your choice. The **pencil** is for pixel art: a click paints one pixel, a drag draws a line, and dragging with the right button erases. Both paint on the layer highlighted in the layers strip.

The **picker** takes a colour from the frame. While it is in hand, the options bar also shows the **nearby shades**: the colours close to the one under the pointer, as chips you can click. This helps when an area that looks like one colour is really several.

Every colour swatch (the pencil's, the colour brush's, the ones in the panel) opens the same colour picker. Besides the usual square, sliders and hex field, it offers the colours most used **in this frame**, the ones you picked recently, and your **saved palettes**, which are kept for every game. The pipette beside the hex field takes a colour from the frame without leaving your tool.

### Selecting

The **magic wand** and the **lasso** select pixels, much as they do in Photoshop. A click with the wand selects the area of similar colour under it. **tolerance** says how similar, and **contiguous** limits it to one connected area instead of that colour across the whole frame. The lasso selects what you draw a loop around. Hold **shift** to add to the selection and **alt** to take away from it.

The selection is drawn as a moving dashed outline, and a chip on the picture counts its pixels. While pixels are selected, every tool paints only inside the selection. Press **Del** to erase the selected pixels and **Esc** to deselect. With the wand or the lasso in hand, the arrow keys nudge the selection.

![the wand selecting two slips of green the cut left between her hair and her tail, and Del erasing them, 26 seconds](../media/edit-select.mp4)

When several frames are checked, the selection is made on each of them, so one click of the wand can pick the same stray colour out of a whole batch.

### Flipping and turning

The **transform** tool flips and turns a frame. Flips and quarter turns happen at once. For any other angle, type it in the options bar or drag around the frame (hold **shift** for steps of 15°). A dashed box previews the turn: press **Enter** to apply it or **Esc** to cancel.

Three settings in the options bar decide the details. **edges** says what happens when the turned picture no longer fits: **grow canvas** makes the frame larger, **crop** keeps its size and cuts off what sticks out. **pixels** is **nearest**, which keeps the frame's own colours and suits pixel art, or **smooth**, which blends. The turn goes to this frame and the checked ones or, while pixels are selected, to those pixels only.

Every frame of a set stays one size, because a sprite sheet needs equal cells. So when one frame grows, all the others grow with it. A frame's anchors and selection turn with it, and a turn made on several frames at once is a single undo.

The flips and quarter turns also have keys that work with any tool: **Shift+H** flips across, **Shift+V** flips down, and **Ctrl+[** and **Ctrl+]** turn 90° left and right.

### Changing the canvas size

The **canvas size** tool makes the canvas larger or smaller without scaling the picture, like Canvas Size in Photoshop or Clip Studio Paint. Drag an edge or a corner outwards to add room around the picture, or inwards to cut some off. Hold **alt** to move the opposite side by the same amount, or drag inside the box to slide the canvas over the picture. Press **Enter** to set the new canvas or **Esc** to drop it.

If you know the numbers, type them in the **size** tab, which opens with the tool. You can give the new width and height and choose on the small grid which part of the picture stays put, or say how much each side gains. A number below 0 cuts that side. **+16 all round** and **make it square** do the two most common changes for you.

**new room** in the options bar says what the added space holds. **backdrop** continues the colour at the frame's edge, and **see-through** leaves it empty. If you still want to remove a background, do it before you change the canvas, or save first.

The new canvas goes on every frame of the set, because a set has one size, and a single undo takes it back from all of them. When you cut into the character, a note on the picture says on how many frames.

## Paint layers and masks

The strip beside the tool rail lists the set's layers. These are the layers of a frame's own paint and masks, inside edit; they are not the [Layers](app-compose.md) place, where other sprites are attached to an animation. At the bottom is the **source**, the frame itself, which cannot be moved. Above it sit two kinds of layer. A **mask** decides which pixels show: the eraser and the restore brush change it. A **paint layer** holds what you paint on top: the colour brush and the pencil draw on it. A set starts with one of each, and that is enough for most work.

The layers are the same for every frame of the set, while what is painted on a layer is each frame's own. The highlighted row is the layer the tools paint on.

You can add a paint layer with **+** or a mask with **+ mask**, and duplicate, rename, reorder (by dragging), hide, merge and delete layers from a row's **⋯** menu. The slider at the foot sets the highlighted layer's opacity. Click a layer's eye to hide it, or **alt**-click the eye to see that layer alone. The menu can also clear a layer on this frame or on the checked frames. A set always keeps at least one mask and one paint layer.

## Panel

The panel on the right holds the tabs **background**, **strays**, **selection**, **size**, **anchors**, **history** and **versions**, and **colours**, which takes the whole panel while it is open. They are arranged in **docks** stacked down the panel, as in Photoshop. Each dock shows one of its tabs, so in a tall window two tabs, say background and size, are open at the same time. In a lower window one dock is open at a time, so it has room: click a tab of a folded dock to open that one instead.

You can arrange the docks to suit you. Drag a tab onto another dock to move it there, or onto the bar between two docks to give it a dock of its own. Right-click a tab (or press **shift+F10** on it) to move it without dragging. A dock folds down to its row of tabs, the bar between two open docks can be dragged to share out their height, and the whole panel folds to a column of icons. Tabs that do not fit in a row wait behind **»**. Your layout is remembered.

Two tabs can carry a dot. A blue dot on **selection** means pixels are selected on this frame. An amber dot on **anchors** means this frame has no anchors while others in the set do.

### Background

This tab removes the background. First choose a **method**. The five methods are shown as small pictures of your own frame with each one applied, so you can see which suits your art before you commit:

| Method  | Suits                                                                              |
| ------- | ---------------------------------------------------------------------------------- |
| smooth  | soft-edged art and video frames; the edge fades instead of ending hard             |
| pixel   | pixel art; the same removal with hard edges and nothing faded                      |
| checker | a picture whose "transparency" is a painted checkerboard; both squares are removed |
| outline | a sprite with a closed dark outline, on any background                             |
| halo    | pixel art left with a pale rim; the rim is repainted in the sprite's colours       |

Under the pictures a line says what the chosen method is for and when to try another, and **read more in the guide →** opens that method's part of the background-remover page. The **?** by *method* says how the methods differ.

To learn about a method before you choose it, rest the pointer on its picture for a moment, or move to it with Tab. A small card opens under it with what the method is for and **read more in the guide →**; move the pointer down into the card to click the link.

A method that cannot work on this frame is greyed out, and its card says why. **checker** is greyed when the frame is not on a painted checkerboard. On a frame whose background is already gone, there is no colour left around the edge to take, so **smooth**, **pixel** and **halo** are greyed until you pick a **colour key**; **outline** still works.

**compare methods…** shows the frame with every method side by side and large, with zoom and pan linked, and **use this** takes the one you like.

![comparing the methods on a frame, then removing its background, 22 seconds](../media/edit-background.mp4)

By default the background colour is found for you (**auto**). Choose **colour key** to name the colour yourself. The checker and outline methods need no colour. **tolerance** says how close to that colour a pixel must be to count as background: raise it when bits of background stay, lower it when the sprite is being eaten. The smooth method adds **edge feather** (how wide the fading edge is), **defringe** (clears the pale rim of background colour left on edge pixels) and **despill faded edges** (takes the background's tint out of them). The outline method has no tolerance: it has **outline darkness** (how dark a pixel must be to count as outline) and **close gaps** (how wide a break in the outline it bridges) instead. Halo adds **halo width** and **halo tolerance**, which say how much of the rim is repainted. A few rarely needed settings wait behind **more**.

Normally only background that touches the frame's edge is removed, so white eyes on a character in front of a white background stay. **everywhere**, behind **more**, removes every matching pixel. On a magenta or green background the panel offers **use settings for this background**. One press raises the tolerance, softens the edge and turns **everywhere** on, so the uneven shades a model paints and the gaps between an arm and the body go too. If the character wears a colour close to the background, look at the **preview** first. The settings stay as you left them, so lower the tolerance and turn **everywhere** off again before you cut frames on white.

**preview** shows the frame as the method and settings you have chosen would cut it, without cutting anything: what would go is tinted red over the see-through squares, and the picture follows each setting as you move it. A line with a handle splits the frame, the frame as it is on its left and the frame cut on its right; drag the handle, or use the arrow keys on it, to compare the two. **Shift+P** turns the preview on and off (P alone is the pencil).

The button at the foot of the tab does it, and says the version it saves, such as **remove background · save v4**. It removes the background from the frame in view, or the checked frames, right here, saves your other work along with it, and keeps the set open: it is now at v4, which says *background removed* and the method, tagged **nobg** in the version list, and v3 is one choice away in the set's versions if you want it back.

When you want both side by side instead, open the arrow at the end of the button and choose **save as a new set…**. It asks for a name, offering the set's own with `-nobg`, then keeps the set as it is and makes a new one beside it, in which those frames have their background removed and the rest are copied as they are, with your painting kept. The new set opens.

### Strays

> help: Finds the stray pixels a background removal leaves: background still on the sprite's edge, loose specks, pinholes and single odd colours. You see each one marked before anything is taken out.

Removing a background rarely gets every pixel. Open this tab afterwards and it looks over the frame in view, or the checked frames, and draws a small box round everything it finds. Nothing has changed yet: the boxes only show what would go. The number at the top says how many there are, and with several frames checked, each one shows its own number on the filmstrip.

Under **look for** you choose what counts. Each kind has its own colour, the same in the list and on the frame:

| Kind                        | What it is                                                                       | What happens to it                |
| --------------------------- | -------------------------------------------------------------------------------- | --------------------------------- |
| background left on the edge | a small patch in about the old background's colour, touching the see-through part, or an edge pixel that colour is blended into, such as grey dots round a dark outline | it is taken out |
| loose specks                | a few pixels floating apart from the sprite                                      | they are taken out                |
| pinholes                    | a tiny see-through gap inside the sprite                                         | it is filled with a colour beside it |
| single odd colours          | one pixel unlike all of its neighbours                                           | it is repainted to match them     |

**single odd colours** is off to start with, because a one-pixel highlight in an eye looks just the same. Turn it on when you see odd dots, and look through what it finds.

The tool works from colour and size, so it can be wrong: a pale drop of sweat on a white background looks like background. **Click a box to keep** what is in it. Its box turns dashed and it is left alone. Click it again to change your mind, or press **keep none** to give them all back. **next find** takes you from one find to the next, close up, through all the frames you are working on.

The rest of the settings say how strict to be:

- **background** is the colour the leftovers are looked for by. **as removed** reads it from the frame as it was before the background went. If the frames came to you already cut out, there is nothing to read, and the tab asks you to choose the **colour** yourself. It only has to be close.
- **tolerance** is how close. Raise it when bits of background are missed, lower it when parts of the sprite are marked.
- **speck size** is the largest group of pixels that counts as a speck or a pinhole.
- Behind **more**, **leftover size** is the largest patch of background that counts, and **inside the character too** also takes patches the sprite surrounds, which are normally left alone because eyes and teeth look the same. Turn on **pixel grid** for pixel art drawn large, so sizes are counted in the art's own pixels.

**preview** shows the frame cleaned, with a line you can drag to compare before and after.

The button at the foot, such as **take out 30 strays · save v3**, does it and saves the set's next version. The version before it stays, so you can always go back. The arrow at the end of the button has **save as a new set…**, as on the background tab.

### Selection

> help: Selects pixels by a rule instead of by hand: band takes the sprite's edge, mismatch the fringe a background removal left on it, outside the empty ring around it.

The wand and the lasso select by hand. This tab selects by rule, which is the quick way to clean an edge. **pick by** shows its three rules as small pictures of the frame you are on, dimmed, with the pixels each rule would take lit up, so you see the take before you select. If you would rather see what each rule does on a little sample sprite, choose **the rule** in settings › appearance, **selection tiles show**. A frame whose background has not been removed has no see-through pixels, so there is no edge for a rule to find: the pictures are greyed, and their card says to remove the background first. Under the pictures a line says what the chosen rule is for, and **read more in the guide →** opens its part of this page. To learn about a rule before you choose it, rest the pointer on its picture for a moment, or move to it with Tab: a small card opens under it, as on the background tab's methods.

**width** says how many pixels deep the rule reaches, and **combine** whether the pick replaces the selection, adds to it or takes from it. The button, such as **select by band**, makes the selection on this frame or the checked ones. Hold **shift** as you click it to add, **alt** to take away.

Under **do to it** you then erase the selected pixels, fill them with a colour, recolour them, make them darker or lighter, invert the selection or clear it. Each action is one undo step.

#### Band

> help: Band takes the sprite's edge: every visible pixel up to width steps from the see-through ones. Use it to erase, darken or recolour the whole outline at once.

A width of 1 is the outermost ring of the sprite's own pixels; raise it to reach further in. The edge of the frame counts as see-through, so a sprite cut off by the frame's border has an edge there too.

#### Mismatch

> help: Mismatch takes the edge pixels that look unlike the pixels just inside them: the pale fringe or halo a background removal leaves. Erase them and the edge is clean.

**tolerance** says how unlike a pixel must be to count: raise it when too much is taken, lower it when a fringe stays. A drawn dark outline is unlike the fill too, so **keep outline colour** leaves the edge's commonest colour alone and shows which colour that is.

#### Outside

> help: Outside takes the see-through pixels around the sprite, up to width steps away. Fill them with a colour to draw a new outline.

It is the ring just past the sprite's edge, so **fill** paints a fresh outline **width** pixels thick in the **colour** set under **do to it**. The edge of the frame stops the ring: nothing outside the frame is taken.

### Size

This tab brings every frame of the set to one size. Choose a **preset**: **source** keeps the frames as they are (there is nothing to do then, so there is no button), **art** is the size the art was painted at (for pixel art that was scaled up), **side** is a square from 256 down to 16 pixels, and **custom** takes a width and height.

**fit** says what happens when the shape differs: **pad** adds see-through space, **crop** cuts, **stretch** distorts. The **anchor** says which part of the picture stays put: the centre, or the feet, which keeps a walk from bobbing.

**resample** says how the pixels are scaled. **snap**, the default, is for pixel art: it reads one colour for each painted block and then brings the frame to the size with hard pixels. **nearest** takes hard pixels straight from the frame as it is, soft edges and all. **smooth** blends, for art that is not pixel art. With **trim to the sprite first** on, the empty space around the character is cut away before the frames are fitted, so the character fills the new size. The same box is cut from every frame, so the frames still line up.

A before and after shows the result. **resize · save v4** saves every frame at that size as the set's next version, tagged with the size, such as **32** or **art**. The arrow at its end has **save as a new set…**, which makes a new set at that size instead, under a name you choose, and leaves this one alone.

While you try sizes, a chip on the picture says **preview 32×32**: nothing is resized until you press the button. The **resized / source** switch on the picture shows the frame at the size it will have: a frame saved at 32 pixels shows 32 pixels across, so you see how small it really is. Only a frame too big for the window is shown smaller.

#### Crop

**crop…** under the resize, or in the menu you get by right-clicking a frame in the filmstrip, cuts the frames down to one box, say to the character with a little room around it. The dialog finds the box for you. With **find the character**, the default, it measures the character on each frame the way the size chip does, so it works even before you remove the background. **everything that shows** takes every pixel that is not see-through, stray specks too. **your own box** is any box you drag or type yourself.

The frame is shown large with the box over it. Drag the box to move it, drag a corner or an edge to resize it, or drag outside it to draw a new one. Its size is on the chip under it. The dashed boxes show where the character stands on the other frames, and the strip below shows the box on every frame. Click a frame in the strip to see it large.

Under **crop**, choose **this frame**, the frames you checked, or **every frame**. One frame gets its own box. Several frames get one box that holds each of them, so they still line up. **room around it** is how many pixels to keep around the character, and **box** shows the box as width × height at x, y. You can type a box there too.

**after the crop** decides the frames' size, and the line under it says what the one you chose will do. **scale back**, the default, enlarges the cut to the set's size so the character fills the frame. **centre** keeps the pixels as they are and puts the cut in the middle of a frame of the set's size. **box size** makes the frames as big as the box. It is only offered when every frame is cropped, because the frames of a set all have one size.

**crop 3 frames · save v8** saves the cropped frames as the set's next version, and the version before stays as it was. Your hand work is cut with the frames, and the anchors move with them. The **…** beside the button has the same choices as the other saves, among them **save as a new set…**.

### Anchors

Anchors are marks on a frame that your game reads. There are four kinds:

- a **pivot**, the point the sprite is placed and turned by, usually at the feet;
- a **hurtbox**, where the character can be hit;
- a **hitbox**, where it hits;
- up to 16 named **points**, such as hand, head or muzzle, where something else attaches.

To place one, choose it under **+ add** in the tab, or take the anchors tool and choose what to **place** in the options bar. Then click or drag on the picture. Boxes can be a rectangle, an ellipse, a capsule, a polygon or freehand. For a polygon, click its corners in order and press **Enter** to close it. For freehand, draw a loop, then use **simplify** to reduce its corners or **make convex** when your engine wants a shape without dents.

Animations rarely need a different mark on every frame. **copy previous** (**Ctrl+D**) copies the previous frame's anchors onto this one. A mark you place goes on this frame and the checked ones, so choose **all** under **work on** first to place it on every frame at once. A frame without anchors uses those of the first frame that has some. With the anchors tool in hand, the arrow keys nudge the selected mark and **Del** removes it.

![a pivot and a hurtbox placed on a frame, then copied to the next, 24 seconds](../media/edit-anchors.mp4)

The sheet can write these anchors into its data file (see [Sheet](app-pack.md)), and in [Layers](app-compose.md) an attached sprite follows a named point.

### History

The steps you took on this frame, with their times. Click a step to go back to it. The later steps fade and are dropped when you draw again. Switch to **the set** to see the steps of every frame in order. Undo and redo are at the right end of the options bar (**Ctrl+Z**, **Ctrl+Shift+Z**).

### Versions

Every version of the set, newest first: its number, a short tag for what made it (**pick**, **edit**, **nobg**, **32**…), the words that go with it, and how much room it takes on disk. The current version is lit. The tab's title tells you where you are, such as **v5 of 5**.

On an older version, **make current** switches the set back to it, the same as choosing it in the bar above. Your hand work is kept first, so nothing is lost.

Some versions cannot be removed, and say why: the current one, the set's own frames, the one you are editing on, and any version a sheet, a catalog link or something in assets was made from. Tick the others and press **remove N versions…**. You are asked once more, with what the removal frees, before anything goes. A removed version's number is never used again.

If you save often and only care about the last few, turn on **after each save keep the newest** and set how many. After every save or take, the older versions beyond that number are removed, except the ones that must stay, and the message after the save says how many went. It is off until you turn it on, and the choice holds for every set.

### Colours

The **colours** tab changes a set's colours as groups: a robe from red to blue, a skin tone, an outline. It takes the whole panel while it is shown, and **back to two docks** brings the other tabs back as they were. **this set ▾ › recolour…** in the bar above opens it too.

Start with **find the colours**. The app reads every frame and gathers its colours into groups by hue, at most twelve, each shown as a row with its shades and a name. A render with thousands of colours works the same way: its colours are gathered into shades first. Hover a row to see where that group is on the picture, or use the pipette to pick a group by clicking the frame.

Click a group and say what it becomes. Either choose a colour under **becomes**, or turn its **hue**, **saturation** and **lightness**. With **keep the shading** on, each shade of the group keeps its step in lightness, so folds and shadows survive the change. Turn it off to fill the group with one flat colour. The picture shows the result as you go, and holding **O** shows the frame as it is for comparison.

A row's **⋯** menu renames, locks, splits or joins groups, or resets one. A locked group never changes, which protects, say, the outline while you try things.

The foot of the tab stays in sight and waits until a group is changed. Then you have two ways to finish:

- **on this set** recolours every frame of the open set in place, as one undo step.
- **recolour · new set…** makes a new set named after the look and leaves the original alone. In its dialog you can do the same to the other sets made from the same source (a character's run and attack along with its idle), tick **pack the sheets too** to pack the new sets the way the originals were packed, and tick **a variant in the catalog** to add the recoloured character to the [Catalog](app-catalog.md) as a variant.

A set of changes you name with **keep as a look** is kept with the game and offered again on this set and on the sets made from the same source. Each kept look is a chip in the tab: click it to put that look on. While you wear one, **forget <name>** drops it from the kept looks.

## Even heights

The right end of the filmstrip's head says how tall the character is: the middle height of the set, and how many frames are off it, such as **3 off size**. Under each frame stands its own height, with an arrow up or down when it is off. That tells you at a glance whether the character grows or shrinks during the animation, which happens when a camera zooms or a model drifts. Click **3 off size** to check those frames, and again to uncheck them. When every frame is close enough it says **even**.

The **…** at the end has the rest: **guides on the canvas** draws the middle height, the foot line and the character's box on the picture, and **copy the heights** copies them as a table.

**normalise…** fixes it. It saves the set's next version with the character at one height in every frame, tagged with the height, such as **h64**; the arrow at the end of its button saves it as a new set instead. In its dialog you choose the target height: the set's median, a height you type, the character's standing height from the catalog when the set belongs to a catalog character, or **a frame**, which takes one frame's own height. For that last one, click a frame's number in the table to make it the reference, and the frames where the camera zoomed in go back to its size. You also choose what stays put (the feet, the centre or the top) and how far off a frame must be before it is rescaled. Frames inside that band keep their pixels untouched. Tick or untick a frame to force it either way, which is how a crouch stays short. **rescaled** over the table shows only the frames that will change. When every frame is already inside the band, the line beside the button says so, and you can still tick one to rescale it anyway.

A set that holds an item or a tile has no character to measure. Turn **measure the character** off for it, under **…**, and the heights go away.

## Redrawing frames with AI

Some changes are easier to say than to paint: "give her a red scarf", "make the coat longer". The switch at the left end of the bar over the picture says how you change the frames:

- **by hand** is everything described so far: the tools, the layers and the panels.
- **with AI** puts those away and asks for words instead. An image model draws the frames again from what you write.

You need a pipeline that takes a picture, such as Qwen-Image edit. If there is none, the bar says so and points you to the pipelines (see [Game](app-game.md)).

1. Press **with AI**, and choose which frames to send: **this frame**, the **checked** ones or **all** of them.
2. Write what should change, and only that. The frame is sent the way you see it, with your hand work on it.
3. Press **render**. The button next to it opens the settings: the pipeline, the seed and how many pictures to make of one frame. Several frames are made once each, all from the same seed, so they stay alike.

You can go back to **by hand** while it works. When the frames are ready, the switch says how many are new.

### Choosing the new frames

The new frames stand where the old ones were, on the picture and in the filmstrip, marked **new**. Nothing is saved yet, so take your time:

- **before** and **after** flip between your frames and the new ones. Play the filmstrip to see whether they still move well together.
- **use frame 2** is on for every new frame. Switch it off to leave that frame as it was.
- **frame 2 again** asks for that one frame once more. When a frame has several, the arrows step through them, and the one you stop on is the one used.
- **drop them** leaves your set as it was. The pictures go to the dropped ones in your assets, and your words stay in the bar.

**use 3 frames · save v5** puts the new frames in their places as the set's next version, so the version before it is one click away. The arrow beside it has the same choices as the other save buttons (see below).

A model draws the whole frame, its background too, so a frame whose background you had removed may come back with one. Remove it again in the **background** tab after you use the frames.

## Saving

Your work is kept on disk as you go, and the foot of the panel says when (**work kept**, with the time). You can close the app in the middle of a set and find it as you left it. The steps of the undo history are the one thing that does not survive a reload.

If keeping fails, for example because the disk is full, the same line turns red and reads **work not kept: …** with the reason. Your work is still on the page then, so sort out the cause before you close it.

When you open a set again, the kept work is laid back on its frames. Work on a frame that has changed since, or that is no longer in the set, is not put back, and a message names the frames it belonged to.

The button at the foot of the panel is **save v6**, with the number the save will have. It writes the cutouts as the set's next version (see [Build](app-build.md)) and leaves you where you are. The button then reads **open the sheet →** until you change something again. To do both in one go, choose **save v6 and open the sheet →** under the arrow beside it. Because every save is a version, a save you regret is undone by choosing the earlier version in the bar above.

The arrow at the end of the save button, and of the buttons that remove the background, resize and normalise, says what a save does to the version you are on:

- **save as v6** adds the new version on top and leaves v5 to go back to. This is what every save does unless you choose otherwise.
- **replace v5** still saves v6, then removes v5, so the list does not fill with near copies. The button then reads **replace v5**, and the others say so too, such as **resize · replace v5**. If something still needs v5 (a sheet was packed from it, a link points at it, or you are editing on top of it), it stays, and the message after the save tells you why. Either way the number 5 is never used again.
- **save as a new set…** asks for a name and makes a new set of the frames with your work on them, leaving this set as it is. The anchors stay with this set.
- **remember for <set>** keeps your choice for this set. Without it, each time you come back the save starts again on **save as** a new version.

If you pick the set's frames again later, edit works on the new picks and your hand work is kept. Work on a frame you still pick is laid on it again, and work on a frame you dropped comes back if you pick that frame again. Only removing or replacing the whole set takes hand work away, and both ask first.

## Removing frames

To take a frame out of the set, right-click its tile in the filmstrip and choose **remove this frame…**, or click the tile and press **Del**. With two or more frames checked, the menu also offers **remove the 3 checked frames…**, and **Del** on the filmstrip takes the checked ones.

You are asked first. The question shows every frame of the set, with the ones going dimmed and outlined in red, and says what happens: the frames after them move up, and the hand work and anchors of the removed frames go with them. The other frames keep theirs. The red button says it all, such as **remove frame 2 · save v8**. The arrow beside it is the same choice as beside the save button: **save as v8** keeps v7 to go back to, **replace v7** removes it, and the button then reads **remove frame 2 · replace v7**.

Your animations keep playing the right frames. Layers that use this set's frames follow them straight away. The sheet still has the old frames until you save it again; when you do, every animation drops the removed frames and keeps the rest, nothing moved by one. An animation that only played removed frames is taken off the sheet, and the message after the save names it.

Removing is a save: the frames that stay become the set's next version, and the earlier version still has every frame if you change your mind. A set always keeps at least one frame, so the last one cannot be removed.

If you had saved hand work on the version you were on, the frames that stay are cut out again with it straight away, so the sheet keeps your work. That saves two versions, and the red button names the second, such as **save v9**.

## Editing one picture

Edit also opens on a single picture: **edit…** in an asset's viewer, or **open in the editor →** from its quick turn (see [Assets](app-assets.md)). Everything above works the same, but there is no filmstrip, since there is only one frame.

A row over the picture turns it left or right, flips it and crops it. To crop, drag a box on the picture. The crop is applied when the picture is kept, and **no crop** drops it. **match size to…** scales the character to the height it has in another picture, so two pictures made apart fit side by side.

At the foot, **save as a new asset** keeps the result as a new picture in your assets, and **replace this one…** puts it in the old picture's place. Replacing asks first, and the old picture is not lost: it is kept among the dropped ones.

## Other

Right-click gives quick ways to what the tools and tabs do:

- On the frame: use the colour under the pointer, remove it as the background (**key this colour out**), select its area or that colour everywhere, select the whole sprite or its edge, and a **transform** submenu with **turn by…** for any angle and **on every frame…**.
- On an anchor: copy it to the next frame, the checked frames or every frame, snap a pivot to the foot line, change a box's shape, or delete it.
- On a filmstrip tile: check or uncheck it, check from it to the end, check or uncheck every frame, copy the previous frame's anchors, remove the background on that frame alone, undo its hand work, copy it as a PNG, flip and turn it, or remove it from the set (see Removing frames above).

The picture zooms from 0.25× to 32×. From 8× up, a pixel grid can be drawn over it.

## Keys

The tool keys are in the table under Tools. The rest:

| Key                              | What it does                                                                            |
| -------------------------------- | --------------------------------------------------------------------------------------- |
| **space** (held)                 | drag the picture                                                                        |
| **+** and **−**                  | zoom in and out                                                                         |
| **0**                            | fit the frame in the view                                                               |
| **1**                            | show the frame at its real size                                                         |
| **#**                            | pixel grid on or off                                                                    |
| **[** and **]**                  | brush smaller and larger                                                                |
| **Ctrl+Z**, **Ctrl+Shift+Z**     | undo, redo                                                                              |
| **Ctrl+A**                       | check every frame                                                                       |
| **Del**                          | erase the selected pixels; on the filmstrip, remove the frame or the checked frames     |
| **Esc**                          | deselect, or cancel a turn or a new canvas                                              |
| **Ctrl+Shift+I**                 | invert the selection                                                                    |
| **Shift+H**, **Shift+V**         | flip across, flip down                                                                  |
| **Ctrl+[**, **Ctrl+]**           | turn 90° left, right                                                                    |
| **Enter**                        | apply a free turn or a new canvas, or close a polygon                                   |
| **Ctrl+D**                       | with the anchors tool, copy the previous frame's anchors; otherwise deselect            |
| **Shift+N**                      | new paint layer                                                                         |
| **Ctrl+J**                       | duplicate the layer                                                                     |
| **Ctrl+E**                       | merge the layer down                                                                    |
| **/**                            | hide or show the layer                                                                  |
| **Alt+[**, **Alt+]**             | the layer below, above                                                                  |
| **F2**                           | rename the layer                                                                        |
| **O** (held, on the colours tab) | show the frame without the recolour                                                     |

If **Ctrl+Shift+I** does nothing, the selection tab's **invert** does the same.

Most of these keys can be changed in settings › **keys** (see [Shell](app-shell.md#keys)).
