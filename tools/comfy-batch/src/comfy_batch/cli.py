"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

from .batch import run_batch
from .client import ComfyClient
from .images import of_earlier_runs
from .seeds import SCOPES, STRATEGIES
from .workflow import NodeMap, auto_map, knob_node, load_workflow

PROGRESS_INTERVAL_S = 0.25
DEFAULT_HOST = "http://127.0.0.1:8188"
# Where the key for a hosted ComfyUI is read when --api-key is not given.
API_KEY_ENV = "COMFY_API_KEY"

_SIZE = re.compile(r"^(\d+)x(\d+)$", re.IGNORECASE)
_NODE_MAP_KEYS = ("positive", "negative", "lyrics", "seed", "latent", "sampler")

_EPILOG = """\
the workflow
  --workflow takes a workflow saved from ComfyUI, with Save (API Format) or the
  plain Save. batch-comfy finds the sampler, the positive prompt node, the seed,
  and the latent-size node on its own. When a workflow is unusual (several
  samplers, a prompt under a name of its own), pin nodes by hand, a text by its
  input when the node has several:
    --node-map positive=6,seed=3,latent=5
    --node-map positive=94.tags,lyrics=94.lyrics

the prompts
  Pass a prompts file (a prompt-forge prompts.json, or a JSON list of strings), or
  repeat --prompt. Each prompt is rendered --images-per-prompt times.
  A music workflow (its prompt node also takes lyrics, as MiniMax Music 3's does)
  reads each item's "lyrics" from the file; --lyrics gives the words for a prompt
  that has none of its own.

seeds
  --seed-strategy is fixed, increment (default), or random; --seed-scope is image
  (a new seed per image, default), prompt (one per prompt), or batch (one for all).

render knobs
  --steps, --cfg, --sampler, --scheduler, --denoise and --negative patch over the
  workflow's saved values for the whole batch. A knob the mapped sampler has no
  widget for is reported and left unchanged, not dropped.

a hosted ComfyUI
  A ComfyUI of your own takes no key. A hosted one does: --host https://cloud.comfy.org
  renders on Comfy Cloud with the key from --api-key, or from the COMFY_API_KEY
  environment variable, which keeps it out of your shell history. The key goes to that
  host only and is never printed or written to the manifest.

dry run
  --dry-run resolves the auto-map and the per-prompt seeds and reports what it
  would queue, without contacting ComfyUI or writing anything.

examples
  batch-comfy prompts/deer.json --workflow flux.json
  batch-comfy prompts/deer.json --workflow sdxl.json --size 768x768 --images-per-prompt 4
  batch-comfy --workflow flux.json --prompt "a red potion" --prompt "a blue potion"
  batch-comfy prompts/deer.json --workflow sdxl.json --steps 30 --cfg 6.5 --sampler euler
  batch-comfy prompts/deer.json --workflow flux.json --dry-run
  batch-comfy --workflow music3.json --prompt "a calm harp theme" --lyrics "[intro]"
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="batch-comfy",
        description="Render a batch of prompts through ComfyUI and collect what it makes.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_batch_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "prompts_file",
        nargs="?",
        type=Path,
        help="a prompts.json (from forge-prompts) or a JSON list of prompt strings",
    )
    parser.add_argument(
        "--workflow",
        required=True,
        type=Path,
        help="a ComfyUI workflow JSON",
    )
    parser.add_argument(
        "--prompt",
        dest="inline_prompts",
        action="append",
        default=[],
        metavar="TEXT",
        help="a prompt to render (repeatable); an alternative to a prompts file",
    )


def _add_batch_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--host", default=DEFAULT_HOST, help=f"ComfyUI address (default: {DEFAULT_HOST})"
    )
    parser.add_argument(
        "--api-key",
        metavar="KEY",
        help=f"key for a hosted ComfyUI (default: the {API_KEY_ENV} env var, else none)",
    )
    parser.add_argument("--size", help="latent size as WxH, e.g. 768x768")
    parser.add_argument("--seed", type=int, default=0, help="base seed (default: 0)")
    parser.add_argument(
        "--seed-strategy",
        choices=STRATEGIES,
        default="increment",
        help="how seeds are chosen (default: increment)",
    )
    parser.add_argument(
        "--seed-scope",
        choices=SCOPES,
        default="image",
        help="how often the seed changes (default: image)",
    )
    parser.add_argument(
        "--images-per-prompt",
        type=int,
        default=1,
        help="how many images to render per prompt (default: 1)",
    )
    parser.add_argument(
        "--node-map",
        help="pin nodes, e.g. positive=6,seed=3,latent=5 or positive=94.tags",
    )
    # Optional render knobs patched over the workflow's saved values. Each is
    # left alone when not given; one that the workflow has no widget for is
    # reported as skipped, not silently dropped.
    parser.add_argument("--negative", help="override the negative prompt text")
    parser.add_argument(
        "--lyrics", help="the words to sing, for a prompt without lyrics of its own"
    )
    parser.add_argument("--steps", type=int, help="override sampler steps")
    parser.add_argument("--cfg", type=float, help="override the cfg scale")
    parser.add_argument("--sampler", help="override the sampler (sampler_name)")
    parser.add_argument("--scheduler", help="override the scheduler")
    parser.add_argument("--denoise", type=float, help="override the denoise strength")


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("renders"),
        help="folder for the images and manifest (default: renders/)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report what it would queue without contacting ComfyUI or writing",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write into a folder that has a manifest.json; deletes nothing",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def parse_size(value: str) -> tuple[int, int]:
    match = _SIZE.match(value.strip())
    if not match:
        raise ValueError(f"size must look like 768x768, not {value!r}")
    width, height = int(match.group(1)), int(match.group(2))
    if width < 1 or height < 1:
        raise ValueError("size must be at least 1x1")
    return width, height


def parse_node_map(value: str) -> dict[str, str]:
    overrides: dict[str, str] = {}
    for pair in value.split(","):
        pair = pair.strip()
        if not pair:
            continue
        if "=" not in pair:
            raise ValueError(f"--node-map wants key=id pairs, not {pair!r}")
        key, node_id = (part.strip() for part in pair.split("=", 1))
        if key not in _NODE_MAP_KEYS:
            raise ValueError(f"--node-map key must be one of {', '.join(_NODE_MAP_KEYS)}")
        overrides[key] = node_id
    return overrides


def load_prompts(path: Path) -> list[str]:
    """Read prompts from a prompt-forge manifest or a plain JSON list."""
    return load_prompt_items(path)[0]


def load_prompt_items(path: Path) -> tuple[list[str], list[str | None]]:
    """Read the prompts and, for each, its lyrics (``None`` when it has none)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("prompts", [])
    if not isinstance(data, list):
        raise ValueError("prompts file must be a list or a prompts.json manifest")
    prompts: list[str] = []
    lyrics: list[str | None] = []
    for item in data:
        if isinstance(item, str):
            prompts.append(item)
            lyrics.append(None)
        elif isinstance(item, dict) and isinstance(item.get("prompt"), str):
            prompts.append(item["prompt"])
            words = item.get("lyrics")
            lyrics.append(words if isinstance(words, str) else None)
    if not prompts:
        raise ValueError("no prompts found in the file")
    return prompts, lyrics


