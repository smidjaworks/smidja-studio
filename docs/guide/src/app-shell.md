# Shell

The shell is everything around the place you are working in: the title bar with your game's name and menu, the rail of places down the left, and the panels that belong to no single place, such as jobs, history, settings and this guide. It looks the same wherever you are, so this page is a map of the whole window. Read it once to find your way; come back when you wonder what a button at the edge does. To see the settings for ComfyUI and the language model filled in, watch [Before you start](guide.md#before-you-start) in the guide.

A word used throughout: a *game* is a folder on your disk. Everything you make for it (prompts, renders, frames, sheets, its catalog) is kept in that folder.

## Landing page

With no game open you see the games page. Your games are listed newest first, each card showing its latest renders and how far it has got, with a calendar of the days you worked. A card named **start a new game** is the way in. It has two doors: **from an idea**, when you will write prompts and render pictures, and **from footage**, when you already have a video or a folder of frames and want to go straight to working on those.

To take a game off the list, right-click its card and choose **remove from the list…**. The app asks first. Only the entry goes: the game's folder and everything in it stay on disk, and opening the folder again brings the game back. In the desktop app, a game whose window is open has to be closed first.

There is no rail of places yet, because every place belongs to a game.

While a game opens, an anvil in the middle of the window is struck by a hammer, with *opening* and the game's name under it. A game with frames the app has not measured yet shows a bar and a count there too, so you can see how far it is.

