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

`smidjactl games` lists all your games with their ids, which ones are open, and which one a command goes to. A game needs no open window to be named.

A workbench served to your browser (`task run:dev`, or `uv run asset-workbench`) is not found by itself. Give its address too: `smidjactl --url http://127.0.0.1:31288 --game <id> list-boards`. Settings › **about the app** shows the address, and the id is the part after `/games/` in the address of the game's page. Or copy that page's whole address from the browser and give it to `--url`, in quotes: it names the game too.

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

Without `--wait` the command answers at once with the job's id, and the render goes on in the app. With it, the command says where the job is, ends when the job does, and names what it made. If some of the pictures failed, it says how many and why, and `retry-render` makes just those again. Press ctrl+c to stop waiting; the render goes on, and `smidjactl list-renders` says how far it is. To stop the render itself, use `stop-render`.

Waiting ends early when only you can go on: the render line is paused, or a recipe run waits for you to choose something. The command says which, and the job stays where it is. A line you pause while your picture is being made finishes that picture first.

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

Put the commands in a script and you have a batch. This one, for PowerShell, renders a fox in three coats and saves a look at each picture in the folder you run it from:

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

A script can tell how a command ended by its exit code: **0** when it did what you asked, **1** when the app refused or something failed, even a part of it (one file of ten that could not be brought in, one picture of four that failed), **2** when the command was typed wrongly and nothing was sent, and **130** when you stopped it with ctrl+c.

Stopping a `files-…` command with ctrl+c stops the work as well, and what it had written by then stays. Anything else you asked for may still be finished in the app, so look before you ask again.

## Cutting a list of pictures

A game needs dozens of small pictures: a counter, a stool, the people of an inn. You render each on a plain, strong colour, and then every one goes through the same work: the background out, what is left of it in the gaps, its drawn shadow, the empty room round it, and down to the size the game wants. Write that work down once, in a file, and one command does it for all of them:

```
smidjactl files-cut-list inn.json
```

The file is a list of the pieces, with what they share at the top:

```json
{
  "pictures": "pictures",
  "output": "art/inn",
  "trim": true,
  "cut": { "tolerance": 60 },
  "pieces": [
    { "name": "counter", "picture": "80ad936c.png", "size": "304x208" },
    { "name": "people/guest", "picture": "02165873.png", "size": "x125" },
    { "name": "sacks", "size": 151, "shadows": ["#017401"], "note": "green sacks: mind the tolerance" },
    { "name": "night", "size": "1216x832", "cut": false, "trim": false }
  ]
}
```

`pictures` is the folder the pictures are in and `output` the one the pieces go into, both seen from where the file lies. Each piece is saved under its `name`; a name may hold a folder, as `people/guest` does. `picture` is its file, and may be left out when that is simply the name with `.png`.

Anything you can say of a piece you can say at the top instead, for all of them, and a piece then names only what is different about it. These are the things there are to say:

| Setting      | What it does                                                                                                                       |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| `cut`        | How the background goes. `false` cuts nothing: a whole picture is only brought to its size                                         |
| `inside`     | Takes out what is left of the background in gaps the piece closes in, up to `leftover_size` pixels at once. `false` skips this     |
| `edge`       | The same for background left along the cut                                                                                         |
| `shadows`    | Drawn shadows to take out, each by its colour: `["#017401"]`, or `[{"color": "#480c60", "tolerance": 22}]` to be stricter          |
| `speck_size` | Loose bits of up to this many pixels go. Left out, everything apart from the piece goes, so say `60` for one made of several parts |
| `trim`       | Cuts the picture to the piece                                                                                                      |
| `inset`      | Then takes this many pixels off every side, or off each: `[left, top, right, bottom]`                                              |
| `size`       | A width (`151`) or a height (`"x125"`), and the other side follows. `"230x26"` names both, and stretches the piece to them         |
| `resample`   | `nearest` keeps pixels square and is what you get; `smooth` blends them                                                            |
| `note`       | Your own words. Nothing reads them                                                                                                 |

`cut` has settings of its own. `tolerance` is how far a colour may be from the background and still go, 60 unless you say otherwise. The background's colour is read near the top and the bottom of the picture; name it yourself with `color`, or say `"sample_from": "top"` for a hill or a road that stands on the lower edge, where only the sky is background. `method` is `halo` unless you say `pixel` or `smooth`; those three, `halo_width` and `halo_tolerance` are the ones [the background remover](tool-background-remover.md#pixel-art-and-other-methods) has.

