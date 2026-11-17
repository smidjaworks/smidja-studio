# Recipes

A recipe is a named plan of steps run on the server. **Asset from a board** reads a board or one of its groups, describes its pictures, writes prompts into a generate tab of its own, renders them and stops for you to keep what fits. **Walk sheet from a board** goes on from the clip you kept to a frame set, the frames that stand out, the background removed, a packed sheet and a walk animation. **Clip to sheet** is that second half on a clip you kept, offered by **then…** after a run that made clips. **Refine a picture** is the prompts step's refine loop (render, describe, improve, round after round) as a recipe. These four come built in; the game's own recipes join them. A run is a recipe on something: *Ember · asset from a board* is the recipe on the Ember group.

The place is experimental and off until you turn it on in settings › features.

## The start page

With no runs yet the place opens on a start page; once there are runs it opens on **all runs**, or on the run that is going or waits for you. It asks **what should the board become?**: say it in the planner's box, choose what it is made on, and **plan it**; the plan opens as a draft. The lines under the box (*a walk cycle of the hero*…) fill it in for you. Or **open a recipe** from the list: each row says its steps, what it runs on and how often it ran. **+ new run › plan it from a line…** and *start over* at the top of the recipe list in the head come back here.

## Runs as tabs

- Every run that is going or waits for you is a **tab** over the place, as generate's runs are: its name, the step it is on, a ring of the steps done and *2/5*, or **waits for you** in amber (those come first). A run that ended says *done*, *failed* or *stopped*. Hover a tab for the run's number and when it started. × closes a tab; the run stays in all runs.
- **All runs**, the first tab, lists every run: those that wait for you, then those going (with **stop the run**, which a run that waits for you has too), then those ended (with what went wrong when one failed). **Open** brings a run back as a tab. Filter *all*, *going* or *ended*.
- **+ new run** opens a recipe in a tab of its own, or the planner's line.

## The place

- On a run's tab the head says the run, its number, when it started and its buttons: **stop the run**, **run again** once it failed or was stopped (a new run of the same plan, from its first step), or **then…** after it. On the new run's tab it picks the **recipe** and what the run is **made on**: the whole board, or a group of it. **Run the recipe** starts one, and its tab opens.
- The steps go across the top. A done step is ticked; the one waiting for you is marked. Under each, what it gives, *stops for you* or *running*; the step a run failed at says *failed*, the one it was stopped at *stopped*.
- Below, the chosen step's **form**: its inputs, drawn from what the step takes. An input an earlier step fills shows as a chip (*from step read*). *Read the board* shows what it will read there: pictures, notes, pages, colours and groups. **Stop for me after it** parks the run after that step so you can look. Changed inputs are the next run's; while a run is shown the form is read-only.
- **Made so far** beside it: a card per step that answered, with the prompts, the renders as thumbnails, *open the tab →* and *open assets →*.
- While the run **waits for you**, a band under the steps says which step and why. Keep what fits in assets, then **go on**. The assets place shows a band too while a run waits there: it names the run and offers **open recipes →** and **go on**. After a round of a loop the band offers **another round** or **finish the loop**.
- After the workbench restarts with runs on the line, nothing starts by itself. A note says **Recipes are paused** and why: **resume** lets the line go on, a run that was cut off first, from the step it was on; **clear the line** stops the runs it holds. A cut-off run says *interrupted* and has **stop the run** and **resume** of its own. When rendering is paused too, resume both: a run that renders waits for the render line.
- A run whose step finds **ComfyUI not answering** does not fail: it is held the same way, and the note says so. Start ComfyUI again, then **resume**: the run goes on from that step, with what the earlier steps made kept.

## The planner

- The band at the foot. Say what to make (*a walking sprite sheet of Ember, side view*), press **Enter** or **plan it**, and the model writes the steps; nothing runs. Shift+Enter starts a new line. Its calls show as rows, its words under them.
- The plan shows above as a draft (*planned*). Change its knobs, **run the plan**, or **save as a recipe…** to keep it by name among the game's recipes.
- Say what to change (*only one clip, and stop after picking*) and the model rewrites the plan.

## From the chat and from an agent

The board's chat and an MCP agent can **list the recipes** and **run one** on a board or a group; the run shows here. With *ask first* on, the chat does not run recipes: a run is a real thing.

## Where things land

- Prompts go into a generate tab named after the run; renders are that tab's, reviewed in assets.
- A sheet and its animation are kept in the assets; the *into the catalog* step puts them into a character's or an asset's slot.
- Every run is a line in the history rail: started, waits for you, ran, stopped, failed.
