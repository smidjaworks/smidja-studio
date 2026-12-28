# Working with an agent

An AI agent on your computer, such as Claude Code, can work in the workbench while you watch: gather references on a board, set up the catalog's characters, tag your assets, run a recipe, or make a clip again with a new seed. It does this with the same tools the [board](app-board.md)'s chat uses, handed to it over MCP, the way agents are given tools from other programs.

Everything it does shows in the app as it happens, as if you had done it yourself, and it lands in the game whose window you have open, or the one you tell it to work on.

You can use the same tools yourself, without an agent: [From a terminal](app-terminal.md) tells how to run them as commands and put them in a script.

## Setting it up

The agent talks to the workbench through a small program named `workbench-mcp`. The desktop app does not include it yet: build it from the project's source, where `task mcp:install` builds it and puts it on your path. Then tell your agent about it once; for Claude Code that is one command:

```
claude mcp add smidja -- workbench-mcp
```

Start the workbench, then ask the agent something about your game. It finds the running desktop app by itself and looks again on every call, so you can close and reopen the app while the agent waits.

A workbench started from the project's source with `task run` is found too. One served to your browser (`task run:dev`, or `uv run asset-workbench`) is not. Give the program its address and your game instead: `workbench-mcp --url http://127.0.0.1:31288 --game <id>`. Settings › **about the app** shows the address, and the id is the part after `/games/` in the address of the game's page.

## What you can ask for

Ask in your own words; the agent picks the tools. A few things it does well:

**Gather a board.** "Put the fox pictures from last week on a new board, grouped by outfit, with a note on each." It adds pictures, notes, swatches and drawings, groups them and draws relations between them.

**Keep the cast.** "Make a character for the lantern keeper, give her the lantern blade, and tie her to the fox as her mentor." It reads the characters back to check what it did.

**Tag what you have.** "Tag every kept picture of the fox in the kpop outfit with stage." It can look at a picture first when the name does not say enough.

**Make something again.** "Make that dance clip again with a new seed, and once more with her waving at the end." It puts the renders on the render line and can tell you when they are done.

**Edit a picture.** "Take the crown off her in this still." It sends the picture through your edit pipeline with that instruction.

**Run a recipe.** "Turn this clip into a sprite sheet." It runs the [recipe](app-recipes.md) on the clip and follows the run to its end.

## Which game it works on

With one game open, the agent works on that one. It stays with the game it began on, even when you open another window or switch to another game while it works, so nothing it makes for one game ends up in another.

To have it work on another game, say so: "Now do the same in Owl Valley." It can list your games, which of them are open, and which one it is on, so you can also just ask: "Which game are you working on?" The game you name needs no open window, though without one you will not see the work happen.

With two or more games open when it starts, it cannot tell which you mean. Name the game in what you ask, or it will ask you.

## Watching it work

What the agent adds to a board is ringed for a moment, and **undo** takes back one thing it did at a time. Its renders and edits wait on the render line with yours, and a recipe run shows in the recipes place; both are listed on the [jobs page](app-shell.md#jobs). Renders and runs take minutes: the agent starts them and checks on them, so you can go on working, or ask it how far they are.

What it writes into the catalog, a character, a tie, an item or a tag, goes in at once, as when you do it yourself in the catalog; the board's undo does not take it back.

The [log](app-log.md#sessions) keeps each agent's work as a session of its own, with every call it made.

## Choosing what it may do

The agent is offered every tool unless you name the groups you want. Fewer tools means less for it to read before it starts.

| Group     | What it lets the agent do                                                               |
| --------- | --------------------------------------------------------------------------------------- |
| `board`   | Read your boards and add pictures, notes, swatches, drawings, groups and relations      |
| `catalog` | Make characters and variations, tie them, give them items, and export the game's sheets |
| `tags`    | Tag characters and pictures, find what carries a tag, tidy the tag list                 |
| `recipes` | List your recipes, run one, follow its runs                                             |
| `renders` | Make a render again with a new prompt or seed, edit a picture, follow the render line   |
| `sprites` | Turn a clip into a clean, steady sprite sheet and give it to a character                |
| `voices`  | Give characters voices, write their lines and record them, while sound is on            |
| `library` | Find, keep, edit and bring in pictures, and save prompts and palettes                   |
| `files`   | Cut out, size, pack and animate images in any folder, with no game open                 |

Name them with `--tools`, separated by commas: `workbench-mcp --tools board,tags` lets the agent arrange boards and tag, and nothing else. Each group brings the lists its tools need, so a group works on its own. Finding out which games you have and choosing one is always there, whatever you name. [Its tools](app-agent-tools.md) lists every tool by group, in plain words.

## What it leaves to you

Some things only the app does, because they cannot be taken back or they need you to look: removing boards, characters or assets, your settings and keys, and the frame editor's hand work: painting, erasing, moving one frame. The agent can tell you what to do there, but it will not do it.

It can export into your game's folder: it first says what would be written, and writes when you tell it to. It can also take a frame set through the steps that need no hand: pick, cut out, clean, one size, a sheet.

## When it cannot reach the app

If the agent says it cannot find the workbench, check that the app is open. A workbench served to your browser needs `--url` and `--game`, as [Setting it up](#setting-it-up) says.

If it says *no game is open in a Smidja Studio window*, open one, or tell the agent which game you mean.

If it says that its game has gone, the game was taken off your list or its folder was moved. Open the game in the app again, or name another.

To keep an agent on one game for good, start the program with that game's id: `workbench-mcp --game <id>`. It then refuses to choose another. The agent can tell you the ids when you ask for your games.
