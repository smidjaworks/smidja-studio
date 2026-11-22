"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import settings
from .server import START_STAGES, serve_studio
from .studio import Studio
from .ui.pagebuild import PageNotBuilt


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="asset-workbench",
        description="Generate game assets in the browser: prompt, render, keep.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
stages
  One page per stage, and the stages hand off to each other:

    open      browse to a workspace folder and open it as a project.
    pipeline  import ComfyUI workflows as presets and pick the one to render with.
    prompts   an anchor prompt and a count -> a batch of variation prompts,
              written by an LLM. Edit and cull them, then save them.
    generate  choose a workflow and the render knobs, and queue every prompt
              through ComfyUI, the images streaming in as they finish.
    gallery   no longer a step: what it held is the assets place. Still
              accepted; the page then opens on the first unfinished step.

settings
  The ComfyUI host, the LLM endpoint and model, the workflow folder and the
  library folder all live in settings, set from the page or by hand in
  ~/.asset-workbench/settings.json.

input
  Given a folder, the workbench opens it as a project (its state lives in
  .asset-workbench/ under it). Omit it to start with nothing open and add a
  project from the page.

examples
  asset-workbench
  asset-workbench my-sprites
  asset-workbench my-sprites --stage generate --port 31288 --no-browser
""",
    )
    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
        help="a workspace folder to open as a project (omit to start empty)",
    )
    parser.add_argument(
        "--stage",
        choices=START_STAGES,
        default=None,
        help="which page to open on (default: the first step the project has not finished)",
    )
    parser.add_argument(
        "--port", type=int, metavar="N", default=0, help="port to serve on (default: a free one)"
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        default=None,
        help="do not open a browser (default: the open_browser setting, else yes)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.input is not None and not args.input.is_dir():
        print(f"error: no such directory: {args.input}", file=sys.stderr)
        return 2
    if not 0 <= args.port <= 65535:
        print("error: --port must be between 0 and 65535", file=sys.stderr)
        return 2

    saved = settings.load(settings.default_path())
    studio = None
    if args.input is not None:
        try:
            studio = Studio.opened_on(args.input.resolve())
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            print(f"error: could not open {args.input}: {exc}", file=sys.stderr)
            return 1

    open_browser = not args.no_browser if args.no_browser is not None else saved["open_browser"]
    try:
        serve_studio(
            studio,
            port=args.port,
            open_browser=open_browser,
            start_stage=args.stage,
            on_save=_report,
        )
    except (OSError, ValueError, TypeError, AttributeError, PageNotBuilt) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def _report(stage: str, saved: int, library: Path | None) -> None:
    where = f" into {library}" if library else ""
    print(f"\rkept {saved} image{'s' if saved != 1 else ''}{where}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
