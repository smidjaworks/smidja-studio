"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .client import DEFAULT_BASE_URL, DEFAULT_TEMPERATURE, Client
from .forges import Forge, load_forges, read_forge
from .variations import generate_variations, write_prompts

_SLUG = re.compile(r"[^a-z0-9]+")

_EPILOG = """\
the model
  forge-prompts talks to any OpenAI-compatible chat endpoint. Point --base-url at
  a local server (Ollama's http://127.0.0.1:11434/v1 is the default, LM Studio and
  vLLM expose the same shape) or at a cloud service, and name the --model. A cloud
  key comes from --api-key or the OPENAI_API_KEY environment variable; local
  servers ignore it.

forges
  A forge is the formatting rules for one target model. --target-model chooses
  which one every prompt follows; three come built in:
    qwen  (default)  1-3 sentence prompts for the local Qwen image family
    h3               structured video+audio documents for MiniMax H3
    music            songs for MiniMax Music 3: a caption and tagged lyrics each
  More are Markdown files: TOML front matter between +++ lines (id, name,
  description, kind = image, video or song), then the rules in plain words.
  --forge PATH adds a file or a folder of them (repeatable) for --target-model
  to name by id; --target-model also takes a forge file's path. --check FILE
  says whether a file is a forge, and which, without running anything.

input
  Give an anchor prompt to vary, or --idea for a rough idea to build an anchor
  from first. Either one accepts @path to read the text from a file.

rules
  --rules steers the writer in plain words: how long a prompt may run, what style to
  keep, what to leave out. A thing it excludes is left out of the prompt, not
  written as a negation. Accepts @path.

adding to a batch
  --avoid-existing prompts/deer.json tells the writer what the batch already has, so
  the new prompts differ from it. Only the new ones are written, so give -o a new
  file.

dry run
  --dry-run assembles the request and reports what it would send -- the model,
  the message sizes, a preview -- without calling the model or writing anything.

examples
  forge-prompts "a 2D pixel art sprite of a deer, side view, flat white background" --model qwen2.5:14b
  forge-prompts "@idea.txt" -n 12 --model qwen2.5:14b
  forge-prompts "a knight" --idea "a knight" --target-model h3 --dry-run
  forge-prompts "a 2D pixel art sprite of a deer" --forge forges/ --target-model flux --dry-run
  forge-prompts --check forges/flux.md
  forge-prompts "a 2D pixel art sprite of a deer" --rules "no wings, under 40 words" --model qwen2.5:14b
  forge-prompts "a 2D pixel art sprite of a deer" --avoid-existing prompts/deer.json -o prompts/deer-more.json --model qwen2.5:14b
  forge-prompts "a potion bottle icon" --axis tier --axis element -o prompts/potions.json --model qwen2.5:14b
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="forge-prompts",
        description="Expand one sprite prompt into a batch of variation prompts with an LLM.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_variation_arguments(parser)
    _add_forge_arguments(parser)
    _add_model_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "anchor",
        nargs="?",
        help="anchor prompt to vary (or @path to read it from a file)",
    )
    parser.add_argument(
        "--idea",
        help="a rough idea to build an anchor from first (or @path)",
    )


def _add_variation_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-n",
        "--count",
        type=int,
        default=8,
        help="how many variation prompts to produce (default: 8)",
    )
    parser.add_argument(
        "--axis",
        dest="axes",
        action="append",
        default=[],
        metavar="AXIS",
        help="prioritise a variation axis (repeatable), e.g. --axis element",
    )
    parser.add_argument(
        "--rules",
        help="extra rules for the writer: length, style, things to leave out (or @path)",
    )
    parser.add_argument(
        "--avoid-existing",
        type=Path,
        metavar="PROMPTS_JSON",
        help="a prompts file whose prompts the new ones must differ from; "
        "writes only the new prompts, so give -o a new file",
    )


def _add_forge_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--target-model",
        default="qwen",
        metavar="ID_OR_FILE",
        help="which forge's formatting rules to follow: an id (qwen, h3, music, or one --forge "
        "added) or a forge file (default: qwen)",
    )
    parser.add_argument(
        "--forge",
        dest="forges",
        action="append",
        default=[],
        type=Path,
        metavar="PATH",
        help="add a forge file, or a folder of them (repeatable)",
    )
    parser.add_argument(
        "--check",
        type=Path,
        metavar="FILE",
        help="check a forge file: print its id, name and kind, or why it is not one",
    )


def _add_model_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--model", default="", help="the model name the endpoint serves")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"OpenAI-compatible endpoint (default: {DEFAULT_BASE_URL})",
    )
    parser.add_argument(
        "--api-key",
        help="API key (default: the OPENAI_API_KEY env var, else none for local)",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=DEFAULT_TEMPERATURE,
        help=f"sampling temperature (default: {DEFAULT_TEMPERATURE})",
    )


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output file (default: prompts/<slug>.json)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report the request it would send without calling the model or writing",
    )
    parser.add_argument("--force", action="store_true", help="overwrite an existing output file")
    parser.add_argument("-q", "--quiet", action="store_true", help="suppress the summary")


def _read_arg(value: str | None) -> str | None:
    """Resolve an argument that may be ``@path``; raise on a bad path, and
    ValueError on a file that is not UTF-8 text (a BOM is fine: Notepad writes one)."""
    if value is None:
        return None
    if value.startswith("@"):
        path = Path(value[1:])
        try:
            return path.read_text(encoding="utf-8-sig").strip()
        except UnicodeDecodeError:
            raise ValueError(f"{path} is not UTF-8 text; save it as UTF-8") from None
    return value


def _read_existing(path: Path | None) -> list[str]:
    """The prompt texts in an earlier prompts file; raises on a file that isn't one."""
    if path is None:
        return []
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    items = data.get("prompts") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError(f"{path} has no prompts list")
    return [str(i.get("prompt", "")) for i in items if isinstance(i, dict) and i.get("prompt")]


