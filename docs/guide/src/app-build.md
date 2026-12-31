# Build

Build is the name for the part of the app where pictures become sprites. It is three places on the rail, **edit**, **sheet** and **layers**, and you usually go through them in that order: clean the frames up in edit, pack them into a sprite sheet and make its animations on the sheet, and, if you want, attach other sprites in layers. This page explains what the three places share: the frame sets they have open as tabs, a set's versions, and the bar above them. Each place has a page of its own: [Edit](app-edit.md), [Sheet](app-pack.md) with [Animate](app-animate.md), and [Layers](app-compose.md). To see a clip become a frame set and then a sheet, watch [Make her dance](guide.md#make-her-dance) and [Sheet and animation](guide.md#sheet-and-animation) in the guide.

## Frame sets

The three places work on one **frame set** at a time. A frame set is a named group of frames (single pictures, in order) together with a record of where each one came from. The frames in a set are copies. The renders, clips or files they were taken from are never changed by anything you do here.

Most sets start from a clip. In the [Assets](app-assets.md), a clip's right-click menu has **decode frames…**, and its player has the same button for the range you set there. It asks for the set's name and range, and whether to start the pick on the suggested frames or on **every frame** (the clip as it is); then the clip's frames become a new set and [Pick](app-pick.md) opens on it, so you can keep the ones worth keeping. Once you save your picks, edit opens on the set.

A set can also come from outside the app, or from renders you kept. That is **+ import…** in the set bar, described below.

## Versions

Every time you save picks or save in edit, and every time you remove the background, resize or even out the character's height, the set gets a new **version**. Version 1 is the set as it first came, then v2, v3 and so on. Versions are kept, and none is ever written over, so a pick or an edit you regret is not lost work: you go back to the version before it. Each version is a full copy of the set's frames, though, so a set you have worked on for a while can take a lot of room. Older versions stay until you remove them yourself, as described under *Removing versions* below, or for every set at once in [Disk](app-disk.md).

The **version** select sits in the set bar, under the set's tab. It lists the versions newest first, each with its first frame, a small tag saying what kind of version it is (**import**, **pick**, **edit**, **nobg** for a background removed, a size such as **32**, a height such as **h64**), and what made it. Choosing one makes it the current version, and that is all it does: no new version appears, and the later ones stay in the list, so you can switch back and forth as often as you like. Edit follows the version you choose: an edit you saved comes back with the painting and background removal it was saved with, so saving it again gives you that version again, never a later one. Anything in edit you had not saved yet is put aside, not lost, before the switch. When you save something after going back, say picks or an edit on v2 of a set that has five versions, the result is v6, made from v2.

The sheet and layers always use the set's current version. The frame set viewer and a set opened in the assets have the same select. There, choosing a version only plays it, until you press **make v<n> the current** (see [Frame sets](app-framesets.md)).

### Removing versions

> help: Which of the set's versions go: the ticked ones are removed with their frames, and a locked one stays, with the reason, because something still uses it.

The version select in the set bar also says how much room each version takes, at the end of its row. A version you can remove has a small **×** there. Pressing it asks first: a list of the set's versions opens with that one ticked, and **remove 1 version** removes it. Its frames are deleted and the list forgets it. Its number is never used again, so the next version you save still gets the next new number.

To clear out several at once, open **this set** and choose **remove older versions…**. The same list opens, newest first, with every version that can go already ticked, and the bottom of the window says how much the ticked ones free. **keep newest** starts at 1; raise it to leave that many of the newest versions unticked. Untick any you want to keep, then press **remove N versions**. Nothing is removed until you press it.

Some versions are always kept, and the list shows them with a lock and the reason:

- **the set's own frames**: version 1, the frames the set started with.
- **the current**: the version every place works on now.
- **edit works on it**: the version the editor lays your hand work on.
- **the current pick was made from it**: what picking again chooses from.
- **sheet <name> uses it**: a sprite sheet was packed from it.
- **<name> links it**: a catalog entry, such as a character's portrait or an animation slot, uses the set at that version.
- **<name> in assets was made from it**: a sheet or animation you kept in the assets came from it.

To remove one of these, first make another version the current, or point the sheet or catalog entry at another version.

## Sheets

The sheet place opens a **sheet** by name, and keeps the sheets you open as tabs, as edit keeps sets. Every set has a sheet of its own, named after the set. If you want a second sheet from the same frames, for example with a different layout, **open a sheet ▾** has **+ new sheet from <set>…**, which asks for a name and starts one. Opening a sheet opens the set it is packed from too.

