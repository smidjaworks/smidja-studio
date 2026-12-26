# From a terminal

Some work is easier to write down once than to click through ten times: the same prompt in six colours, a folder of pictures brought in and tagged, a look at the render line without leaving the terminal you are in. For that there is `smidjactl`, a small program that works in the running app from the command line.

It can do what [an agent](app-agents.md) can: every tool an agent is offered is a command. So what you start here shows in the app as it happens, renders wait on the same line as yours, and it all lands in the game whose window you have open.

## Setting it up

The desktop app does not include the program yet. Build it from the project's source, where `task ctl:install` builds it and puts it on your path. Then open the app, open a game, and ask for its boards:

```
smidjactl list-boards
```

It finds the running desktop app by itself. If you have two or more games open, it cannot tell which one you mean, so it refuses and names each with its id. Say which one before the command:

```
smidjactl --game <id> list-boards
```

A workbench served to your browser (`task run:dev`, or `uv run asset-workbench`) is not found by itself. Give its address too: `smidjactl --url http://127.0.0.1:31288 --game <id> list-boards`. Settings › **about the app** shows the address, and the id is the part after `/games/` in the address of the game's page.

## Finding a command

You need not remember any of them. `smidjactl tools` lists every command by what it is about, with a few words on each, and `smidjactl tools --group renders` only those of one group. Then ask the one you want what it takes:

```
smidjactl generate --help
```

Both work with the app closed. [Its tools](app-agent-tools.md) has the same list to read through; a tool named `list_renders` there is typed `list-renders` here, though the underscore works too.

## Rendering, and waiting for it

This renders four pictures from one prompt, each with the next seed (the number a render starts from; the same seed gives the same picture):

```
smidjactl generate --prompt "a red fox, side view" --count 4 --wait
```

Without `--wait` the command answers at once with the job's id, and the render goes on in the app. With it, the command says where the job is, ends when the job does, and names what it made. Press ctrl+c to stop waiting; the render goes on, and `smidjactl list-renders` says how far it is. To stop the render itself, use `stop-render`.

Waiting ends early when only you can go on: the render line is paused, or a recipe run waits for you to choose something. The command says which, and the job stays where it is.

The id of a render is what the other commands take. Look at one by saving it to a file, and keep the ones you like:

```
smidjactl view-picture --render-id <id> --out fox.png
smidjactl keep-pictures --render-ids <id> --render-ids <id>
```

`view-picture` is for a look: it saves a picture at most 1024 pixels on its long side, or up to 2048 with `--size 2048`. Kept pictures are in [assets](app-assets.md) as always, at their full size.

To have the file itself, exactly as it was rendered, ask the app for it. This works for clips and sounds too:

```
smidjactl api generate/image/<id> --out fox.png
smidjactl api generate/image/<id> --out dance.mp4
```

## A batch

Put the commands in a script and you have a batch. This one, for PowerShell, renders a fox in three coats and saves a look at each picture beside the script:

```powershell
foreach ($coat in "red", "teal", "mustard") {
  $job = smidjactl generate --prompt "a fox in a $coat coat, side view" --count 2 --wait --json | ConvertFrom-Json
  $number = 1
  foreach ($made in $job.made) {
    smidjactl view-picture --render-id $made.render_id --out "$coat-$number.png"
    $number++
  }
}
```

And the same for a Linux or Git Bash shell, where `jq`, a small program you install once, reads the answer:

```sh
for coat in red teal mustard; do
  number=1
  smidjactl generate --prompt "a fox in a $coat coat, side view" --count 2 --wait --json |
    jq -r '.made[].render_id' |
    while read -r id; do
      smidjactl view-picture --render-id "$id" --out "$coat-$number.png"
      number=$((number + 1))
    done
done
```

`--json` is what makes this work: the answer comes as data for the script to read. The answer is all that goes to the output; notes and errors go to the error stream, so they never mix with it. `--quiet` leaves the notes out.

A script can tell how a command ended by its exit code: **0** when it did what you asked, **1** when the app refused or something failed, **2** when the command was typed wrongly and nothing was sent, and **130** when you stopped it with ctrl+c.

## Writing the values

- **Text with spaces goes in quotes**, as the prompt above. A command that says a word *belongs to no flag* usually misses them.
- **A list takes its flag once for each value**: `--tags fox --tags stage`. Numbers may also stand together: `--indices 0,4,8`.
- **A file or folder** may be named from the folder you are in: `smidjactl import-files --files fox.png --tags fox`.
- **Something with parts of its own**, such as the strokes of a drawing or a recipe's settings, is written as JSON. Put it in a file and name the file after an `@`, all in quotes: `--strokes "@strokes.json"`. A `-` reads it from what is piped in.

## What asks for a yes

A command that takes something away or writes over what is there does nothing until you add `--yes`: taking things off a board, stopping a render, merging tags, changing a picture. `export-game` needs it only with `--write`; without `--write` it just says what it would do. Saving a picture over a file that is there already needs `--yes` as well.

The commands that work on plain files, those that begin with `files-`, write over nothing unless you add `--force`.

Some things have no command, and are done only in the app: removing boards, characters or assets, your settings and keys, and the work by hand in the frame editor.

## Reading everything else

`smidjactl api` followed by an address inside the app writes what the app answers there. It only reads, so nothing can go wrong with it. `smidjactl api renders` is the render line as the app itself reads it, with more detail than `list-renders` gives. It is meant for a script that needs something no command tells; what these addresses answer may change from one version of the app to the next.

## Seeing what it did

The [log](app-log.md#sessions) keeps the commands you ran as a session named *smidjactl*, with everything each one was given. Commands belong to one session until half an hour passes without any.

## When something is off

- **It says the workbench is not running.** Open the app. A workbench served to your browser needs `--url` and `--game`, as [Setting it up](#setting-it-up) says.
- **It says no game is open in a window.** Open one, or name it with `--game`.
- **It says the render line is paused.** Open the [jobs page](app-shell.md#jobs), see why, and resume it.
- **Accents come out wrong in a script of Windows PowerShell.** Put `[Console]::OutputEncoding = [Text.Encoding]::UTF8` at its top.
