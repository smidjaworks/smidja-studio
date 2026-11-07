"""The thumbnail cache: in memory, and on disk in the game that holds the picture."""

from pathlib import Path

from asset_workbench.services.thumbs_cache import ThumbCache, folder_for, key_name

KEY = ("thumb|x", 123, 200)


def picture(folder: Path) -> Path:
    file = folder / "renders" / "a.png"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"png")
    return file


def test_a_thumbnail_outlives_the_server_in_the_game_that_holds_its_picture(tmp_path):
    game, home = tmp_path / "forest", tmp_path / "home"
    (game / ".asset-workbench").mkdir(parents=True)
    source = picture(game)

    ThumbCache(home=home).put(KEY, b"jpeg", source)

    name = key_name(KEY)
    assert (game / ".asset-workbench" / "thumbs" / name[:2] / name).read_bytes() == b"jpeg"
    assert ThumbCache(home=home).get(KEY, source) == b"jpeg"  # a fresh run, an empty memory
    assert not (home / "thumbs").exists()


def test_a_picture_in_no_game_keeps_its_thumbnail_in_the_home(tmp_path):
    source, home = picture(tmp_path / "loose"), tmp_path / "home"

    assert folder_for(source, home) == home / "thumbs"


def test_another_modified_time_or_width_is_another_thumbnail(tmp_path):
    cache, source = ThumbCache(home=tmp_path / "home"), picture(tmp_path / "loose")
    cache.put(KEY, b"old", source)

    assert ThumbCache(home=tmp_path / "home").get(("thumb|x", 124, 200), source) is None
    assert ThumbCache(home=tmp_path / "home").get(("thumb|x", 123, 320), source) is None


def test_an_emptied_file_is_made_again_rather_than_served(tmp_path):
    home, source = tmp_path / "home", picture(tmp_path / "loose")
    ThumbCache(home=home).put(KEY, b"jpeg", source)
    name = key_name(KEY)
    (home / "thumbs" / name[:2] / name).write_bytes(b"")

    assert ThumbCache(home=home).get(KEY, source) is None


def test_without_a_home_nothing_is_written_and_memory_still_holds_it(tmp_path):
    cache, source = ThumbCache(), picture(tmp_path / "loose")
    cache.put(KEY, b"jpeg", source)

    assert cache.get(KEY, source) == b"jpeg"
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == [source]


def test_memory_drops_the_least_recently_used(tmp_path):
    cache = ThumbCache(capacity=2)
    cache.put(("a", 0, 0), b"a")
    cache.put(("b", 0, 0), b"b")
    cache.get(("a", 0, 0))
    cache.put(("c", 0, 0), b"c")

    assert cache.get(("b", 0, 0)) is None
    assert cache.get(("a", 0, 0)) == b"a"
