import threading

from workbench_core import read_list, write_atomic, write_list


def test_a_list_written_comes_back_as_it_was(tmp_path):
    path = tmp_path / "nested" / "items.json"
    write_list(path, [{"a": 1}, "b"])
    assert read_list(path) == [{"a": 1}, "b"]


def test_a_missing_file_reads_as_an_empty_list(tmp_path):
    assert read_list(tmp_path / "none.json") == []


def test_a_file_that_is_not_a_list_reads_as_an_empty_list(tmp_path):
    path = tmp_path / "items.json"
    path.write_text('{"a": 1}', encoding="utf-8")
    assert read_list(path) == []


def test_a_file_that_is_not_json_reads_as_an_empty_list(tmp_path):
    path = tmp_path / "items.json"
    path.write_text("not json", encoding="utf-8")
    assert read_list(path) == []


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
