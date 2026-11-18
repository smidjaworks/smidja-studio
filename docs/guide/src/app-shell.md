# Shell

The frame around every page: the open games, the places rail, the steps and settings.

## Title bar

- Each open game is a tab. **+ open** opens a game folder, or a folder of footage straight onto the frame places: choose **as a game** or **on frames or video** beside the folder (a folder the workbench has worked in starts on as a game). A closed game can be reopened from the same dialog.
- On the right: history, the log (once turned on in settings), ComfyUI status, dark mode and settings.
- The **jobs** pill says how much is going on: *jobs · 3 running · 2 wait for you*. Click it for the jobs bar (below).
- A dialog that renders (edit, change view, make moves, the catalog's missing directions) closes when its renders start, so the window is yours while they run. The jobs bar lists it as one row with a button named for what waits there (**pick the views…**, **pick the clips…**, **see the edits…**): click it, from any place and after a reload too, and the dialog opens where it had got. A message says when the renders are ready, with the same button; if some were stopped or failed it says how many were made instead. The line stays until you dismiss it or finish the dialog's work. An edit's and a variant's button leads to the assets, where their results wait to review; once they are ready, its row leads with **review N →**, which opens the review of just those results. A dialog that waits for a model instead (steps from writing, prompts from the board, describe an image, split a picture into layers) can be closed the same way: its line has **hide** and **stop** while it works, and a message says when it is ready. That wait lives in the page: opening another game stops it, and a reload cuts it off; either way a message names what was stopped, nothing of it is kept, and you ask again.
- Messages drop in as toasts under the title bar; an error stays until you close it. When the workbench server stops answering, a toast says so with **check again**, and gives way to *answers again* once it is back.

The app has one game open at a time, in every browser window. If you open another game in a second window, the first window says so on its next change, makes no change, and shows the newly opened game.

## Places rail

The left edge lists the open game's places in three groups:

- **make**: the idea board, recipes (once turned on), generate, edit, sheet and layers.
- **kept**: the assets (renders to review, everything kept, and the frame sets under their own chip), and saved prompts.
- **plan**: the catalog, levels and the story.

At the bottom is the game itself: disk use, pipelines, footage folders, its tags, and about, where the game's view is set. Under it is the **guide**, these docs as a place of their own.

## Steps

Generate has three steps (pipeline, prompts, render), ending on a button that opens what waits for review in the assets, while edit, sheet and layers are places of their own, each opening the set or sheet you had last. A step that is done gets a tick, and one you can't open yet says why. A game opens on its first unfinished step.

## Landing page

With no game open you see your games, newest first, and a card to start a new one from an idea or from footage.

## Jobs

The jobs pill opens a bar on the right that lists everything that is running or waiting, in four groups:

- **running**: renders and recipe runs, each with how far it is and how long it has run. A render has **pause** and **stop now**; a recipe run has **open the run →** and **stop**. A render whose connection to ComfyUI dropped says *waits for ComfyUI*: it goes on by itself when ComfyUI answers again, and picks up the image if ComfyUI finished it meanwhile. If ComfyUI was restarted and forgot the image, that image fails; if ComfyUI does not come back within 10 minutes, the render fails.
- **here, on this page**: what the place you are looking at is doing, and work the page does itself, such as building a sheet of moves or importing files.
- **waiting on the line**: what waits its turn, with its place in line and **take it off**. Describing a picture and splitting one into layers use ComfyUI too, so they wait their turn behind the renders asked before them: *describe · fox.png* is listed here until its turn comes, and its dialog says its place. A render the workbench restarted under is here too, marked *cut off by a restart*, with **resume**: it makes only the images it had left.
- **waits for you**: a dialog whose renders are ready (its button opens it), a recipe run that asks you something (**answer…**), and a line paused after a restart (**resume**).

Pin it to keep it beside the page. History and jobs share that edge, so pinning one unpins the other; the other still opens over the page. When nothing is running the bar says so: what has ended is in history.

## History

The history button slides in a timeline of what the game has made, grouped by day. It holds what has ended; what runs now is in jobs. Click an entry to go to the step that made it. Pin it to keep it beside the page.

## Dialogs

A dialog grows with the window: taller on a tall screen, and the ones that show a grid of pictures or clips (a picker, make moves, change view) wider too. It keeps one height from tab to tab and step to step.

## Settings

The gear in the title bar opens settings in a dialog nearly the size of the window, over the place you are in, which stays in view behind it; the settings are the same for every game. **close**, the ×, Escape or a click outside the dialog returns you to the place, as you left it. Each section has an address of its own, so the browser's Back closes settings too, and each change is kept as you make it. It opens on the section you last looked at.

The first time it opens on **connections**: what the workbench talks to (ComfyUI, the LLM, and web search while that feature is on), each with what it is for, where it points and whether it answers; **test all** asks every one, and **set up →** goes to its section. Each one is also asked again by itself while the workbench runs: pick how often on its row (**never**, every minute, 5, 15 minutes or every hour), and it says what it last answered (*answered 2 minutes ago*, or *no answer* and why), with **check now** beside it. ComfyUI is asked every minute, a local LLM every 5 minutes and smidja-search every 15; an LLM or a search that needs a key (a hosted one, where a request may be billed) is asked only when you choose an interval. One that stops answering gets a mark in the title bar beside ComfyUI's (*LLM no answer*, whose menu asks again or opens settings) and is said once in a message; when the LLM does not answer, everything that asks it says so until it answers again. Then sections for ComfyUI, the LLM, web search, model prompts, assets (the folder where kept pictures land, and what import from disk takes), tiles and viewer (what tiles and the viewer show in each place), external programs, appearance (the theme, dark mode, and the **language**, English or Czech; picking one reloads the page), palettes (the saved palettes every game shares: rename, remove, or **import palette…** from a file extract-palette wrote), features, keys, behaviour, the log and updates. Every setting saves as you change it, except a key (the LLM's, Tavily's, smidja-search's), which goes to the OS keyring once you press **store key** and is never shown back. Use the search box to find a setting.