## Tabs

Edit and layers show the sets you have open as **tabs** in a row at the top, each with its first frame, its name and how many frames it has. Click a tab to work on that set; the sheet place does the same with sheets. **open a set ▾** at the end of the row lists the game's other sets, grouped by character once a set belongs to one, and opens the one you choose as a new tab. A set you open anywhere else, decoding a clip in the assets or opening a set there, also arrives as a tab. The tabs are remembered for each game, so they are still there the next time you open it.

Each tab is on **pick** or **edit**. The switch at the start of the set bar changes it: **pick** chooses the set's frames again (see [Pick](app-pick.md)), **edit** works on them by hand. A tab remembers which it was on, and Back in your browser, or reopening the app, takes you back there.

The **×** on a tab closes it. The set stays in the assets; only its tab goes. To close several, right-click a tab: **close the others**, **close those to the left**, **close those to the right** or **close all**. When you close the last one, the place shows the sets you closed lately, newest first, with when you closed them. Click one to open it again where you left it, or go to **all frame sets, in assets →** or **pick frames from a clip →**.

## The set bar

A bar runs under the tabs in all three places. From left to right it holds:

- **pick | edit**, on edit only, described under *Tabs* above.
- **The version select**, described above (not on the sheet place). When the open set was made from another one, **↩ from <set>** opens the set it was made from. That set was not changed, so it is your way back.
- **A chip for new renders.** When you have kept renders that are not in the open set yet, a chip reads **+N kept renders not in the set**. Click it to see them, then add them all at the end of the set with one button, or **choose in assets** to pick which. Nothing changes until you click.
- **replace without asking.** While this switch is off, saving a sheet or an animation's preview file over an earlier one stops and asks whether to keep the old one or replace it. Picks and edits never ask, because each is a new version. Turn it on when you save the same sheet again and again and do not want to be asked each time. The switch is remembered.
- **+ import…**, which makes a set, and **this set ▾**, which acts on the open one. Both are described next.

When the game has no frame set yet, the place shows a start page with the same three ways to begin that **+ import…** has.

### Bringing frames in

**+ import…** makes a frame set in one of three ways:

- **from a folder of images**: every image in the folder, in natural order (frame 2 before frame 10).
- **from a video**: the video is decoded into frames. You can give a start and an end in seconds and a largest number of frames, so a long video does not become thousands of frames. Nothing is added to the game until the decode finishes, and **stop** adds nothing.
- **from your renders**: you choose kept renders in the assets.

Each way asks for the set's name. For a folder or a video, type or paste its path, or press **choose…** (**choose files…** for a video) to find it in your system's own file window. In a browser there is no **choose…**: type or paste the path, of the video itself for a video. When the name you type is already used, **if the name is taken** offers three answers (importing a folder or a video, it opens under **more**): **add to it** puts the new frames at the end of the existing set, **replace it** swaps the whole set, and **new name** waits for you to type another. You see the same three choices everywhere a set is made.

Replacing is the one to be careful with. A set that already has versions, cutouts or hand work in edit loses them with its old frames, and a line under the choice counts what goes before you confirm. The set's saved sheet stays, still made of the old frames, until you pack it again.

### What you can do with the open set

**this set ▾** lists what the open set can become and how to manage it:

- **character size…** (on edit): shows how tall the character is in each frame and saves the set's next version with every frame at one height. See [Edit](app-edit.md).
- **recolour…** (on edit): opens edit's colours tab, where the set's colours are changed as groups.
- **edit with a pipeline…**: changes the frames with an image model, described below.
- **mirrored copy…**: makes a new set with every frame flipped, left to right for a walk that faces the other way, or upside down. It takes the frames of the version the set is at, and turns their pivots, boxes and points over with them. The original stays as it is.
- **make moves…**: starts from the set's first frame and makes a clip for each move you ask for, on a sheet.
- **duplicate**: copies the set as it is now, as `<set>-copy`: the frames of the version it is at, with their pivots, boxes and points. Its earlier versions stay with the original.
- **rename set…**: renames the set and everything made from it. The dialog lists what moves first.
- **manage sets…**: opens every set of the game in the assets, with sizes and what uses each. See [Frame sets](app-framesets.md).
- **belongs to…**: says which character of the [Catalog](app-catalog.md) the set belongs to, or that it belongs to none. A set made from a character's renders, or linked from the character's portrait or animations, belongs to it already, and then the row names it (**belongs to Fox…**), so you can change it. **open a set ▾**, the assets and the character's page group the set under the character you choose.
- **assign to catalog…** (on the sheet): gives the set's saved sheet to a character in the [Catalog](app-catalog.md) as one of its animations. Save the sheet first.
- **remove older versions…**: lists the set's versions with their sizes, so you can free room (see *Removing versions* above).
- **remove set…**: removes the set. It asks first and says what goes with it. On Windows it is refused while one of the set's files is open in another program; nothing is removed then, so close the file and press it again.

