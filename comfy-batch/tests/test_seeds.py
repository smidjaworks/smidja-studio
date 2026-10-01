import random

import pytest

from comfy_batch.seeds import seed_sequence


def test_fixed_gives_the_base_seed_everywhere():
    seeds = seed_sequence(
        base=7, strategy="fixed", scope="image", prompt_count=2, images_per_prompt=2
    )
    assert seeds == [[7, 7], [7, 7]]


def test_increment_per_image_counts_up_across_the_whole_batch():
    seeds = seed_sequence(
        base=100, strategy="increment", scope="image", prompt_count=2, images_per_prompt=2
    )
    assert seeds == [[100, 101], [102, 103]]


def test_increment_per_prompt_shares_a_seed_within_a_prompt():
    seeds = seed_sequence(
        base=0, strategy="increment", scope="prompt", prompt_count=3, images_per_prompt=2
    )
    assert seeds == [[0, 0], [1, 1], [2, 2]]


def test_batch_scope_uses_one_seed_for_everything():
    seeds = seed_sequence(
        base=5, strategy="increment", scope="batch", prompt_count=2, images_per_prompt=2
    )
    assert seeds == [[5, 5], [5, 5]]


def test_random_is_reproducible_for_a_given_base():
    kwargs = dict(base=42, strategy="random", scope="image", prompt_count=2, images_per_prompt=2)
    first = seed_sequence(rng=random.Random(42), **kwargs)
    second = seed_sequence(rng=random.Random(42), **kwargs)
    assert first == second
    assert all(0 <= s < 2**32 for row in first for s in row)


def test_a_bad_strategy_or_scope_is_refused():
    with pytest.raises(ValueError, match="strategy"):
        seed_sequence(base=0, strategy="nope", scope="image", prompt_count=1, images_per_prompt=1)
    with pytest.raises(ValueError, match="scope"):
        seed_sequence(base=0, strategy="fixed", scope="nope", prompt_count=1, images_per_prompt=1)
