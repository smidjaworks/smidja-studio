"""The store: one writer per path, revs, retries answered once, hand edits noticed."""

from __future__ import annotations

import asyncio
import json
import threading

import pytest

from workbench_sync import Batch, ChangeBus, DocStore, OpError, Shape


def _clean(doc: dict) -> dict:
    """Like a host's: keeps the collections, drops an edge to nothing."""
    items = [i for i in doc.get("items", []) if isinstance(i, dict)]
    ids = {i["id"] for i in items}
    edges = [e for e in doc.get("edges", []) if e.get("from") in ids]
    return {"items": items, "edges": edges}


SHAPE = Shape(("items", "edges"), _clean)


def _put(entity_id: str, **fields) -> dict:
    return {"op": "put", "coll": "items", "id": entity_id, "entity": {"id": entity_id, **fields}}


@pytest.fixture
def bus():
    return ChangeBus()


@pytest.fixture
def store(bus):
    return DocStore(bus)


def test_a_document_never_written_is_empty_at_rev_0(store, tmp_path):
    assert store.read("b/1", tmp_path / "b.json", SHAPE) == ({"items": [], "edges": []}, 0)


def test_each_change_raises_the_rev_and_is_told(store, bus, tmp_path):
    path = tmp_path / "b.json"
    first = store.apply("b/1", path, SHAPE, Batch([_put("a")], "tab", 1))
    second = store.apply("b/1", path, SHAPE, Batch([_put("b")], "tab", 2))
    assert (first.rev, second.rev) == (1, 2)
    assert json.loads(path.read_text(encoding="utf-8"))["rev"] == 2
    assert [(e["doc"], e["rev"], e["client"], e["batch"]) for e in bus.since(0)] == [
        ("b/1", 1, "tab", 1),
        ("b/1", 2, "tab", 2),
    ]


def test_a_change_that_changes_nothing_keeps_the_rev_and_tells_no_one(store, bus, tmp_path):
    path = tmp_path / "b.json"
    store.apply("b/1", path, SHAPE, Batch([_put("a")]))
    again = store.apply("b/1", path, SHAPE, Batch([_put("a")]))
    assert again.rev == 1
    assert len(bus.since(0)) == 1


def test_the_host_cleans_what_lands(store, tmp_path):
    path = tmp_path / "b.json"
    store.apply(
        "b/1",
        path,
        SHAPE,
        Batch([_put("a"), {"op": "put", "coll": "edges", "id": "e", "entity": {"from": "a"}}]),
    )
    done = store.apply("b/1", path, SHAPE, Batch([{"op": "drop", "coll": "items", "id": "a"}]))
    assert done.doc == {"items": [], "edges": []}


def test_a_batch_sent_again_is_answered_not_applied_twice(store, bus, tmp_path):
    path = tmp_path / "b.json"
    store.apply("b/1", path, SHAPE, Batch([_put("a", n=1)], "tab", 7))
    store.apply(
        "b/1",
        path,
        SHAPE,
        Batch([{"op": "set", "coll": "items", "id": "a", "fields": {"n": 2}}], "other", 1),
    )
    again = store.apply("b/1", path, SHAPE, Batch([_put("a", n=1)], "tab", 7))
    assert again.repeated
    assert again.doc["items"] == [{"id": "a", "n": 2}]
    assert len(bus.since(0)) == 2


def test_bad_changes_are_refused_before_anything_is_written(store, tmp_path):
    path = tmp_path / "b.json"
    with pytest.raises(OpError):
        store.apply("b/1", path, SHAPE, Batch([{"op": "nope"}]))
    assert not path.exists()


def test_writers_on_many_threads_lose_nothing(tmp_path):
    store = DocStore(ChangeBus())
    path = tmp_path / "b.json"

    def write(n: int) -> None:
        for k in range(10):
            # Each thread through its own store-held lock, as requests do.
            store.apply("b/1", path, SHAPE, Batch([_put(f"t{n}-{k}")], f"t{n}", k))

    threads = [threading.Thread(target=write, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    doc, rev = store.read("b/1", path, SHAPE)
    assert len(doc["items"]) == 80
    assert rev == 80


def test_a_hand_edit_is_taken_and_told(store, bus, tmp_path):
    path = tmp_path / "b.json"
    store.apply("b/1", path, SHAPE, Batch([_put("a")]))
    path.write_text(
        json.dumps({"items": [{"id": "hand"}], "edges": [], "rev": 1}), encoding="utf-8"
    )
    doc, rev = store.read("b/1", path, SHAPE)
    assert doc["items"] == [{"id": "hand"}]
    assert rev == 2
    assert bus.since(1)[0]["rev"] == 2


def test_a_scope_named_is_told_on_every_event_of_the_change(store, bus, tmp_path):
    path = tmp_path / "b.json"
    store.apply("b/1", path, SHAPE, Batch([_put("a")]), scope="fox")
    store.replace("b/1", path, SHAPE, {"items": [], "edges": []}, scope="fox")
    store.apply("b/1", tmp_path / "c.json", SHAPE, Batch([_put("a")]))
    path.write_text(json.dumps({"items": [{"id": "hand"}], "edges": []}), encoding="utf-8")
    store.read("b/1", path, SHAPE, scope="fox")
    assert [e.get("scope") for e in bus.since(0)] == ["fox", "fox", None, "fox"]


def test_a_broken_file_is_set_aside_and_reads_empty(store, tmp_path):
    path = tmp_path / "b.json"
    path.write_text("{not json", encoding="utf-8")
    assert store.read("b/1", path, SHAPE) == ({"items": [], "edges": []}, 0)
    assert list(tmp_path.glob("b.json.corrupt-*"))


def test_replace_writes_the_document_whole(store, tmp_path):
    path = tmp_path / "b.json"
    store.apply("b/1", path, SHAPE, Batch([_put("a")]))
    done = store.replace("b/1", path, SHAPE, {"items": [{"id": "z"}], "edges": []})
    assert (done.doc["items"], done.rev) == ([{"id": "z"}], 2)


def test_the_bus_says_when_a_listener_missed_events():
    bus = ChangeBus(keep=3)
    for n in range(5):
        bus.publish({"kind": "doc", "n": n})
    assert [e["n"] for e in bus.since(2)] == [2, 3, 4]
    assert bus.since(1) is None
    assert bus.since(99) is None
    assert bus.since(5) == []


def test_a_listener_wakes_on_an_event_from_another_thread():
    bus = ChangeBus()

    async def listen():
        threading.Timer(0.05, lambda: bus.publish({"kind": "doc"})).start()
        return await bus.wait(0, timeout=5)

    got = asyncio.run(listen())
    assert [e["seq"] for e in got] == [1]


def test_a_quiet_wait_ends_empty():
    assert asyncio.run(ChangeBus().wait(0, timeout=0.01)) == []
