# CLI rules and conventions

How every command line tool's `cli.py` is built. `frame-extractor` is the
reference implementation — the smallest complete example of the shape — and
`asset-workbench` is the same shape for a tool that serves. When a tool
outgrows that shape, it splits along the rules below; `animation-builder` is
the reference for the split form. When this document is vaguer than the code,
the code wins; extend this file rather than diverge from it.

The conventions the whole chain shares — exit codes, flag spellings, the
manifest every writer leaves — live in [`CONTRIBUTING.md`](../../CONTRIBUTING.md).
This file is about the one module every tool has: how `cli.py` is arranged so
that a parser with thirty flags and a `main` with five jobs still reads.

## The contract a CLI keeps

None of this is up for refactoring; it is what the tests assert on and the
examples quote:

- `main(argv: list[str] | None = None) -> int`, exit `2` for bad usage, a bad
  path, or refusing to overwrite, `1` when the library raised, `0` on success.
- Errors print as `error: {message}` on stderr. No logging module, no rich.
- `build_parser()` is separate from `main`, uses
  `argparse.RawDescriptionHelpFormatter`, and carries an `epilog` of lowercase
  prose sections ending in `examples`.
- The library does the work; `cli.py` parses, calls, and reports. A CLI that
  grows logic of its own has a missing library function, not a missing helper.
- **The byte-identical rule.** `--help` output, stderr messages, and exit
  codes are the public interface. A refactor inside `cli.py` changes none of
  them; only a deliberate behaviour change does, and that one reruns
  `examples/` and pastes what the commands now print.

## The shape of a `cli.py`

One module, in this order, so the reader meets the tool's story top down —
what it takes, what it does, what it says — before any of the plumbing:

```
docstring, imports
module constants         the thresholds and intervals, each with its why-comment
_EPILOG                  the help epilog, verbatim
UsageError               the one error vocabulary for bad usage
build_parser             the outline: construction plus one line per concern
_add_*_arguments         one helper per concern, in help order
parse_*                  compound-value parsers the tool owns (cell, colour, size)
_make_progress           the throttled one-line reporter
main                     five moves: parse, check, aim, run, report
_validate / _prepare     the checks, raising UsageError
_require_*, _refuse_*    the shared shapes of those checks
_summarize, _advise      reporting
if __name__ == "__main__"
```

`animation-builder`'s `cli.py` is this list with nothing missing and nothing
extra. A tool that can be read that way needs no more helpers than it has.

## Epilogs are data

The epilog is a slab of prose, not code. It lives in a module constant:

```python
_EPILOG = """\
timing
  Every frame lasts 1000/--fps milliseconds unless told otherwise. ...
"""
```

and `build_parser` takes `epilog=_EPILOG`. A thirty-line string in the middle
of the parser pushes the flags past the fold; as a constant it reads as the
documentation it is, next to the other constants.

## `build_parser` is an outline

The parser is built by one helper per concern, called in the order the help
prints them, so `build_parser` reads as the tool's table of contents:

```python
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build-animation",
        description="Build a GIF, APNG or animated WebP from a folder of frames.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_output_arguments(parser)
    _add_timing_arguments(parser)
    _add_size_arguments(parser)
    _add_encoding_arguments(parser)
    _add_shared_flags(parser)
    return parser
```

The rules that keep the split honest:

- **Concerns come from the tool's own epilog.** Its prose sections — timing,
  layout, grouping, keying, video-only — name the helpers. A helper exists
  per concern, not per flag; a one-flag concern is still a concern if the
  epilog says so.
- **Help order never changes.** The helpers are called in whatever order
  reproduces today's `--help` exactly, and each adds its arguments in today's
  order within it. Where the current order interleaves concerns, the helper
  boundaries follow the order, not the ideal grouping.
- **`_add_shared_flags` is last.** It holds the contiguous run of standard
  flags at the end of the help — always `--dry-run`, `--force` and
  `-q/--quiet`, plus `-o/--output`, `--recursive` or `--sort` when the tool
  has them in that run — in the shared spellings, so the same block reads
  identically across tools. `-o` sits in `_add_input_arguments` instead when
  the tool pairs it with the input (what comes in, what goes out).
