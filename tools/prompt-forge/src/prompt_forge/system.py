"""Assemble the messages sent to the model.

The system prompt is built from three pieces: the variation *method*, the *axis catalogue*, and
the target forge's *contract* (``forges.py``: the built-in qwen, h3 and music, or one read from a
file). After them comes prompt-forge's machine-readable JSON reply contract, so a batch comes
back as one parseable object rather than prose; it is always last and always prompt-forge's own,
so no forge can replace it.

A song is not a picture: a forge of kind ``song`` brings its own method and axes (in its
contract) in place of the sprite ones, and each variation is a caption plus lyrics.

The pieces are prompt-forge's own; a caller that keeps its own words for them passes ``parts``
(``{"method": text, ...}``, named as ``parts_of`` names them), and any piece it leaves out is
prompt-forge's.
"""

from __future__ import annotations

from collections.abc import Mapping
from importlib import resources

from .forges import Forge, ForgeError, builtin_forges, resolve

# The pieces every image or video batch shares, each a file under resources/.
SHARED_PARTS = ("method", "variation-axes")
# The pieces a caller may give its own words for with the built-in forges: the shared ones and
# each built-in forge's contract, by its id.
PARTS = (*SHARED_PARTS, *(forge.id for forge in builtin_forges()))


def parts_of(forges: Mapping[str, Forge] | None = None) -> tuple[str, ...]:
    """The pieces a caller may give its own words for, with ``forges`` loaded (the built-in
    ones when None)."""
    return PARTS if forges is None else (*SHARED_PARTS, *forges)


def _resource(name: str) -> str:
    return resources.files("prompt_forge.resources").joinpath(name).read_text(encoding="utf-8")


def _part(name: str, parts: Mapping[str, str] | None) -> str:
    """The caller's words for a shared piece, else prompt-forge's own."""
    if parts is not None and name in parts:
        return parts[name]
    return _resource(f"{name}.md")


def system_prompt(
    target_model: str | Forge = "qwen",
    *,
    count: int = 8,
    parts: Mapping[str, str] | None = None,
    forges: Mapping[str, Forge] | None = None,
) -> str:
    """The full system prompt for one batch aimed at ``target_model``: a forge, or the id of one
    in ``forges`` (``load_forges``; the built-in ones when None).

    ``parts`` replaces pieces by name (see ``parts_of``); one it does not name is prompt-forge's.
    """
    forge = resolve(target_model, forges)
    allowed = {*parts_of(forges), forge.id}
    unknown = sorted(set(parts or ()) - allowed)
    if unknown:
        raise ForgeError(
            "forge.unknown_part",
            "parts names one of {allowed}, not {unknown}",
            allowed=", ".join(sorted(allowed)),
            unknown=", ".join(unknown),
        )
    contract = (parts or {}).get(forge.id, forge.contract)
    if forge.song:
        return "\n\n".join(
            (
                f"You are a prompt engineer for {forge.name}. You take one anchor "
                "idea for a game's music and fan it out into a batch of distinct "
                "songs, each a caption and its lyrics. Follow the method, choose from "
                "the axes, and format every song to the output contract below.",
                contract,
                _song_contract(count),
            )
        )

    return "\n\n".join(
        (
            f"You are a prompt engineer for {forge.name}. You take one anchor "
            "prompt for a game asset and fan it out into a batch of distinct, "
            "individually pasteable variation prompts. Follow the method, choose "
            "from the axes, and format every prompt to the output contract below.",
            _part("method", parts),
            _part("variation-axes", parts),
            contract,
            _output_contract(count),
        )
    )


def _output_contract(count: int) -> str:
    return (
        "# How to reply\n\n"
        "Return ONLY a single JSON object and nothing else — no prose before or "
        'after it, no code fence. The object has one key, "variations", whose '
        f"value is an array of exactly {count} items. Each item is an object with:\n"
        '- "label": a short "Name — what changed" line.\n'
        '- "prompt": the complete, standalone variation prompt, ready to paste, '
        "reusing the anchor's locked clauses verbatim and obeying every formatting "
        "rule above.\n"
        '- "axes": an array of the axis names this variation used.\n\n'
        'Every "prompt" must be complete on its own, never a diff or a '
        '"same as above but…". Do not ask questions; pick the axes and generate.'
    )


def _song_contract(count: int) -> str:
    return (
        "# How to reply\n\n"
        "Return ONLY a single JSON object and nothing else — no prose before or "
        'after it, no code fence. The object has one key, "variations", whose '
        f"value is an array of exactly {count} items. Each item is an object with:\n"
        '- "label": a short "Name — what changed" line.\n'
        '- "caption": the complete caption for this song, obeying every caption rule above.\n'
        '- "lyrics": the complete lyrics, each section tag and each sung line on its own '
        "line (newlines as \\n in the JSON string).\n"
        '- "axes": an array of the axis names this variation used.\n\n'
        "Every song must be complete on its own, never a diff or a "
        '"same as above but…". Do not ask questions; pick the axes and generate.'
    )


def build_messages(
    *,
    anchor: str | None = None,
    idea: str | None = None,
    count: int = 8,
    target_model: str | Forge = "qwen",
    axes: tuple[str, ...] = (),
    rules: str | None = None,
    existing: tuple[str, ...] = (),
    parts: Mapping[str, str] | None = None,
    forges: Mapping[str, Forge] | None = None,
) -> list[dict[str, str]]:
    """The system+user message pair for one generation.

    ``rules`` is the user's own free-text steering (length, style, things to leave
    out); it rides in the user message so it can override the defaults above it.
    ``existing`` are prompts already in the batch; the model is told to write
    different ones, which is what makes a second run an addition and not a repeat.
    ``parts`` is the caller's words for the system prompt's pieces, and ``forges`` the forges
    ``target_model`` is looked up in (see ``system_prompt``).
    """
    if not anchor and not idea:
        raise ValueError("give an anchor prompt or a rough idea")

    lines: list[str]
    if anchor:
        lines = ["Anchor prompt to vary:", "", anchor.strip()]
    else:
        lines = [
            "Rough idea (build the anchor in the target model's style first, then "
            "vary it; do not emit the bare anchor):",
            "",
            (idea or "").strip(),
        ]
    lines += ["", f"Produce exactly {count} variation prompts."]
    if axes:
        lines.append("Prioritise these axes, then fill the rest: " + ", ".join(axes) + ".")
    if rules and rules.strip():
        # Negating a thing inside a prompt tends to put it in the picture, so an
        # exclusion has to mean "leave it out", not "say it is absent".
        lines += [
            "",
            "Rules from the user. Follow them in every variation; where they conflict "
            "with the defaults above, the rules win. If a rule excludes something, "
            'leave it out of the prompt entirely; never write it as a negation (not "no wings").',
            "",
            rules.strip(),
        ]
    if existing:
        lines += [
            "",
            "Prompts already written for this anchor. Do not repeat or lightly reword "
            "any of them; every new variation must differ from these in at least one "
            "axis:",
            "",
            *(f"- {text.strip()}" for text in existing if text.strip()),
        ]

    return [
        {
            "role": "system",
            "content": system_prompt(target_model, count=count, parts=parts, forges=forges),
        },
        {"role": "user", "content": "\n".join(lines)},
    ]
