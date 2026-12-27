"""The command-line tools for an agent only: the ``files`` group of workbench-api's ``tools.yaml``
(docs/spec/agent-tools.md), on files and folders of this computer, touching no game.

Each call runs the tool's own command (``python -m sprite_packer …``) as a process of the app's
Python, so what it does, checks and refuses is the command line's: there is no second set of rules
here. An argument is the flag of its name (``max_frames`` is ``--max-frames``), or for the few of
``POSITIONAL`` a word after the input; a test holds every argument to one the command has. A command that refuses is ``agent.command_refused`` with what
it said, one that runs too long is stopped (``agent.command_slow``), and so is one nobody waits for
any more (``agent.command_left``, kept in the caller's session). ``files_tiled_set`` has words of its
own for both: what it left behind is never to be deleted.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import cast

from sprite_workbench.web.errors import Invalid
from workbench_agent import JsonObject

from .... import platforms
from ....agent_tools import Answer, Caller
from ....web.leaving import Leaving
from .workbench import LEAVING

# Each tool's command as it is typed in a terminal, and the module that is it.
COMMANDS = {
    "files_extract_frames": ("extract-frames", "frame_extractor"),
    "files_pick_frames": ("pick-frames", "frame_picker"),
    "files_sequence_frames": ("sequence-frames", "frame_sequencer"),
    "files_remove_background": ("remove-background", "background_remover"),
    "files_clean_sprites": ("clean-sprites", "sprite_cleaner"),
    "files_place_frames": ("place-frames", "frame_placer"),
    "files_size_frames": ("size-frames", "frame_sizer"),
    "files_warp_frames": ("warp-frames", "frame_warper"),
    "files_pack_sprites": ("pack-sprites", "sprite_packer"),
    "files_build_animation": ("build-animation", "animation_builder"),
    "files_colour_groups": ("recolour-sprites", "sprite_packer.recolour_cli"),
    "files_recolour_sprites": ("recolour-sprites", "sprite_packer.recolour_cli"),
    "files_contact_sheet": ("contact-sheet", "contact_sheet"),
    "files_cut_list": ("cut-list", "sprite_workbench.cut_list_cli"),
    "files_tiled_set": ("tiled-set", "sprite_packer.tiled_set_cli"),
    "files_extract_palette": ("extract-palette", "palette_extractor"),
}
# Whose files hold ids that other files point at: never to be deleted, and a second run mends them.
KEEPS_IDS = frozenset(("files_tiled_set",))
# What a command takes as a word of its own after the input, not as a flag.
POSITIONAL = {"files_remove_background": ("color",)}
# How long a command may run; workbench-mcp waits a little longer for the answer.
MOST_MINUTES = 10
# A list of pictures begins no further piece after this long and names the ones left, so the caller
# asks again for those instead of losing the call.
LIST_MINUTES = 7
# A folder's command says a line per image: past this many lines the middle is left out.
MOST_LINES = 60


def flags_of(args: JsonObject, folder: Path) -> list[str]:
    """``args`` as the command line takes them, ``input`` aside. A value goes in its flag's own
    word (``--name=value``), so one that starts with a dash is never read as a flag. A list of
    words repeats the flag, one of numbers is joined by commas, and an object goes as a JSON file
    written into ``folder``."""
    said: list[str] = []
    for name, value in args.items():
        flag = "--" + name.replace("_", "-")
        if name == "input" or value is False or value is None:
            continue
        if value is True or (name == "pixel_snap" and value == 0):
            said.append(flag)  # --pixel-snap with no number finds the size itself
        elif isinstance(value, dict):
            file = folder / f"{name}.json"
            file.write_text(json.dumps(value), encoding="utf-8")
            said.append(f"{flag}={file}")
        elif isinstance(value, list) and value and isinstance(value[0], int):
            said.append(f"{flag}={','.join(str(one) for one in value)}")
        elif isinstance(value, list):
            said += [f"{flag}={one}" for one in value]
        else:
            said.append(f"{flag}={value}")
    return said


def _has_left(caller: Caller) -> Callable[[], bool]:
    """Whether the one who called still waits, for a command to ask as it runs."""
    leaving = cast("Leaving | None", caller.parts.get(LEAVING))
    return leaving.left if leaving is not None else platforms.waited_for


def _run(
    name: str,
    args: JsonObject,
    caller: Caller,
    extra: Sequence[str] = (),
    *,
    part_done: bool = False,
) -> tuple[str, str, str]:
    """Run ``name``'s command: the line as typed, what it printed and what it said beside. One
    that failed is refused, unless ``part_done`` and it printed what it did all the same."""
    command, module = COMMANDS[name]
    after = [word for word in POSITIONAL.get(name, ()) if args.get(word)]
    flags = {key: value for key, value in args.items() if key not in after}
    with tempfile.TemporaryDirectory(prefix="smidja-files-") as made:
        folder = Path(made)
        words = [
            str(args["input"]),
            *(str(args[word]) for word in after),
            *flags_of(flags, folder),
            *extra,
        ]
        try:
            done = platforms.current().processes.run_unseen(
                [sys.executable, "-m", module, *words],
                cwd=folder,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                timeout=MOST_MINUTES * 60,
                left=_has_left(caller),
            )
        except platforms.Stopped:
            raise _left(name) from None
        except subprocess.TimeoutExpired:
            raise _slow(name) from None
    if done.returncode != 0 and not (part_done and done.stdout.strip()):
        why = shortened(done.stderr).removeprefix("error: ") or f"it ended with {done.returncode}"
        raise Invalid("agent.command_refused", "{tool}: {why}", tool=name, why=why)
    return subprocess.list2cmdline([command, *words]), done.stdout, done.stderr


def _left(name: str) -> Invalid:
    if name in KEEPS_IDS:
        return Invalid(
            "agent.command_left_ids",
            "{tool} was stopped, as nobody waits for it any more; delete none of its files, maps "
            "need the ids in them: run it again with force",
            tool=name,
        )
    return Invalid(
        "agent.command_left",
        "{tool} was stopped, as nobody waits for it any more; what it had written stays, "
        "and force does not take it out: delete it by hand",
        tool=name,
    )


def _slow(name: str) -> Invalid:
    if name in KEEPS_IDS:
        return Invalid(
            "agent.command_slow_ids",
            "{tool} did not finish in {minutes} minutes and was stopped; delete none of its files, "
            "maps need the ids in them: run it again with force",
            tool=name,
            minutes=MOST_MINUTES,
        )
    return Invalid(
        "agent.command_slow",
        "{tool} did not finish in {minutes} minutes and was stopped; what it had written "
        "stays, and force does not take it out: delete it by hand, then give it fewer frames",
        tool=name,
        minutes=MOST_MINUTES,
    )


def shortened(said: str) -> str:
    """What a command said, the middle left out when it says a line for each of many images."""
    lines = said.strip().splitlines()
    if len(lines) <= MOST_LINES:
        return "\n".join(lines)
    head, tail = lines[: MOST_LINES // 3], lines[-(MOST_LINES * 2 // 3) :]
    return "\n".join([*head, f"… {len(lines) - len(head) - len(tail)} more lines …", *tail])


def _command(name: str) -> Callable[[JsonObject, Caller], Answer]:
    """The handler of the tool ``name``: its command run, answered with what it said."""

    def run(args: JsonObject, caller: Caller) -> Answer:
        line, printed, beside = _run(name, args, caller)
        said = shortened("\n".join(part.strip() for part in (printed, beside) if part.strip()))
        written = "output" in args and not args.get("dry_run")
        done: JsonObject = {"command": line, "written": written, "said": said}
        if written:
            done["output"] = str(args["output"])
        return Answer(done, text=said or "done")

    return run


def files_colour_groups(args: JsonObject, caller: Caller) -> Answer:
    line, printed, beside = _run("files_colour_groups", args, caller, ["--groups"])
    table = cast("JsonObject", json.loads(printed))
    said = shortened(beside)
    return Answer({"command": line, "said": said, "table": table}, text=f"{said}\n{printed}")


def files_cut_list(args: JsonObject, caller: Caller) -> Answer:
    """A list with a piece that failed is answered, not refused: the others are cut."""
    # What the list names is held to what the tool's own arguments are (FilesPath): a list can come
    # from anyone, and a path on another computer would send this one's sign-in there.
    flags = ["--json", f"--minutes={LIST_MINUTES}", "--this-computer"]
    line, printed, beside = _run("files_cut_list", args, caller, flags, part_done=True)
    made = cast("JsonObject", json.loads(printed))
    said = shortened(beside)
    done: JsonObject = {
        "command": line,
        "written": bool(made["written"]),
        "output": made["output"],
        "said": said,
        **{key: made[key] for key in ("pieces", "refused", "noted", "left")},
    }
    return Answer(done, text=said)


def files_tiled_set(args: JsonObject, caller: Caller) -> Answer:
    """What a list for Tiled made; a list naming another computer is refused, as in a list of
    pictures."""
    flags = ["--json", "--this-computer"]
    line, printed, beside = _run("files_tiled_set", args, caller, flags)
    made = cast("JsonObject", json.loads(printed))
    said = shortened(beside)
    done: JsonObject = {
        "command": line,
        "written": bool(made["written"]) and not args.get("dry_run"),
        "said": said,
        "files": made["written"],
        **{key: made[key] for key in ("output", "tilesets", "project", "project_replaced")},
    }
    return Answer(done, text=said)


HANDLERS: dict[str, Callable[[JsonObject, Caller], Answer]] = {
    **{name: _command(name) for name in COMMANDS},
    "files_colour_groups": files_colour_groups,
    "files_cut_list": files_cut_list,
    "files_tiled_set": files_tiled_set,
}