**LLM** shows the providers as cards; pick one and its base URL, model and API key sit in a group under its name, with **test** in the section's head. **Web search** is what the board chat's web line searches through: pick **Tavily** (a hosted search; what you search for is sent to Tavily, and it needs a key) or **smidja-search** (your own search service; the query stays with it, and it takes a key only when your service asks for one). Only the chosen provider's settings are shown, **test** asks it whether it answers without searching anything, and what the test showed is remembered.

**Model prompts** holds what the workbench says to a model in its own words: the chat's system prompt, describe's questions, refine's and the nudges' words, and the rest, grouped as the list shows them. Pick one to change its text; it is kept when you leave the box, and every later call (and what the page builds itself) uses it. Its variables (`$name`) are listed under the box, a click puts one where the cursor is, and a preview shows the text with each one's sample. **reset to default** takes one edit back; **reset all…** takes back every one. A reply's shape the workbench reads word for word is shown with a lock and cannot be edited.

**Features** lists every place of the rail with the version it came in, and the parts of a place that can be switched. Recipes, the catalog, levels and the story can be turned off; the other places are always on. Recipes, levels and the story are *experimental* (a flask in their corner of the rail, a badge by their title that says what it means, and a small badge on their Ctrl+K row), and recipes is off until you turn it on. The board's chat (experimental) and its web search (experimental, off until turned on, and only with the chat on) are switches too. A place you turn off is gone everywhere: from the rail, from Ctrl+K (its characters and assets too), and from settings › keys and behaviour. The page reloads when you turn one, and turning it back on brings it all back, nothing lost.

**Updates** checks GitHub for a new version once a day, each time it starts, or never, and **check now** asks at once. A new version is told once by a toast, and the gear has a dot until you open the section. There you can read its notes or **skip this version**; the installed app can **download** it and **close and install**, and a checkout is shown the commands to type.

## Help and the guide

A setting that is not obvious from its name has a small **?** after it. Press it for a sentence or two on what the setting does (and what is wrong with it here, when something is); Escape or a click elsewhere closes it. **read more in the guide →** opens these docs inside the app, in a panel over the right edge at that setting's section, in the app's colours. The docs come with the app, so they work offline.

Every place and every step has a **?** after its title too, and **F1** does the same from anywhere: it opens the docs at the page about where you are, at the step's own section when you are in a game's steps.

In the panel, the arrows go back and forward through the pages you opened there, and the house goes to the overview. The field under them searches every page and run: the matches drop down as you type, each with its section, its page and the words found; the arrow keys move through them, Enter opens one, Escape closes the list. **open as a page →** shows the same page as the **guide** place, and **open in a window** in a browser tab. **open the guide** in Ctrl+K opens the panel at the overview.

The **guide** place, at the foot of the rail, shows these docs the full width of the window, with their own list of pages beside the page, as on the web. The arrows, the house and the search sit in its head, and **open in a window** beside them. **go to the guide** in Ctrl+K opens it. Its address keeps the page you are on, so a reload comes back to it.

## Keys

- **Ctrl+K** opens a command box: type to find a game, frame set, prompt, picture or action.
- **F1** opens the docs at the page about the place you are in.
- Every key can be rebound in settings › keys.

## Starting and stopping

From a checkout, `uv run asset-workbench` serves the page; Ctrl+C or **quit** stops it. The installed app runs from a tray icon with **Open Smidja Studio**, **Open data folder** and **Quit**.
