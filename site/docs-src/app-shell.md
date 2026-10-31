# Shell

The frame around every page: the open games, the places rail, the steps and settings.

## Title bar

- Each open game is a tab. **+ open** opens a game folder, or a folder of footage straight onto the build steps. A closed game can be reopened from the same dialog.
- On the right: activity, the log (once turned on in settings), ComfyUI status, dark mode and settings.
- A pill shows a job running on a step you are not looking at, with its progress. Click it to see the job.

## Places rail

The left edge lists the open game's places in three groups:

- **make**: the idea board, generate and compose.
- **kept**: saved prompts, the assets (renders to review and everything kept), and frame sets.
- **plan**: the catalog and levels.

At the bottom is the game itself: disk use, pipelines and footage folders.

## Steps

Generate has three steps (pipeline, prompts, render), ending on a button that opens what waits for review in the assets, and compose has four (pick, edit, sheet, scene). A step that is done gets a tick, and one you can't open yet says why. A game opens on its first unfinished step.

## Landing page

With no game open you see your games, newest first, and a card to start a new one from an idea or from footage.

## Activity

The activity button slides in a timeline of what the game has made, grouped by day. Click an entry to go to the step that made it. Pin it to keep it beside the page.

## Settings

Sections for ComfyUI, the LLM, the library folder, the gallery (what tiles and the viewer show in each place), external programs, appearance, keys, behaviour, the log and updates. Every setting saves as you change it. Use the search box to find one.

## Keys

- **Ctrl+K** opens a command box: type to find a game, frame set, prompt, picture or action.
- Every key can be rebound in settings › keys.

## Starting and stopping

From a checkout, `uv run asset-workbench` serves the page; Ctrl+C or **quit** stops it. The installed app runs from a tray icon with Open, Open data folder and Quit.
