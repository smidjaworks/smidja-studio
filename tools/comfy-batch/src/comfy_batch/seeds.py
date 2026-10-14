"""Seed strategies for a batch.

A batch queues ``prompt_count x images_per_prompt`` generations, and each needs a
seed. The *strategy* decides how the number is chosen; the *scope* decides how
often it changes -- per image, once per prompt, or once for the whole run.
"""

from __future__ import annotations

import random

STRATEGIES = ("fixed", "increment", "random")
SCOPES = ("image", "prompt", "batch")

# ComfyUI seeds are unsigned 32-bit-ish; keep random seeds in that range.
_RANDOM_MAX = 2**32


def seed_sequence(
    *,
    base: int,
    strategy: str = "increment",
    scope: str = "image",
    prompt_count: int,
    images_per_prompt: int,
    rng: random.Random | None = None,
) -> list[list[int]]:
    """Return the seeds as ``seeds[prompt_index][image_index]``."""
    if strategy not in STRATEGIES:
        raise ValueError(f"strategy must be one of {', '.join(STRATEGIES)}")
    if scope not in SCOPES:
        raise ValueError(f"scope must be one of {', '.join(SCOPES)}")
    rng = rng or random.Random(base)

    counter = 0

    def draw() -> int:
        nonlocal counter
        if strategy == "fixed":
            return base
        if strategy == "increment":
            value = base + counter
            counter += 1
            return value
        value = rng.randrange(_RANDOM_MAX)
        counter += 1
        return value

    batch_seed = draw() if scope == "batch" else None

    seeds: list[list[int]] = []
    for _ in range(prompt_count):
        prompt_seed = draw() if scope == "prompt" else None
        row: list[int] = []
        for _ in range(images_per_prompt):
            if scope == "image":
                row.append(draw())
            elif scope == "prompt":
                row.append(prompt_seed)  # type: ignore[arg-type]
            else:
                row.append(batch_seed)  # type: ignore[arg-type]
        seeds.append(row)
    return seeds