- Mutually exclusive groups (`--fps`/`--duration`/`--durations`) are built
  inside the concern they belong to; they are one concern, not three.
- A helper takes the parser and returns nothing. It adds arguments; that is
  all any of them does.

## `UsageError`: bad usage raises, `main` answers once

Bad usage is reported by raising, not by printing and returning from five
places. One exception, one handler:

```python
class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""
```

It subclasses `ValueError` so the compound parsers (`parse_color`,
`parse_size`, ...) and the flag checks meet a single `except` in `main` —
`comfy-batch`'s old `ValueError` idiom, made deliberate.

- **`_validate(args) -> None`** holds the flag checks in declaration order,
  first failure wins, each raising with the message the tool already printed:
  ```python
  def _validate(args: argparse.Namespace) -> None:
      _require_directory(args.input, "folder")
      if args.loop < 0:
          raise UsageError("--loop must be >= 0")
      if not 2 <= args.colors <= 256:
          raise UsageError("--colors must be between 2 and 256")
  ```
- **`_prepare(args) -> ...`** is `_validate` where the same step must also
  derive call parameters. `frame-picker`'s bare `-t` turning `--unique` on is
  the case: derivation and range checks have to happen together, so
  `_prepare` both checks and returns the resolved values. It raises
  `UsageError` and nothing else.
- **The check order is part of the output.** Which complaint comes first for
  a command with two mistakes is asserted on by nobody and relied on by
  everybody; keep the order the tool had.
- The OS gets to keep its own exceptions: a bad `@file` read reports the
  `OSError` it raises, not a reworded `UsageError`.

## The shared shapes of a check

Every tool checks a path and refuses an overwrite; the shapes are copied from
tool to tool (see *helpers that are copied*, below) with the same names, so a
reader recognises them on sight:

```python
def _require_directory(path: Path, what: str = "directory") -> None:
    if not path.is_dir():
        raise UsageError(f"no such {what}: {path}")


def _refuse_existing(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.exists():
        raise UsageError(f"{output} already exists; pass --force to overwrite it")
```

`_require_directory(path, "folder")` and `_require_file(path, "workflow file")`
cover the phrasings the tools use. The other refusal is
`_refuse_dirty_dir(output, dry_run=..., force=...)` for the folder tools that
only refuse a non-empty destination (minus `dry_run` where the tool has no
such flag): "{output} is not empty; pass --force to replace what the last run left there".

### What a folder command replaces, deletes and leaves

One rule for every tool that writes a folder of frames (extract-frames, pick-frames,
sequence-frames, remove-background, clean-sprites, place-frames, size-frames, warp-frames,
recolour-sprites):

- **What is read is never replaced or deleted**, `--force` or not. An output that is the folder read,
  one inside it when its subfolders are read too, and any file that would land on one of those read
  are refused before `--force` is looked at, with `--dry-run` too: "the frames cannot be written into
  the folder they are read from". Reading a folder that lies inside the output is no such case: it
  works, and then nothing of an earlier run is taken out.
- **`--force` replaces what the tool's own last run left**, or a shorter run would leave the longer
  one's frames between its own and the next step would take them. It takes out only the files its own
  `manifest.json` there lists and this run did not write, never a JSON file nor one outside the
  folder (a manifest is a file anyone can edit), and only after the new files are written, so a run
  that fails has deleted nothing. The summary says how many went, `--dry-run` how many would: two
  clips sent to one folder are the mistake it shows.
- **Another tool's `manifest.json` is never written over.** The command refuses the folder, `--force`
  or not, as it does one whose manifest cannot be read: it may hold the only prompts and seeds of a
  batch.
- **Pictures no manifest names stay, and a note counts them.** A run that was stopped wrote no
  manifest, so `--force` does not clear what it left; that is deleted by hand.

The code is `earlier.py`, copied into each; the copies differ only in the two keys that tell the
tool's own manifest. In the library taking out is `replace=True` (background-remover's `cut_out` has
`force`; `sequence_folder` always does it), and `on_replaced` is told the count. The refusal of what
is read holds in the library too; that of another tool's manifest is the command's.