def _slug(text: str) -> str:
    words = _SLUG.sub("-", text.lower()).strip("-").split("-")
    return "-".join(w for w in words if w)[:40] or "prompts"


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.check is not None:
        return _check(args.check)

    try:
        anchor = _read_arg(args.anchor)
        idea = _read_arg(args.idea)
        rules = _read_arg(args.rules)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        existing = _read_existing(args.avoid_existing)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        _validate(args, anchor, idea)
        forges, target = _forges(args)
        output = args.output or Path("prompts") / f"{_slug(anchor or idea or '')}.json"
        _refuse_existing(output, dry_run=args.dry_run, force=args.force)
    except (OSError, ValueError) as exc:  # UsageError and ForgeError are ValueErrors
        print(f"error: {exc}", file=sys.stderr)
        return 2

    client = None
    if not args.dry_run:
        client = Client(
            model=args.model,
            base_url=args.base_url,
            api_key=args.api_key,
            temperature=args.temperature,
        )

    try:
        manifest = generate_variations(
            anchor=anchor,
            idea=idea,
            count=args.count,
            target_model=target,
            axes=tuple(args.axes),
            rules=rules,
            existing=existing,
            model=args.model,
            base_url=args.base_url,
            temperature=args.temperature,
            client=client,
            dry_run=args.dry_run,
            forges=forges,
        )
    except Exception as exc:  # noqa: BLE001 - surface any model or parse failure plainly
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not args.dry_run:
        try:
            write_prompts(manifest, output)
        except OSError as exc:
            # The model has answered (perhaps for money): print the prompts rather than lose them.
            print(f"error: could not write {output}: {exc}", file=sys.stderr)
            print(json.dumps(manifest, indent=2))
            return 1

    if not args.quiet:
        _summarize(manifest, output, dry_run=args.dry_run)
    return 0


def _validate(args: argparse.Namespace, anchor: str | None, idea: str | None) -> None:
    if not anchor and not idea:
        raise UsageError("give an anchor prompt or --idea")
    if args.count < 1:
        raise UsageError("--count must be at least 1")
    if args.temperature < 0:
        raise UsageError("--temperature must be >= 0")
    if not args.dry_run and not args.model:
        raise UsageError("--model is required (or pass --dry-run to preview the request)")


def _forges(args: argparse.Namespace) -> tuple[dict[str, Forge], Forge]:
    """The forges loaded (built in and --forge) and the one --target-model names."""
    forges = load_forges(*args.forges)
    if args.target_model in forges:
        return forges, forges[args.target_model]
    if Path(args.target_model).is_file():
        return forges, read_forge(args.target_model)
    raise UsageError(
        f"--target-model must be a forge's id ({', '.join(sorted(forges))}) "
        f"or a forge file, not {args.target_model}"
    )


def _check(path: Path) -> int:
    """``--check``: the forge in ``path``, or why it is not one."""
    try:
        forge = read_forge(path)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"id    {forge.id}\nname  {forge.name}\nkind  {forge.kind}")
    return 0


def _refuse_existing(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.exists():
        raise UsageError(f"{output} already exists; pass --force to overwrite it")


def _summarize(manifest: dict, output: Path, *, dry_run: bool) -> None:
    settings = manifest["settings"]
    target = settings["target_model"]

    if dry_run:
        planned = manifest["planned_request"]
        model = planned["model"] or "(unset)"
        print(
            f"would ask {model} at {planned['base_url']} for "
            f"{settings['count']} {target} variation prompts "
            f"({planned['system_chars']} chars of system prompt)",
            file=sys.stderr,
        )
        if settings.get("rules"):
            print(f"rules: {settings['rules']}", file=sys.stderr)
        if planned.get("existing_count"):
            print(f"avoiding {planned['existing_count']} existing prompts", file=sys.stderr)
        print("dry run: nothing written", file=sys.stderr)
        return

    count = manifest["count"]
    print(f"{count} {target} variation prompts", file=sys.stderr)
    print(f"written to {output}", file=sys.stderr)

    asked = settings["count"]
    if count < asked:
        print(
            f"\nnote: asked for {asked} but the model returned {count}. Try again, "
            f"raise --temperature, or\n      ask a stronger --model for the full set.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    raise SystemExit(main())
