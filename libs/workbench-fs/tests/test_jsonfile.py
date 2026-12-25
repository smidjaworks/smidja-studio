import threading

import pytest

from workbench_fs import JsonFile, read_json, write_atomic


def test_a_list_written_comes_back_as_it_was(tmp_path):
    path = tmp_path / "nested" / "items.json"
    JsonFile(path, list).write([{"a": 1}, "b"])
    assert JsonFile(path, list).read() == [{"a": 1}, "b"]


@pytest.mark.parametrize("text", [None, "", "  \n"])
def test_a_file_that_is_missing_or_empty_reads_as_an_empty_list(tmp_path, text):
    path = tmp_path / "items.json"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    assert JsonFile(path, list).read() == []
    assert [p.name for p in tmp_path.iterdir()] == ([] if text is None else ["items.json"])


@pytest.mark.parametrize("text", ['{"a": 1}', "not json", '[{"a": 1}, '])
def test_a_file_that_is_not_a_list_is_set_aside_not_written_over(tmp_path, text):
    path = tmp_path / "items.json"
    path.write_text(text, encoding="utf-8")

    assert JsonFile(path, list).read() == []

    assert not path.exists()
    (kept,) = tmp_path.iterdir()
    assert kept.name.startswith("items.json.corrupt-")
    assert kept.read_text(encoding="utf-8") == text
    # The next write starts a file of its own and leaves the kept one alone.
    JsonFile(path, list).write(["new"])
    assert JsonFile(path, list).read() == ["new"]
    assert kept.exists()


def test_a_file_that_cannot_be_read_raises_rather_than_reading_as_empty(tmp_path):
    path = tmp_path / "items.json"
    path.mkdir()  # reading a directory fails with a permission or is-a-directory error
    with pytest.raises(OSError):
        JsonFile(path, list).read()


def test_racing_writers_leave_one_whole_file_and_no_temp_files(tmp_path):
    path = tmp_path / "items.json"
    texts = [str(n) * 2000 for n in range(8)]
    threads = [threading.Thread(target=write_atomic, args=(path, text)) for text in texts]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert path.read_text(encoding="utf-8") in texts
    assert [p.name for p in tmp_path.iterdir()] == ["items.json"]


@pytest.mark.parametrize("kind", [dict, list])
def test_a_json_file_round_trips_and_reads_empty_when_missing(tmp_path, kind):
    file = JsonFile(tmp_path / "x" / "state.json", kind)
    assert file.read() == kind()
    value = {"a": 1} if kind is dict else [1, 2]
    file.write(value)
    assert file.read() == value


@pytest.mark.parametrize(
    ("kind", "text"),
    [(dict, "[1]"), (dict, "not json"), (list, '{"a": 1}'), (list, "[1, ")],
)
def test_a_json_file_of_the_wrong_shape_is_set_aside(tmp_path, kind, text):
    path = tmp_path / "state.json"
    path.write_text(text, encoding="utf-8")
    assert JsonFile(path, kind).read() == kind()
    assert not path.exists()
    assert len(list(tmp_path.glob("state.json.corrupt-*"))) == 1


@pytest.mark.parametrize(
    ("kind", "text"),
    [(dict, "[1]"), (dict, "not json"), (list, '{"a": 1}'), (list, "[1, "), (dict, None)],
)
def test_a_lenient_read_answers_empty_and_leaves_the_file_be(tmp_path, kind, text):
    path = tmp_path / "state.json"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    assert read_json(path, kind) == kind()
    assert path.exists() == (text is not None)
    assert not list(tmp_path.glob("*.corrupt-*"))


def test_a_lenient_read_answers_what_the_file_holds(tmp_path):
    path = tmp_path / "state.json"
    path.write_text('{"a": [1]}', encoding="utf-8")
    assert read_json(path) == {"a": [1]}


def test_updates_from_many_threads_are_not_lost(tmp_path):
    file = JsonFile(tmp_path / "counts.json", dict)

    def bump():
        for _ in range(20):
            file.update(lambda d: {**d, "n": d.get("n", 0) + 1})

    threads = [threading.Thread(target=bump) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert file.read() == {"n": 100}


def test_two_files_of_one_path_share_its_lock_so_no_update_is_lost(tmp_path):
    path = tmp_path / "counts.json"

    def add(who):
        for n in range(40):
            JsonFile(path, dict).update(lambda held, key=f"{who}{n}": {**held, key: True})

    threads = [threading.Thread(target=add, args=(who,)) for who in "ab"]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(JsonFile(path, dict).read()) == 80
    assert JsonFile(path).lock is JsonFile(tmp_path / "x" / ".." / "counts.json").lock


def test_reads_while_the_file_is_replaced_neither_fail_nor_make_a_write_fail(tmp_path):
    # On Windows a reader held the file open the usual way, so a replace of it was refused
    # (and retried, and failed), and a reader that came during a replace was refused.
    file = JsonFile(tmp_path / "recipe.json", dict)
    file.write({"n": 0})
    done = threading.Event()
    failures = []

    def read():
        while not done.is_set():
            try:
                assert "n" in file.read()
            except Exception as error:  # noqa: BLE001 -- any failure is the finding
                failures.append(repr(error))

    readers = [threading.Thread(target=read) for _ in range(3)]
    for reader in readers:
        reader.start()
    try:
        for n in range(1, 101):
            file.write({"n": n, "pad": "x" * 2000})
    except Exception as error:  # noqa: BLE001
        failures.append(repr(error))
    finally:
        done.set()
        for reader in readers:
            reader.join()
    assert failures == []
    assert file.read()["n"] == 100
    assert [p.name for p in tmp_path.iterdir()] == ["recipe.json"]
