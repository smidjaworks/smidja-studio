from background_remover.images import natural_key


def test_natural_key_breaks_a_case_tie_on_the_exact_name():
    # Names that differ only by case keep one order on every system and file system.
    names = ["walk_2.png", "walk_1.png", "Walk_1.png"]
    want = ["Walk_1.png", "walk_1.png", "walk_2.png"]
    assert sorted(names, key=natural_key) == want
    assert sorted(["Walk_1.png", "walk_2.png", "walk_1.png"], key=natural_key) == want