def _make_progress(quiet: bool):
    if quiet or not sys.stderr.isatty():
        return None
    last = 0.0

    def report(done: int, total: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S and done < total:
            return
        last = now
        print(f"\r  rendered {done}/{total}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        graph, node_map, node_overrides, size, prompts, lyrics, values, unmapped = _prepare(args)
        manifest_path = args.output / "manifest.json"
        _refuse_existing(manifest_path, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    api_key = args.api_key or os.environ.get(API_KEY_ENV)
    client = None if args.dry_run else ComfyClient(args.host, api_key=api_key)
    counted, on_progress = _counted(_make_progress(args.quiet))

    try:
        manifest = run_batch(
            graph=graph,
            prompts=prompts,
            lyrics=lyrics,
            node_map=node_map,
            node_map_overrides=node_overrides,
            overrides=values,
            client=client,
            base_seed=args.seed,
            seed_strategy=args.seed_strategy,
            seed_scope=args.seed_scope,
            images_per_prompt=args.images_per_prompt,
            size=size,
            output_dir=args.output,
            workflow_name=args.workflow.name,
            prompts_file=str(args.prompts_file) if args.prompts_file else None,
            dry_run=args.dry_run,
            on_progress=on_progress,
        )
    except KeyboardInterrupt:
        # The library kept a manifest of what was saved and told ComfyUI to stop.
        done, total = counted["done"], len(prompts) * args.images_per_prompt
        where = f"written to {args.output}" if done else "nothing written"
        print(f"\rstopped: {done} of {total} rendered, {where}", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - surface any ComfyUI failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(manifest, args.output, prompts=prompts, dry_run=args.dry_run, unmapped=unmapped)
    return 0


def _counted(report):
    """``report`` with a count kept beside it: how many generations finished so far, for a run
    stopped with Ctrl+C to say."""
    counted = {"done": 0}

    def count(done: int, total: int) -> None:
        counted["done"] = done
        if report is not None:
            report(done, total)

    return counted, count


# Each render-knob flag maps to a widget on the sampler node, except --negative,
# which targets the negative prompt node.
_SAMPLER_FLAGS = {
    "steps": "steps",
    "cfg": "cfg",
    "sampler": "sampler_name",
    "scheduler": "scheduler",
    "denoise": "denoise",
}


def _value_overrides(
    args: argparse.Namespace, node_map: NodeMap, graph: dict
) -> tuple[dict, list[str]]:
    """Turn the render-knob flags into a ``{node: {widget: value}}`` override map.

    Returns the map plus the names of flags with no node to target (only
    ``negative``, when the workflow has no negative prompt node, and ``lyrics``, when
    its prompt node takes none), so the caller
    can report them. Whether a sampler widget actually exists is checked later.
    """
    overrides: dict[str, dict] = {}
    unmapped: list[str] = []
    for flag, widget in _SAMPLER_FLAGS.items():
        value = getattr(args, flag)
        if value is not None:
            # A custom sampler keeps its steps on the scheduler, its sampler on KSamplerSelect.
            overrides.setdefault(knob_node(graph, node_map, widget), {})[widget] = value
    if args.lyrics is not None and node_map.lyrics_widget is None:
        unmapped.append("lyrics")
    if args.negative is not None:
        if node_map.negative is None:
            unmapped.append("negative")
        else:
            overrides.setdefault(node_map.negative, {})[node_map.negative_widget] = args.negative
    return overrides, unmapped


def _prepare(
    args: argparse.Namespace,
) -> tuple[
    dict,
    NodeMap,
    dict[str, str] | None,
    tuple[int, int] | None,
    list[str],
    list[str | None] | None,
    dict,
    list[str],
]:
    """Load the workflow and the prompts, and refuse what cannot run."""
    if not args.workflow.is_file():
        raise UsageError(f"no such workflow file: {args.workflow}")
    if args.images_per_prompt < 1:
        raise UsageError("--images-per-prompt must be at least 1")

    graph = load_workflow(args.workflow)
    node_overrides = parse_node_map(args.node_map) if args.node_map else None
    node_map = auto_map(graph, node_overrides)
    size = parse_size(args.size) if args.size else None
    values, unmapped = _value_overrides(args, node_map, graph)
    if args.prompts_file is not None:
        if not args.prompts_file.is_file():
            raise ValueError(f"no such prompts file: {args.prompts_file}")
        prompts, lyrics = load_prompt_items(args.prompts_file)
    elif args.inline_prompts:
        prompts = list(args.inline_prompts)
        lyrics = [None] * len(prompts)
    else:
        raise ValueError("give a prompts file or one or more --prompt")
    if node_map.lyrics_widget is None:
        lyrics = None  # a workflow without a lyrics widget has nowhere to put them
    elif args.lyrics is not None:
        lyrics = [own if own is not None else args.lyrics for own in lyrics]
    return graph, node_map, node_overrides, size, prompts, lyrics, values, unmapped


def _refuse_existing(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.exists():
        raise UsageError(f"{output} already exists; pass --force to overwrite it")


def _summarize(
    manifest: dict,
    output: Path,
    *,
    prompts: list[str],
    dry_run: bool,
    unmapped: list[str] | None = None,
) -> None:
    node_map = manifest["auto_map"]
    settings = manifest["settings"]
    per = settings["images_per_prompt"]

    mapped = (
        f"mapped positive={node_map['positive']}, seed={node_map['seed_node']}."
        f"{node_map['seed_widget']}"
    )
    if node_map["latent"] is None:
        mapped += ", no size to set in this workflow"
    print(f"\r{mapped}", file=sys.stderr)

    applied = sorted(
        f"{node}.{widget}"
        for node, widgets in settings.get("overrides", {}).items()
        for widget in widgets
    )
    if applied:
        print(f"overrode {', '.join(applied)}", file=sys.stderr)
    skipped = list(settings.get("overrides_skipped", [])) + list(unmapped or [])
    if skipped:
        print(
            f"note: left {', '.join(skipped)} unchanged -- no such widget on the\n"
            "      mapped node. Pin the right node with --node-map.",
            file=sys.stderr,
        )

    if dry_run:
        queued = len(prompts) * per
        print(
            f"would queue {queued} generations ({len(prompts)} prompts x {per})",
            file=sys.stderr,
        )
        print("dry run: nothing written", file=sys.stderr)
        return

    count = manifest["count"]
    print(f"{_made(manifest['images'])} from {len(prompts)} prompts", file=sys.stderr)
    print(f"written to {output}", file=sys.stderr)
    _note_earlier(len(of_earlier_runs(output, [e["saved_as"] for e in manifest["images"]])), output)
    if count == 0:
        print(
            "\nnote: nothing came back. Check the workflow ends in a node that saves a file\n"
            "      (SaveImage, SaveVideo, VHS_VideoCombine, SaveAudio), or pin it with --node-map.",
            file=sys.stderr,
        )


def _note_earlier(count: int, output: Path) -> None:
    if count:
        print(
            f"\nnote: {count} file{'s' if count != 1 else ''} of an earlier run "
            f"{'are' if count != 1 else 'is'} still in {output}: a render is never deleted here.\n"
            "      Give each batch its own -o to keep them apart.",
            file=sys.stderr,
        )


_WORDS = {
    "image": ("image", "images"),
    "video": ("video", "videos"),
    "audio": ("audio track", "audio tracks"),
}


def _made(files: list[dict]) -> str:
    """ "4 images", or "2 videos, 1 audio track" when a batch made more than pictures."""
    counts = dict.fromkeys(_WORDS, 0)
    for entry in files:
        counts[entry.get("media", "image")] = counts.get(entry.get("media", "image"), 0) + 1
    parts = [
        f"{n} {_WORDS[media][0] if n == 1 else _WORDS[media][1]}"
        for media, n in counts.items()
        if n and media in _WORDS
    ]
    return ", ".join(parts) or "0 images"


if __name__ == "__main__":
    raise SystemExit(main())