Background is taken wherever its colour is, in the middle of the piece too. When a patch of that colour belongs to the piece, a green gem on green for one, say both `"cut": {"everywhere": false}` and `"inside": false`. Either of them alone still takes the gem.

The pictures and the folder for the pieces have to be on your own computer, a network drive with a letter included. A list that names another computer, `//server/art`, is refused before anything is cut, since a list somebody gave you should not make your computer sign in elsewhere.

As it works it says a line for each piece when that one is done, with its size and the colour it took out. One that cannot be made does not stop the others: its line says why, it is named again at the end, and the command ends with the exit code 1.

A cut can also go wrong and still make a picture. When something speaks for that, the line says what: hardly anything was cut, hardly anything is left, much of the edge is there still, or a good part of the piece went as loose bits. Those pieces are named at the end as *worth a look*, so begin with them when you check.

When you have changed one line, cut only that piece again, and look at every step it went through if it comes out wrong:

```
smidjactl files-cut-list inn.json --only sacks --keep-steps steps
```

`steps/sacks/` then has a picture for each step, numbered in order, so you see which one ate the sack's corner. `--dry-run` does the work and says what would come of it, and writes nothing. A piece that is there already is only written over when you add `--force`, or for good when the file says `"overwrite": true` at the top.

An [agent](app-agents.md) can write such a list for you and run it.

## Tilesets for Tiled

[Tiled](https://www.mapeditor.org/) is a free editor for laying out levels. It needs to know what there is to lay: the ground tiles, the chests and wolves and doors, and what can be said of each. Keep that in a file beside your levels, and one command writes it all for Tiled:

```
smidjactl files-tiled-set levels/tiled_set.json
```

What goes into the file, and what Tiled gets from it, is on the page of [sprite-packer](tool-sprite-packer.md#tilesets-for-tiled), the tool that does the work. When you have changed the list, or drawn a new ground, run it again with `--force`, which writes over this command's own files and no others. The levels you have already laid out keep pointing at the right tiles, and the command says which tiles are new and which are gone. What you set in Tiled stays where the list says nothing of it; where the list says something else it wins, and the command names what it replaced. `--dry-run` only says it.

As with a list of pictures, a list that names another computer is refused.

## Writing the values

- **Text with spaces goes in quotes**, as the prompt above. A command that says a word *belongs to no flag* usually misses them.
- **A list takes its flag once for each value**: `--tags fox --tags stage`. Numbers may also stand together: `--indices 0,4,8`. An empty value gives an empty list, so `tag` with `--set ""` takes every tag off.
- **A file or folder** may be named from the folder you are in: `smidjactl import-files --files fox.png --tags fox`. The commands that begin with `files-` take what they work on without a flag, right after the command.
- **Something with parts of its own**, such as the strokes of a drawing or a recipe's settings, is written as JSON. Put it in a file and name the file after an `@`, all in quotes: `--strokes "@strokes.json"`. A `-` reads it from what is piped in.

## What asks for a yes

A command that takes something away or writes over what is there does nothing until you add `--yes`: taking things off a board, stopping a render, merging tags, changing a picture. `export-game` needs it only with `--write`; without `--write` it just says what it would do. Saving a picture over a file that is there already needs `--yes` as well.

The commands that work on plain files, those that begin with `files-`, write over nothing unless you add `--force` (or, for a list of pictures, the list says so). With `--force`, a command that writes a folder of frames also takes out the ones it wrote there last time. Your own files in the folder stay. If you stop such a command halfway, what it had written stays too, and `--force` does not clear it: delete it by hand.

Some things have no command, and are done only in the app: removing boards, characters or assets, your settings and keys, and the work by hand in the frame editor.

## Reading everything else

`smidjactl api` followed by an address inside the app writes what the app answers there. It only reads, so nothing can go wrong with it. `smidjactl api renders` is the render line as the app itself reads it, with more detail than `list-renders` gives. It is meant for a script that needs something no command tells; what these addresses answer may change from one version of the app to the next.

## Seeing what it did

The [log](app-log.md#sessions) keeps the commands you ran as a session named *smidjactl*, with everything each one was given. Commands in one game belong to one session until half an hour passes without any.

## When something is off

- **It says the workbench is not running.** Open the app. A workbench served to your browser needs `--url` and `--game`, as [Setting it up](#setting-it-up) says.
- **It says no game is open in a window.** Open one, or name it with `--game`; `smidjactl games` lists the ids.
- **It says the render line is paused.** Open the [jobs page](app-shell.md#jobs), see why, and resume it.
- **Accents come out wrong in a script of Windows PowerShell.** Put `[Console]::OutputEncoding = [Text.Encoding]::UTF8` at its top.