A folder of your own that the app reads as it is (a footage folder, for example) can be mirrored, but not duplicated, renamed or removed here. It is your folder, and it keeps its name.

Removing the background, resizing and evening out the character's height are versions of the set, not sets of their own: Fox with its background removed is Fox's next version, not a set called *Fox-nobg* beside it. A new set is made by a copy, a mirrored copy, recolouring into a new set, and **save as a new set…** in the arrow at the end of each of those buttons in edit. The new set opens when it is ready, the original is left alone, and **↩ from <set>** takes you back to it.

### Sets made the old way

A set an older copy of the app made as a set of its own, such as a *Fox-nobg* made by removing Fox's background, is offered once to become a version. When you open one, a line under the bar asks whether to **fold into Fox as v7**. Folding makes its frames Fox's next version, moves the catalog entries, sheets and animations that used it over to Fox at that version, and removes the old set. If *Fox-nobg* has versions of its own, they all come along, oldest first, and the button says which they become (**fold into Fox as v7–v9**). Its layers come along too, unless Fox already has layers.

Two things cannot come along: hand work you have not saved in edit, and layers when Fox has its own. When there is any, the app asks first and lists what would be removed. Save the hand work in edit before you fold, and it comes along as a version. **keep it as a set** leaves it as it is, and you are not asked again for that set.

## Edit with a pipeline

To change frames where they are, use **with AI** in edit instead (see [Edit](app-edit.md)). This dialog is for making another set from them.

**edit with a pipeline…** sends frames of the set through a pipeline that takes a picture and an instruction (an image-edit pipeline such as Qwen-Image edit) and builds a new set from what comes back. You use it for changes that are easier to describe than to paint: "seen from behind", "change the colour of the cloak", "remove the hat". If no pipeline that takes a picture is set up, the dialog says so and points you to the pipelines.

On the left of the dialog, the pictures the pipeline takes stand side by side, each with the name of the pipeline node it goes into: the frame large, and any reference beside it. A reference gets nothing (it is left out of the pipeline), the frame again, or **another picture…** of your choice; the switch is under it. The set's frames are a strip underneath, where you pick the frame to send. On the right you choose the pipeline and write the instruction. The preset chips under it fill in common ones (seen from behind, from the front, a 3/4 view, change what it holds, change a colour, remove something, fix hands) and suggest a name for the new set. Then you decide how much to change:

- **this frame**: one frame, with 1, 2, 4 or 8 seeds. A seed is the number a render starts from, so each seed gives a different attempt at the same instruction. You look at the results and tick the one to keep, or press **use result N for frame M** under the large picture. **compare N…** lays the results side by side.
- **every frame**: all of the set's frames with one seed for all of them, so they stay alike. The new set is made from them in order.

**snap to the set's colours** keeps the results on the colours the set already uses, which helps an edited frame sit beside the unedited ones. When the pipeline has a prompt enhancer, **skip the prompt enhancer (faster)** sends your instruction as you wrote it.

Press **render N edits** to start. The dialog closes, and the work shows in the title bar and on the jobs page like any other render. When it is done, **make the set…** on the job opens the dialog again on the results.

Beside the results, a large picture sets the frame you sent against one result, so you can see what the edit changed. It starts on the first result; click another to look at that one instead (it is outlined), and use **←** and **→** to step through them. When you sent every frame, each result is set against its own frame. Under the picture, choose how to look:

- **before / after**: the frame on the left of a line, the result on the right. Drag the handle on the line to slide between them.
- **side by side**: the two next to each other at the same scale.
- **flicker**: the two swap twice a second, which shows small changes best.

The button in a result's corner still opens it full size. **make <name>** builds the new set from them. The original set is not changed, and every result also stays in your assets as a render. If none of the results is what you wanted, **let it go** makes no set and leaves the results in the assets.
