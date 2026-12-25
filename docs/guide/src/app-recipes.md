# Recipes

A recipe is a named plan of steps that the app carries out for you, one after another. Making an asset by hand means going through several places: you read the board, describe its pictures, write prompts, render them, keep what fits, and perhaps go on to frames, a sheet and an animation. A recipe strings those steps together so you start it once and only step in where your judgement is needed.

Six recipes come built in:

- **Asset from a board** reads a board or one of its groups, describes its pictures, writes prompts into a generate tab of its own, renders them and stops for you to keep what fits.
- **Walk sheet from a board** does the same and then goes on from the clip you kept: to a frame set (the clip's frames as pictures), the frames that stand out, the background removed, a packed sheet and a walk animation.
- **Clip to sheet** is that second half alone, on a clip you kept. It is offered by **then…** after a run that made clips.
- **Pixel clip to sheet** goes the same way for drawn pixels, with nothing softened and nothing measured: the frames you name, in the order they play, a hard cut on one background colour, each frame's own box if you give one, one exact size, and a sheet of six columns with no gap.
- **Picture to game piece** takes a kept picture on a plain background, a stool or a sign, cuts it out, cleans it and brings it to the width you say. A rug or a sign drawn flat can be laid on the floor or hung on a wall of a room seen from a high corner on the way. An agent runs it for you.
- **Refine a picture** is the refine loop (render, describe, improve, round after round) written out as a recipe. You do not run it from this place: it is started from a prompt on generate's prompts step (see [Prompts](app-prompts.md)), and it opens here so you can read its steps.

The game's own recipes join these: any plan you save by name.

A run is a recipe carried out on something. *Ember · asset from a board* is the recipe run on the Ember group of the board. Runs go one at a time for each game; a second one waits its turn.

The place is experimental and off until you turn it on in settings › features. It then sits between board and generate on the rail.

## The start page

With no runs yet, the place opens on a start page. Once there are runs it opens on the newest run that waits for you, or else on one that is going, or else on **all runs**.

The start page asks **what should the board become?** Say it in the planner's box, choose under **made on** what the run should read (the whole board, or one of its groups), and press **plan it**. The plan opens as a draft for you to look over; nothing runs yet. The lines under the box (*a walk cycle of the hero*…) fill the box in for you.

If you would sooner start from a recipe, the list under **or open a recipe** has a row for each one, saying its steps, what it runs on and how often it has run. A click opens it. Only a recipe that runs on a board can be started from its page here; one that runs on a clip or on a prompt opens to be read. A clip recipe is started with **then…** after a run that made a clip, and the refine loop from a prompt on generate's prompts step.

![the recipes start page: the question what should the board become, the planner's box with the whole board chosen and plan it, three example lines, and under them the four built-in recipes, each with its steps and what it runs on](../figures/place-recipes.png)

To come back to the start page later, choose **+ new run › plan it from a line…**, or **start over** at the top of the recipe list in the head.

## Runs as tabs

Every run that is going or waits for you is a tab over the place, in the same way as generate's tabs. A tab shows the run's name, the step it is on, and a ring of the steps done with a count such as *2/5*. A run that needs you says **waits for you** in amber, and those tabs come first. A run that ended says *done*, *failed* or *stopped*. Hover a tab for the run's number and when it started.

**×** closes a tab. The run itself stays and can be found in all runs. A right-click on a tab can also close the others, those to its left or right, or all of them.

**All runs**, the first tab, lists every run in three groups: those that wait for you, those going, and those ended. A row gives the run's name and number, the step it is on or how it ended (with what went wrong when it failed), and when it started or ended. **open** brings a run back as a tab, and **stop the run** is there until the run ends. A switch narrows the list to *all*, *going* or *ended*.

**+ new run** opens a recipe in a tab of its own, or the planner's line.

## Setting up and starting a run

On the new run's tab, the head picks the **recipe**, grouped into *built in* and *yours*, and what the run is **made on**: the whole board, or one group of it. From this place a run is made on a board; a recipe made on a clip is started with **then…**, described below.

The steps go across the top. Under each is what it gives (*gives notes*), or *stops for you* when the step always hands back to you.

Click a step to see its form below: the step's inputs, as fields you can change. An input that an earlier step fills shows as a chip instead (*from step read*), since it is not yours to type. A number left empty means the step uses its own value. The form of *read the board* shows what it will read where the run is made on: how many pictures, notes, pages, colours and groups. Tick **stop for me after it** on any step to have the run park there so you can look before it goes on.

**Run the recipe** starts the run and opens its tab. The inputs you changed apply to that run.

## Following a run

On a run's tab the head says the run, its number and when it started, and holds its buttons. The steps across the top show how far it is: a done step is ticked, the one in progress says *running*, and the one waiting for you is marked. While a run is shown its forms are read-only.

**Made so far**, beside the form, gets a card for each step as it answers: the prompts, the renders as thumbnails, with **open the tab →** to the generate tab the run wrote into and **open assets →** to its renders.

### When a run waits for you

Some steps need you. The usual one is keeping renders: the run has rendered, and only you can say which results fit. A band under the steps then says which step waits and why, for example *keep what fits in assets, then go on*. Go to the assets, keep what you want, and press **go on**.

You do not have to come back here to do that. While a run waits for its renders to be kept, the assets place shows a band too: it names the run and offers **open recipes →** and **go on**.

A step you ticked **stop for me after it** on waits in the same way: look at what it made, then go on.

In a recipe that loops, such as refine, the band appears after each round and offers **another round** or **finish the loop**.

### Stopping, running again and going further

A run that is going, waiting its turn or waiting for you can be ended with **stop the run**.

A run that failed or was stopped says so at the step where it ended: that step reads *failed* or *stopped*, and its form is shown. An ended run never continues from where it ended. Instead, **run again** starts a new run of the same plan, under the same name, from its first step.

After a run whose prompts were for a clip, once you have kept one, the head has **then…**. It offers the recipes made on a clip, **clip to sheet** among them. Picking one runs it on the clip you kept, and the place follows the new run.

### After a restart, or when ComfyUI is away

If the app restarts while runs are on the line, nothing starts by itself. A note says **Recipes are paused** and why. **resume** lets the line go on, a run that was cut off first, from the step it was on. **clear the line** stops the runs it holds.

A run the restart cut off is not an ended run. It keeps its tab, says *cut off* at the step it was on, is listed under *going*, and has **stop the run** and **resume** of its own. Its finished steps stay ticked, and resuming never repeats them.

When rendering is paused too, resume both: a run that renders waits for the render line, the queue of renders waiting for ComfyUI.

A run whose step finds ComfyUI not answering does not fail either. It is held in the same way, and the note says so. Start ComfyUI again, then **resume**: the run goes on from that step, and what the earlier steps made is kept.

## The planner

The planner is the band at the foot of the place. It lets you describe a run in words instead of choosing a recipe, and change a plan by talking about it.

Say what to make, for example *a walking sprite sheet of Ember, side view*, and press **Enter** or **plan it**. **Shift+Enter** starts a new line. The model writes the steps; nothing runs. Each step it plans shows as a row in the band, with its words under them, and if the plan has a problem that would keep it from running, a warning says what.

The plan then shows above as a draft, marked *planned*. From there you can:

- change its inputs, step by step, as with any recipe,
- **run the plan** as it is,
- **save as a recipe…** to keep it by name among the game's recipes,
- say what to change (*only one clip, and stop after picking*), and the model rewrites the plan.

The conversation in the band lasts only while the page is open. What is kept is the plan, once you run or save it.

## From the chat and from an agent

You do not have to be in this place to start a run. The [board](app-board.md)'s chat and [an agent](app-agents.md) connected over MCP can list the recipes and run one on a board or a group; the run then shows here like any other. With **ask first** on, the chat does not run recipes, since a run is a real thing, not a change that can be proposed first.

## Where things land

A run leaves its work in the places you already know:

- Prompts go into a generate tab named after the run. The renders are that tab's, and you review them in the assets.
- A sheet and its animation are kept in the assets. The *into the catalog* step puts them into a character's or an asset's slot.
- A frame set a run makes is a new one named after the run. It never changes a set you have open.
- While a run is on its way it is a row on the jobs page, with a way to open it, stop it or answer it.
- Every run is a line in the **history** timeline: started, waits for you, ran, stopped, failed.