In the desktop app, clicking a card opens its game in this same window. Two games can still be open side by side, each in a window of its own: open the second one from [your game's menu](#your-game-s-menu). A card whose game already has a window says **window open**, and clicking it, or **show its window** in its right-click menu, brings that window to the front.

### A game that moved

A game remembers where its folder was. If you move the folder, copy it to another drive, or bring it over from another computer (from Windows to Linux, or back), the landing page can no longer find it there. Its card then says **not found at this path**, with a yellow edge down its left side and its pictures greyed out, instead of failing when you click it.

Click **choose where it is now…** and pick the folder where the game is now. In the desktop app your system's own folder window opens, and the game opens in a window of its own; in a browser a small window asks you to type or paste the path, and **open it from here** opens the game in the same tab. The app checks that the folder you chose really is this game, so picking another game's folder by mistake is refused and nothing changes. A game made with an older version of the app carries no mark to check by; then any folder that holds a game's work is taken, and the message says so.

Every place the game remembers a file by its full path is updated to the new folder, and the game opens with a message saying how many paths moved. Folders that live outside the game, such as footage folders kept on another drive, cannot be guessed. When one of those is not found either, the message says how many; in the game's footage sources each one is marked not found, with **choose…** to point it at its new place (see [Footage sources](app-game.md#footage-sources)). In a browser, **sources →** in the message opens that list.

If you no longer want the game, **remove…** takes it off the landing page, asking first. Nothing on your disk is deleted, and you can add the folder again later.

## Title bar

The title bar runs along the top and stays in every place. Its middle says where you are: the game's name, then the place and the step, like **fox girl › generate › render**. Click the place and step to open the same search box as **Ctrl+K** (see [Keys](#keys) below), for when you would rather click than remember the key. On the games page the middle reads **search or run a command**.

The title bar is also the window's own top edge. Drag it to move the window, double-click it to fill the screen or bring the window back, and drag any edge or corner to resize it. Its right end has the window's buttons: minimise, maximise (restore while the window fills the screen) and close. Close closes that game's window, and what runs goes on (see [Starting and stopping](#starting-and-stopping)).

### Your game's menu

Click the game's name in the middle of the title bar for its menu.

Under **this game**, **rename…** changes the name in the title bar and in lists; the folder keeps its name. **sources…** lists the game's own folder and any *footage folders* it reads. A footage folder is a folder of frames elsewhere on your disk that the game uses without copying it. The main folder keeps the game's prompts, renders, assets and catalog; a footage folder only brings frame sets, and what is built from them goes into its own `out/` folder.

Under **other games** are your other games. Pick one and the app asks where to open it, as many editors do: **this window**, in place of the game you are in, or **new window**, beside it. Tick **remember my choice** and it stops asking; **settings › window** changes that back (see [Settings](#settings)). A game that already has a window is not asked about: its window comes to the front.

**open a folder…** and **start from frames or video…** bring up your system's own folder window. Choose a folder there and it opens: **open a folder…** opens it as a game, with its prompts, renders and catalog, and **start from frames or video…** skips the making steps, to work on pictures or a video you already have. Run from the repository in your browser, the app shows a dialog instead, where you type or paste the folder's path and choose between the two. A folder the app has worked in before is recognised and opens as a game. Renders and frames go into the folder you open (into `smidja/` inside a [Godot project](app-godot.md)), and the app keeps its own notes, prompts included, in an `.asset-workbench` folder there.

**all games…** shows the games window, the games page with every game on it.

### The buttons on the right

From left to right:

- **jobs** shows how much is going on, for example *jobs · 3 running · 2 wait for you*. Click it to open the jobs page, described below.
- **history** opens the timeline of what the game has made.
- **log** appears only after you turn it on in settings. It opens [the log](app-log.md), a record of everything the app did.
- The moon switches dark mode on and off.
- The gear opens settings.

### The status bar

A thin bar runs along the bottom of the window, in every place. On its left the place you are in says how much it holds and what you have selected, for example *16 to review · 3 selected* in the assets. A place with nothing to count leaves it empty.

On its right:

- **ComfyUI**, the program that renders your pictures, with a coloured dot and the name of the ComfyUI in use: green while it answers, red and *not answering* while it does not.
- **LLM**, the language model, with its dot and the connection in use, or *not asked yet* before the app has tried it.
- When something else needs a look, such as web search not answering or a Godot project behind, an item says how many more there are. When a newer version of the app is out, *something new* appears in blue.
- The app's version. Click it to open settings › **about the app**.

Click ComfyUI, LLM or one of the others to open the list described below.

### What answers

Click an item in the status bar to open a short list of what the app watches, under *connections* and *the app*. Each line has a coloured dot (green when it answers, red when it does not, grey while it is not known yet), its name, and a line about it: where ComfyUI runs and how quickly it answered, or why it did not answer and when it was last asked.

- **ComfyUI** has **check again**, and **change host…** in its line, which opens its settings. If you have saved more than one ComfyUI, a small list under the line names the one in use; pick another and your renders go there from then on, except those of a pipeline you gave a ComfyUI of its own. A ComfyUI that some pipeline runs on has a line here too, so you can see whether it answers. The language model's line has the same list when you have saved more than one connection. While ComfyUI does not answer, every place that renders shows the same warning band (*ComfyUI is not reachable*), and its render button stays off until ComfyUI answers again. If you render on Comfy Cloud (with that feature on) and it does not accept your key, the line says *key refused* (or *needs a key* when none is stored) instead: the cloud is there, it just will not let you in.
- The language model and web search each have **check now**. The list stays open, so you see the answer.
- **updates** appears when a newer version is out, with **see what's new →**.

At the foot, **settings › connections →** opens the settings that choose how often each one is asked. Escape, a click elsewhere or a second click on the item closes the list.

### Messages

Short messages drop in under the title bar. A plain one leaves by itself after a few seconds; an error stays until you close it. Some carry a button, such as an undo.

If the app's own server stops answering, a message says so with **check again**. It stays until the server is back and then changes to *answers again*.

## Places rail

The rail down the left edge lists the places of the open game, in three groups.

**make** is where things are created:

- [board](app-board.md): a canvas for the game's ideas, where you collect reference pictures and notes before anything is generated.
- [recipes](app-recipes.md): plans of steps the app carries out for you, one after another. It is hidden until you turn it on in settings.
- [generate](app-generate.md): write prompts and render them.
- [edit](app-edit.md): work on the frames of a frame set by hand. A *frame set* is a folder of pictures that belong together, usually the frames of one animation. A number on the button counts the sets that still wait for you to pick their frames.
- [sheet](app-pack.md): pack a frame set into a sprite sheet and name its animations.
- [layers](app-compose.md): lay frame sets over each other to make a new one.

**kept** is what you have:

- [assets](app-assets.md): renders waiting for your review and everything you kept, with a count of what waits. The game's [frame sets](app-framesets.md) are behind their own chip there.
- [prompts](app-prompts.md): your saved prompts.

**plan** is what the game needs:

- [catalog](app-catalog.md): the list of what the game needs, and how far along each part is.
- [levels](app-level.md): the levels of the game, put together from backgrounds, characters and props.
- [story](app-story.md): what the game tells, as acts, quests and steps.
- [sound](app-sound.md): how each character sounds, and the lines they say, recorded. It is there once you turn it on.

At the foot of the rail is [game](app-game.md): how much [disk](app-disk.md) the game takes, its pipelines, its footage folders, its tags, what the models behind its art allow, and **about**, where the game's view is set. Under it is **guide**, these docs as a place of their own.

Recipes, levels, story and sound are marked *experimental* with a small flask: they work, but may still change or be removed. The board's chat and its web search are experimental too, and so is rendering on Comfy Cloud. You can turn them, and the catalog, off in settings › **features**.

When you open a game it comes back to where you left off. A new game started from an idea, with nothing made yet, opens on the board.

## Steps

Generate is the one place that is a sequence of steps, shown across its top: **pipeline** (choose how pictures are made), **prompts** (write what to make) and **render** (make them). A step that is done gets a tick. One you cannot open yet is greyed and says why. The current one is filled.

After the last step, a button reading **review N in assets →** takes you to the assets, where the new renders wait for you to keep or drop them.

Edit, sheet and layers have no steps. Each opens on the frame set or sheet you had open last.

## Jobs

Rendering takes time, and the app does not make you wait in front of it. The **jobs** button in the title bar opens the jobs page: one table of everything running or waiting, grouped by line, with the job you picked shown on the right. You can also press **Shift+J** from anywhere, or type *jobs* in the Ctrl+K box.

Five tiles at the top count the jobs: **running**, **waiting**, **needs you**, **failed today** and **done today**. Click one to see only those jobs; click it again to see them all.

The table has a heading for each line: the **render line**, the **recipes line**, and **other work**. The heading says how many jobs it holds and about how much work is left, for example *about 13 min of work*, once the line has finished a job to go by. Its **pause** holds that line: nothing new starts, and a render going stops after its picture. Click **resume** to carry on.

Each row says the job's state, its first picture, what it is, where it was asked, how far it has got, when it began and how long it has run. If you have saved more than one ComfyUI, it also says which one the render runs on. Its buttons are behind **⋯**. Click a row to show it on the right: the pictures it has made so far, how far it has got, and its buttons.

The buttons a job has depend on where it stands:

A **running** job is a render or a recipe run. A render has **pause** and **stop now**, and **open in generate →** to see every picture as it arrives; a recipe run has **open the run →** and **stop**. If the connection to ComfyUI drops, the render says *waits for ComfyUI* and carries on by itself when ComfyUI answers again, picking up a picture ComfyUI finished in the meantime. If ComfyUI was restarted and forgot the picture, that one picture fails. If ComfyUI does not come back within 10 minutes, the render fails.

Work the page does itself, such as building a sheet of moves or importing files, is listed under **other work**. It carries on while you look at the jobs page.

A **waiting** job waits its turn, with its place in line and **take it off**. Renders run one after another on a single line. Describing a picture and splitting one into layers use ComfyUI too, so they queue behind the renders asked for before them: *describe · fox.png* is listed here until its turn comes. A render that was cut off because the app restarted is here too, marked *cut off by a restart*. Its **resume** makes only the pictures it had left.

A job that **needs you** is a dialog whose renders are ready, a recipe run that asks a question (**answer…**), or a line that was paused after a restart (**resume**).

**show** at the top switches between what runs **now**, what **ended today**, and **all** of it. Only the last few renders that ended are listed; history keeps the rest.

The jobs button stays lit while the page is open. To go back where you were, click the button at the top left, which names that place (**← assets**), press **Escape** or **Shift+J**, or click the jobs button. The page has an address of its own, so reloading keeps you on it.

### When something takes a while

Anything that takes more than a moment tells you it has started. The button you pressed keeps its colour, shows a small turning ring, and says what it is doing, such as *saving…*. Pressing it again does nothing until it is done.

Work that goes on somewhere else, or that opens another place when it is ready, shows a message at the top of the window: *decoding video*, *opening deer-walk…*, *keeping*. It has a bar that fills as the work gets on, **jobs →**, which opens the jobs page with that row lit, and **stop** when the work can be stopped. The message goes away when the work is done, and the place opens or another message says what was made. A place that is still reading what it shows says so, for example *reading the frames…*, instead of looking empty.

### Dialogs that render

Several dialogs start renders: editing a picture with a pipeline, changing a character's view, making moves, and filling in a catalog character's missing directions. Such a dialog closes as soon as its renders start, so the window is yours while they run.

The jobs page then shows one row for that dialog, with a button named for what waits in it: **pick the views…**, **pick the clips…**, **see the edits…**. Click it from any place, even after reloading the page, and the dialog opens where it had got. A message tells you when the renders are ready, with the same button. If some were stopped or failed, it says how many were made. The row stays until you dismiss it or finish the dialog's work.

An edit or a variant has no dialog to come back to. Its results wait in the assets, and once they are ready its row leads with **review N →**, which opens the review of just those results.

### Dialogs that wait for a model

Some dialogs wait for a language model or for ComfyUI to answer, not for renders: writing story steps from text, writing prompts from the board, describing an image, and splitting a picture into layers. You can close these while they work too. Their row has **hide** and **stop**, and a message tells you when the answer is ready.

This kind of waiting lives only in the page you have open. Opening another game stops it, and reloading the page cuts it off. Either way a message names what was stopped, nothing of it is kept, and you ask again.

## History

The **history** button slides in a timeline of what the game has made, grouped by day: prompts saved, batches rendered, pictures kept, frames picked, sheets packed. It lists only what has finished; what is running now is in jobs.

Click an entry to go to the place that made it. A render's entry shows small pictures and unfolds to the settings it was made with. Pin the timeline to keep it beside the page.

## Dialogs

A dialog grows with the window: taller on a tall screen, and the ones that show a grid of pictures or clips (a picker, make moves, change view) wider too. A dialog keeps one height from tab to tab and step to step, so it does not jump while you work in it.

Every dialog ends the same way. Its foot says in a few words what will happen, such as *48 frames → deer-walk · pick opens on the suggested ones*, and the button beside it names what it does and how many, such as **remove 3 versions** or **keep 2 in assets**, so you can read the outcome before you press it. A button that removes or replaces something is red. A dialog that works on pictures, such as crop, match size or build sprites, has two panes: the pictures on the left, where you see what goes in and what comes out, and your choices in a column on the right.

Wherever a dialog asks you to choose a picture the app already holds, it is the same one: see [Pickers](app-pickers.md).

## Settings

The gear in the title bar opens settings, in a dialog nearly the size of the window. It lies over the place you are in, which stays visible behind it. Settings are the same for every game.

There is no save button: each change is kept as you make it. The one exception is a secret key (for a language model, a search service or a hosted ComfyUI). A key is kept only when you press **store key**, or, for a ComfyUI or a language model, when you save the host or connection it belongs to. It goes to your operating system's own password store and is never shown again.

**close**, the ×, Escape or a click outside the dialog takes you back to the place as you left it. Settings opens on the section you last looked at. The search box above the list of sections finds a setting by its name.

The sections come in two groups. Under **services**:

- **connections** is where settings opens the first time. It lists what the app talks to (ComfyUI, the language model, and web search and the voice server while those features are on), each with what it is for, where it points and whether it answers. **test all** asks every one, and **set up →** goes to that service's own section. Each service is asked once when the app starts, as soon as it is set up, and again while the app runs. Choose how often on its row: **only at start**, every minute, every 5 or 15 minutes, or every hour. The row says what it last answered, such as *answered 2 minutes ago*, or *no answer* and why, with **check now** beside it. Unless you choose otherwise, ComfyUI is asked every minute, a language model on your own machine and the voice server every 5 minutes, and your own search service every 15. A hosted model or search that is asked with a key is asked only at the start until you choose an interval, since each request may be billed. A service that stops answering turns its item in the status bar red, or is counted there, and the page that needs it says so. No message pops up.
- **ComfyUI**: every ComfyUI you have saved, one line each, with its name, its address and whether it answers. One is *in use*: that is where your renders go unless you say otherwise. To render everything on another, press its **use this**, or switch from ComfyUI in the status bar. You can also give one pipeline a ComfyUI of its own, or send a single tab's renders elsewhere ([Where a pipeline runs](app-generate.md#where-a-pipeline-runs)). Each line's **⋯** has **edit…**, **test** and **remove…**; the one in use cannot be removed until another is in use. **add a host…** asks for a name (*the 4090 box*) and the address ComfyUI serves on. The first time you open the app, the address you already had becomes your first host, so nothing changes until you add another. Under the hosts sits the folder of workflows offered in every game. That is all you need for a ComfyUI of your own. Under them, **background colour for sprites** is the colour every new picture is asked for behind its subject, magenta to begin with ([Background colour](app-generate.md#background-colour)).

  Comfy Cloud, the hosted ComfyUI, is experimental and off until you turn it on in settings › **features**, among the parts of a place. It has been built from Comfy Cloud's published documentation but not yet tried against the real service, so expect rough edges. Once it is on, the dialog that adds or edits a host has an **API key** field too, and the address's hint mentions the cloud. To render on Comfy Cloud, press **add a host…**, call it *Comfy Cloud*, type `https://cloud.comfy.org` as the address, paste the key Comfy Cloud gave you (you create one at `platform.comfy.org`, under your profile's API keys; it comes with their paid plans), add it and press its **use this**, or send only the heavy pipelines there and keep the rest at home ([Where a pipeline runs](app-generate.md#where-a-pipeline-runs)). The key is kept for that host and sent to it alone, so your own ComfyUI never sees it, and switching back and forth keeps it. To change the key, edit the host and paste the new one; leaving the field blank keeps the stored key. Removing the host removes its key. **test** tells you whether the cloud accepts it: *key refused* means the key is wrong or no longer valid. A workflow has to use models and nodes the cloud has, and the pipelines list marks the ones it cannot run, just as it does for your own ComfyUI. Turn Comfy Cloud off again and the row goes away and the app stops sending the key; it stays stored, and comes back into use when you turn the feature back on.
- **LLM**: the language model that writes and rewrites prompts and answers in the board's chat. You can save several connections, say the model on your own machine and a hosted one, and use one at a time: the one *in use* writes every prompt. Each connection's line shows its provider and model, and whether its last test passed. Press **use this** to switch, here or from LLM in the status bar; the **⋯** has **edit…**, **test** and **remove…**. **add a connection…** opens a dialog with a list of providers: a local server on your own machine (Ollama, LM Studio or vLLM), OpenAI, Anthropic (Claude), DeepSeek, GLM, Together AI, and **Custom** for any other address that speaks the OpenAI API. Pick one, and its base URL (the address it is reached at) and a model are filled in for you to change; the line under the provider says whether it needs a key. Paste the key if it asks for one (a local server does not) and press **test** to try it before you add it: the answer shows beside the button. If you close the dialog half-way, what you typed is still there when you open it again, until you reload the app. A key belongs to the provider, so two connections to the same provider share it; for a second account, add a **Custom** connection at that provider's address and paste the other account's key there. A **Custom** connection's key belongs to its address and is sent nowhere else, so two of them at different addresses each have their own; leave the field empty when the address asks for none. **test** at the top of the section tries the connection in use. **writes prompts for** names the image model your prompts are shaped to. While the model does not answer, everything in the app that would ask it says so, and the board's chat offers only the providers whose test passed. The app knows what the common models can do: whether they can look at pictures (only those are shown the board's pictures in the chat), call tools, and take a temperature. If it is wrong about a model, you can say otherwise in `settings.json` under `llm_models`, for example `{"local": {"my-model": {"sees": "yes"}}}`.
- **web search**: what the board chat's web search goes through. Pick **Tavily**, a hosted search service (what you search for is sent to Tavily, and it needs a key), or **smidja-search**, a search service you run yourself (the query stays with it, and it takes a key only if yours asks for one). Only the chosen provider's settings are shown. **test** asks whether it answers without searching for anything, and the result is remembered. This section is there only while the web search feature is on.
- **voice server**: smidja-voice, the program that gives your characters their [voices](app-sound.md). It runs on your own graphics card, so nothing your characters say leaves your computer. Give the folder you installed it in as **smidja-voice folder**, then press **start it**. The first start can take a minute, and it stops again when you quit the app. If it does not start, the reason shows under the section's name. If you have already started it yourself, there is nothing to press: the app finds it at **voice server address** and leaves it running when you quit. This section is there only while sound is on in **features**.
- **model prompts**: the instructions the app itself sends to a model, such as the chat's opening instructions or the questions asked when describing a picture. Pick one from the list to change its text. It is kept when you leave the box, and every later request uses it. A text the app cannot use, say one missing a variable it needs, is not kept: the reason shows under the box and the prompt is marked in the list, and your text waits there until you fix it or close the settings. Its variables (written `$name`) are listed under the box: a click puts one where the cursor is, and a preview shows the text with a sample filled in for each. **reset to default** takes one edit back; **reset all…** takes back every one. A few are shown with a lock and cannot be changed, because the app depends on the exact shape of the reply.
- **models** lists the models the app knows by licence. It opens on the **supported** ones, those a starter pipeline runs; **every known model** adds the others, which run as well in any pipeline you add. Each row says what the model is for, what its licence lets you do where your studio is, and links to the model's page and its licence's text. See [Models and licences](app-licences.md).

Under **workbench**:

- **assets**: the folder where kept pictures land, and what importing from disk accepts.
- **tiles and viewer**: what the picture tiles and the enlarged view show in each place, and with **open at first** which of the view's sections are open when it opens: file and tags to begin with. Turn every chip off and they all start folded.
- **playback**: how loud clips and tracks play, whether a clip opens muted, how far the arrow keys move a clip or a track, and whether a clip plays its sound when you point at it in a grid. See [Playback](#playback) below.
- **programs**: the image editors the app can open a picture in. On Windows it looks for Aseprite, Clip Studio Paint, Photoshop, GIMP, Krita and Paint.NET, on Linux for Aseprite, GIMP and Krita, and lists the ones it found; you can hide one, or give the path of one installed somewhere unusual. On Linux it finds programs from your package manager, Flatpak, Steam, and AppImages kept in **Applications** in your home folder; an AppImage has to be allowed to run as a program first, in its properties. A program installed as a **Snap** often cannot open the pictures the app hands it, because Snap keeps it out of hidden folders; install it another way. To add a program of your own, describe it in the file `editors.yaml` in the app's data folder. A program always opens a copy of the picture, never the picture's own file, so saving there does not change what the app holds.
- **window**: where another game opens when you pick it from your game's menu: **ask** each time (the start), **this window** or **new window**. Ticking **remember my choice** in the question sets it; set it back to **ask** here.
- **appearance**: the theme, dark mode and the **language**, English or Czech. The themes are **plum dusk** and **light**, and dark mode lies over either; picking a theme turns dark mode off, so that you see your pick. Picking a language reloads the page. This guide stays in English when the app is in Czech. **where your studio is**, in the EU or elsewhere, decides what the game's **licences** tab says a model's licence lets you do: see [Models and licences](app-licences.md). **selection tiles show** chooses the pictures on the selection tab's rules in edit: see [Selection tiles](#selection-tiles) below.
- **palettes**: the saved colour palettes that every game shares. Rename or remove one, or **import palette…** from a file written by the [extract-palette](tool-palette-extractor.md) tool.
- **features**: every place of the rail, and the parts of a place that can be switched. Recipes, the catalog, levels, the story and sound can be turned off; the other places are always on. Recipes and sound are off until you turn them on, and sound works only with the catalog on. The board's chat is a switch here too, and so is its web search, which is off until turned on and works only with the chat on. **Comfy Cloud** is one as well, off until you turn it on; it adds the **API key** field to the ComfyUI host dialog. A place you turn off disappears everywhere: from the rail, from the Ctrl+K box (its characters and assets too) and from the keys and behaviour sections. The page reloads when you flip a switch. Turning a place back on brings everything back; nothing is lost.
- **keys**: every keyboard shortcut, place by place. Click a key and press the new one to change it. A few keys are fixed (Escape, Enter, the arrows and a held space): they are greyed, show a lock and cannot be changed.
- **behaviour**: sizes, steps and delays the places use, such as how far one zoom step goes. The players' seek is under **playback**.
- **log**: whether the title bar shows the log button, and with **keep what agents said** whether the log keeps each turn of the board's chat word for word.
- **updates**: the version you have, and how often the app looks for a newer one: once a day, each time it starts, or never. **check now** asks at once. The check asks GitHub for the latest release and sends nothing about you or your games. A new version is announced once in a message, and *something new* shows in the status bar until you open this section. Here you can read what changed or choose **skip this version**. In the installed app, **download** and the new version's number fetches its setup; **close and install** then closes the app, runs the setup and opens the app again, keeping your games and settings. Run from the repository, the section shows the commands to type instead: stop the app, then `git pull` and `uv sync` in its folder, and start it again.
- **about the app**: everything a bug report needs, on one page: the version (and, when you run from a git checkout, the branch and commit), the Python it runs on, whether you are in the Smidja Studio window or a browser, the operating system, the data folder, the server's address and how long it has run, the ComfyUI and language model in use, the catalog file and the log folder with their sizes. See [About and bug reports](#about-and-bug-reports) below.

### Playback

Every player in the app shares one volume and one mute: the viewer's clip and track players, a track's tile, a sound on the board and a character's sounds in the catalog. Move the slider in any of them, or the **volume** in settings › **playback**, and they all follow. Moving the slider while muted turns the sound back on. **seek** is how far the arrow keys move a clip or a track.

#### A clip opens muted

> help: On: every clip you open starts muted, and turning the sound on for one clip does not carry to the next.

Off, which is how the app starts, a clip opens at the shared volume, and pressing mute in a player mutes every player until you press it again. On, each clip opens muted however the last one was left, and its mute button holds for that clip alone. Tracks are not affected.

#### Hover previews play sound

> help: On: a clip you point at in a grid plays aloud at the shared volume, but stays silent while something else is playing.

Off, which is how the app starts, a clip that plays under the pointer is always silent. On, it plays aloud, unless a track or another clip is already being heard: then it stays silent, so pointing at tiles never interrupts what you are listening to. Starting a track while a preview plays aloud stops the preview.

### Selection tiles

> help: What the pictures on edit's selection rules show: your frame with what each rule would take lit, or each rule on a little sample sprite that never changes.

In edit's **selection** tab, the rules under **pick by** are small pictures, like the background methods. With **your frame**, the default, each picture is the frame you are on, dimmed, with the pixels that rule would take lit up, so you see the take before you select. The picture is small, so a thin edge is drawn at least one dot wide however thin it really is. With **the rule**, each picture is the same little sprite with the rule's pixels lit, which explains the rule rather than your frame and stays put as you move between frames.

### About and bug reports

> help: What this copy runs on and where it keeps things, read from your computer and sent nowhere; copy details puts it all on the clipboard for a bug report.

Something went wrong and you want to tell someone? Open settings › **about the app** and press **copy details** at the top: every line of the page lands on your clipboard as plain text, ready to paste into a message or an issue. Nothing on this page is sent anywhere; it is read from your own computer each time you open it.

The **ComfyUI** line says which host is in use and whether it answers right now, just as the status bar does. **open the log folder** shows the folder where the app writes what it did, the file a helper will most likely ask for; **open the data folder** shows the folder that holds your settings and everything the app keeps for every game. Both open in your system's file browser. **model licences…** takes you to settings › **models**.

## Help and the guide

A setting whose name does not explain it has a small **?** after it. Press it for a sentence or two on what the setting does, and on what is wrong with it here when something is. Escape or a click elsewhere closes it. **read more in the guide →** opens these docs inside the app, in a panel over the right edge, at that setting's section and in the app's colours. The docs come with the app, so they work offline.

Every place and every step has a **?** after its title too, and **F1** does the same from anywhere: it opens the docs at the page about where you are. In generate's steps it opens the step's own section.

In the panel, the arrows go back and forward through the pages you opened there, and the house goes to the overview. The field under them searches every page and every run of the guide. Matches drop down as you type, each with its section, its page and the words found. The arrow keys move through them, Enter opens one and Escape closes the list. **open as a page →** shows the same page in the **guide** place, and **open in a window** shows it in your web browser.

In the guide's runs, a step that happens in one place of the app ends with a button such as **open generate →**. Press it and the app goes to that place in your own game, with the run still open in the panel beside it, so you can do the step yourself and read on.

The **guide** place, at the foot of the rail, shows these docs across the full width of the window, with their own list of pages beside the page. The arrows, the house and the search are in its head, with **open in a window** beside them. Its address keeps the page you are on, so a reload comes back to it.

From the Ctrl+K box, **open the guide** opens the panel at the overview and **go to the guide** opens the place.

If you are new, [the guide](guide.md) walks through making a character from start to finish, with a video for each part.

## Keys

| Key         | What it does                                                 |
| ----------- | ------------------------------------------------------------ |
| **Ctrl+K**  | opens the command box                                        |
| **F1**      | opens the docs at the page about the place you are in        |
| **Shift+J** | opens the jobs page, or goes back from it                    |
| **Escape**  | closes the open dialog, panel or history drawer, or leaves the jobs page |

**Ctrl+K** is the quickest way around. It opens a box near the top of the window, from any place. Type to find a game, a frame set, a saved prompt, a kept picture or an action, then move with the arrow keys and press Enter to open it. Tab lists what can be done with the highlighted result, and a leading `>` lists only actions. With nothing typed, the box shows what you opened from it last.

Each place has keys of its own, listed on its page. Most keys can be changed in settings › **keys**; the few fixed ones show a lock there.

## Starting and stopping

Start **Smidja Studio** from the Start menu, or from its desktop shortcut. The window shows *starting* while the app gets ready, which takes a few seconds, then your games. Each game opens in a window of its own, so two games can sit side by side; opening a game that already has a window brings that window to the front. Each game's window opens where you left it, at the same size. Starting the app again while it runs brings the window you used last to the front; the app itself runs only once.

Closing a game's window closes that game; if the page holds a change not saved yet, it asks first. When you close the last game's window, your games show again. If a render still runs then, every window hides into the tray, by the clock, and the app goes on: a render keeps rendering. Click the tray icon to bring the window back. Closing the games window while no game is open ends the app, unless something still runs. The icon wears a small dot for what runs: green while something renders, amber while it waits for you (the renders paused, or ComfyUI not answering), red when a render failed, until you open the window. Its menu says the same in words, and holds **Open Smidja Studio**, **Pause the render line** (or **Resume the render line**) while renders are left, **Open in browser** (the game of the window you used last), **Open data folder** and **Quit**. **Quit** ends the app. If a render still runs, or a window holds a change not saved yet, a window comes back and asks first.

If the app cannot start, the window says so in place of *starting*, with the end of its log. **open the log** shows the log file, **copy details** puts what a bug report needs on the clipboard, **try again** starts it again and **quit** gives up. If the app stops answering while it runs, the tray's menu offers **Restart the server**.

Run from its repository instead (the [overview](index.md#install) shows how), `uv run asset-workbench` in `apps/asset-workbench` serves the app and opens it in your browser, without the window's buttons or the tray; press Ctrl+C in that console to stop it.

The app runs on your own machine and serves its page only to your own computer.
