"""The gallery thumbnail cache: hits, misses, and eviction order."""

from __future__ import annotations

from sprite_workbench.services.thumbs_cache import ThumbCache


def test_a_key_that_was_put_can_be_got():
    cache = ThumbCache()
    cache.put(("entry", 1, 200), b"jpeg bytes")
    assert cache.get(("entry", 1, 200)) == b"jpeg bytes"


def test_a_new_mtime_on_the_same_file_misses():
    cache = ThumbCache()
    cache.put(("entry", 1, 200), b"stale")
    assert cache.get(("entry", 1, 200)) == b"stale"
    assert cache.get(("entry", 2, 200)) is None


def test_the_least_recently_used_entry_is_the_one_evicted():
    cache = ThumbCache(capacity=2)
    cache.put(("a", 1, 200), b"a")
    cache.put(("b", 1, 200), b"b")
    cache.get(("a", 1, 200))  # a becomes the most recently used
    cache.put(("c", 1, 200), b"c")  # so b is what goes
    assert cache.get(("a", 1, 200)) == b"a"
    assert cache.get(("b", 1, 200)) is None
    assert cache.get(("c", 1, 200)) == b"c"


def test_a_key_that_was_never_put_misses():
    cache = ThumbCache()
    assert cache.get(("nobody", 1, 200)) is None
