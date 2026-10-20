import threading

import pytest

from workbench_core import JsonFile, read_list, write_atomic, write_list


def test_a_list_written_comes_back_as_it_was(tmp_path):
    path = tmp_path / "nested" / "items.json"
    write_list(path, [{"a": 1}, "b"])
    assert read_list(path) == [{"a": 1}, "b"]


@pytest.mark.parametrize("text", [None, "", "  \n"])
def test_a_file_that_is_missing_or_empty_reads_as_an_empty_list(tmp_path, text):
    path = tmp_path / "items.json"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    assert read_list(path) == []
    assert [p.name for p in tmp_path.iterdir()] == ([] if text is None else ["items.json"])


@pytest.mark.parametrize("text", ['{"a": 1}', "not json", '[{"a": 1}, '])
def test_a_file_that_is_not_a_list_is_set_aside_not_written_over(tmp_path, text):
    path = tmp_path / "items.json"
    path.write_text(text, encoding="utf-8")

    assert read_list(path) == []

    assert not path.exists()
    (kept,) = tmp_path.iterdir()
    assert kept.name.startswith("items.json.corrupt-")
    assert kept.read_text(encoding="utf-8") == text
    # The next write starts a file of its own and leaves the kept one alone.
    write_list(path, ["new"])
    assert read_list(path) == ["new"]
    assert kept.exists()


def test_a_file_that_cannot_be_read_raises_rather_than_reading_as_empty(tmp_path):
    path = tmp_path / "items.json"
    path.mkdir()  # reading a directory fails with a permission or is-a-directory error
    with pytest.raises(OSError):
        read_list(path)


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
