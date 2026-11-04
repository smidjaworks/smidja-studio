"""Assemble the messages sent to the model.

The system prompt is built from three embedded pieces: the variation *method*, the
*axis catalogue*, and the selected target model's *output contract*. prompt-forge
overrides the skills' single-block output with a machine-readable JSON contract, so
a batch comes back as one parseable object rather than prose.

A song is not a picture: the ``music`` target brings its own method and axes (in its
contract file) in place of the sprite ones, and each variation is a caption plus lyrics.

The embedded pieces are prompt-forge's own; a caller that keeps its own words for them passes
``parts`` (``{"method": text, ...}``, the names in ``PARTS``), and any piece it leaves out is
read from ``resources/`` as before.
"""

from __future__ import annotations

from collections.abc import Mapping
from importlib import resources

# The models whose formatting rules are embedded under ``resources/``. Each maps to
# a contract file and the human name used in the system prompt.
TARGET_MODELS = {
    "qwen": ("qwen.md", "the local open-weight Qwen image family"),
    "h3": ("h3.md", "MiniMax H3 (Hailuo 3.0), the open-weight video+audio model"),
    "music": ("music.md", "MiniMax Music 3, the open-weight text-to-music model"),
}
# Targets whose contract file carries its own method and axes, and whose variations are
# a caption and lyrics rather than one prompt.
SONG_TARGETS = frozenset({"music"})
# The embedded pieces a caller may give its own words for: each file under resources/,
# named without its .md.
PARTS = (
    "method",
    "variation-axes",
    *(file.removesuffix(".md") for file, _ in TARGET_MODELS.values()),
)


def _resource(name: str) -> str:
    return resources.files("prompt_forge.resources").joinpath(name).read_text(encoding="utf-8")


def _part(name: str, parts: Mapping[str, str] | None) -> str:
    """The caller's words for an embedded piece, else prompt-forge's own."""
    if parts is not None and name in parts:
        return parts[name]
    return _resource(f"{name}.md")


def system_prompt(
    target_model: str = "qwen", *, count: int = 8, parts: Mapping[str, str] | None = None
) -> str:
    """The full system prompt for one batch aimed at ``target_model``.

    ``parts`` replaces embedded pieces by name (see ``PARTS``); one it does not name is read
    from ``resources/``.
    """
    if target_model not in TARGET_MODELS:
        raise ValueError(
            f"target_model must be one of {', '.join(sorted(TARGET_MODELS))}, not {target_model!r}"
        )
    unknown = sorted(set(parts or ()) - set(PARTS))
    if unknown:
        raise ValueError(f"parts names one of {', '.join(PARTS)}, not {', '.join(unknown)}")
    contract_file, model_name = TARGET_MODELS[target_model]
    contract = contract_file.removesuffix(".md")
    if target_model in SONG_TARGETS:
        return "\n\n".join(
            (
                f"You are a prompt engineer for {model_name}. You take one anchor "
                "idea for a game's music and fan it out into a batch of distinct "
                "songs, each a caption and its lyrics. Follow the method, choose from "
                "the axes, and format every song to the output contract below.",
                _part(contract, parts),
                _song_contract(count),
            )
        )

    return "\n\n".join(
        (
            f"You are a prompt engineer for {model_name}. You take one anchor "
            "prompt for a game asset and fan it out into a batch of distinct, "
            "individually pasteable variation prompts. Follow the method, choose "
            "from the axes, and format every prompt to the output contract below.",
            _part("method", parts),
            _part("variation-axes", parts),
            _part(contract, parts),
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
    target_model: str = "qwen",
    axes: tuple[str, ...] = (),
    rules: str | None = None,
    existing: tuple[str, ...] = (),
    parts: Mapping[str, str] | None = None,
) -> list[dict[str, str]]:
    """The system+user message pair for one generation.

    ``rules`` is the user's own free-text steering (length, style, things to leave
    out); it rides in the user message so it can override the defaults above it.
    ``existing`` are prompts already in the batch; the model is told to write
    different ones, which is what makes a second run an addition and not a repeat.
    ``parts`` is the caller's words for the system prompt's pieces (see ``system_prompt``).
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
        {"role": "system", "content": system_prompt(target_model, count=count, parts=parts)},
        {"role": "user", "content": "\n".join(lines)},
    ]