A command that writes one picture (pack-sprites, contact-sheet, build-animation, and clean-sprites or
remove-background given one) refuses an output that is a picture it reads the same way: a sheet
written into the folder it is made from is one of its frames the next time.

batch-comfy deletes no render, since each cost time to make: it says how many files of an earlier run
are still in the folder.

`tiled-set` writes a fixed handful of named files and no manifest, so it takes nothing out. Its
`--force` writes over its own files only: a tileset that holds the ids it gave (`tile_ids`), and the
strip such a tileset names. Any other file in the way is refused with `--force` too, and so is a
tileset or a project that cannot be read, since maps hold on to the ids in it. All files are made
ready before the first is put in place (`atomic.write_together`).

A command that writes a second file beside its output refuses that one too, with the same words.
Checks that appear once — one range, one combination — stay inline in `_validate` as a plain
`raise UsageError(...)`; a helper earns a name by being used twice or being the same shape across
tools.

## `main` reads as five moves

```python
def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:  # check
        _validate(args)
        background = parse_color(args.background)
        output = _resolve_output(args)  # aim
        _refuse_existing(output, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:  # run
        manifest = write_animation(...)
    except ValueError as exc:
        print(f"\rerror: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - surface any build failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:  # report
        _summarize(manifest, output, dry_run=args.dry_run)
    return 0
```

- **Parse, check, aim, run, report.** Each move is a line or a helper call.
  If a fifth of `main` is argument plumbing, the plumbing moves into a
  helper; if a helper would exist only to shorten `main`, it doesn't.
- The aim move is the output default plus the refusal. One line and a
  `_refuse_*` call stays in `main`; a prelude that must run before anything
  opens is the helper case.
- The run move keeps its own `try`: `ValueError` from the library is still a
  `2` where the tool already said so, everything else a `1`, both printed
  with the `\r` that clears the progress line where there was one.
- asset-workbench's `main` ends by serving; the five moves still hold, with
  *run* being the server, last.

## Reporting: `_summarize` and `_advise`

The summary says what happened, on stderr, in the tool's own words; the
advisory `note:` hints fire when a result looks wrong and name the exact
command that would fix it. Both stay as they are — refactoring arrangement,
never wording. A command that reports for several stages keeps one function that
takes the stage (asset-workbench's `_report(stage, saved, library)`), so a
new stage needs no new branch.

## Helpers that are copied, never shared

`images.py` is duplicated across tools on purpose, and so are these: the
projects stand alone and no common package is wanted. What the copying costs
is paid back by keeping the copies the same *shape* — the same name, the same
signature, the same why-comments — so a reader moving between tools finds
`_make_progress` where they left it. The copied set:

| helper                                   | shape                                                          |
| ---------------------------------------- | -------------------------------------------------------------- |
| `_make_progress`                         | throttled one-line reporter, `None` when quiet or not a tty    |
| `parse_color`                            | `none`/`#rrggbb[aa]`/name/`r,g,b[,a]` to RGBA, `None` for none |
| `parse_size`/`_cell`                     | `WxH` to a `(width, height)` tuple, 1x1 the floor              |
| `_require_directory`                     | the `no such {what}: {path}` refusal                           |
| `_refuse_existing` / `_refuse_dirty_dir` | the two overwrite refusals                                     |
| `refuse_source` / `take_out_earlier`     | the folder rule above, in a module of its own, `earlier.py`    |

A fix to one copy is a fix to all of them, applied tool by tool. sprite-packer's `parse_cell` and
`parse_color` live in its public `parsing.py` (its `cli.py` imports them), since sprite-workbench
reads its knobs with the same two; `recolour_cli.py` takes `UsageError` and `_require_directory`
from the tool's own `cli.py`, and `tiled_set_cli.py` its `UsageError`. sprite-workbench has one command of its own, `cut-list`
(`cut_list_cli.py`), since it runs a chain of the tools and no tool may take another.

## When to split

A `build_parser` past a screen, or a `main` whose five moves no longer fit in
one, gets the split treatment — that is the whole threshold. Small tools stay
whole: `frame-extractor` and `asset-workbench` carry none of the helpers
above and are none the worse for it, and a two-check `_validate` would be
ceremony. The split exists to keep thirty-flag tools readable, not to make
five-flag tools uniform.
