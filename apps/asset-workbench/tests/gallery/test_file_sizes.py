"""File sizes: recorded as a file enters the gallery or the library, filled in for older ones."""

import json
import threading

import pytest
from conftest import WORKFLOW, FakeComfyClient
from PIL import Image

from asset_workbench import gallery
from asset_workbench.features.make.generate_stage import GenerateStage
from asset_workbench.services.catalog_database import CatalogDatabase
from asset_workbench.services.file_facts import SizeBackfill, file_facts
from asset_workbench.services.gallery_service import GalleryService


@pytest.fixture
def db(tmp_path):
    database = CatalogDatabase(tmp_path / "catalog.sqlite3")
    yield database
    database.close()


def _picture(path, size=(12, 7)):
    Image.new("RGB", size, (200, 10, 10)).save(path)
    return path


def test_the_facts_of_a_picture_a_clip_and_a_missing_file(tmp_path):
    picture = _picture(tmp_path / "fox.png")
    clip = tmp_path / "walk.mp4"
    clip.write_bytes(b"not really a clip")

    assert file_facts(picture) == {"file_size": picture.stat().st_size, "width": 12, "height": 7}
    assert file_facts(clip) == {"file_size": 17}
    assert file_facts(tmp_path / "gone.png") == {}
    assert file_facts("") == {}  # not the folder it is run from


def test_a_kept_render_records_its_size_in_the_library(tmp_path, db):
    service = GalleryService(db)
    picture = _picture(tmp_path / "fox.png")

    service.append([gallery.make_entry({"prompt": "a fox"}, picture, project_label="demo")])

    entry = service.annotated_entries()[0]
    assert entry["file_size"] == picture.stat().st_size
    assert (entry["width"], entry["height"]) == (12, 7)


def test_a_held_render_records_its_size_and_the_pictures_own_width_and_height(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    workflow = tmp_path / "flux.json"
    workflow.write_text(json.dumps(WORKFLOW), encoding="utf-8")
    stage.queue(
        FakeComfyClient(),
        workflow_path=workflow,
        prompts=["a red fox"],
        size=None,  # nothing set: the workflow's size is wired, so only the file can say
        seed=0,
        seed_strategy="increment",
        seed_scope="image",
        images_per_prompt=1,
        node_map_overrides=None,
    )

    image = stage.images[0]
    assert image["file_size"] > 0
    assert (image["params"]["width"], image["params"]["height"]) == (1, 1)
    # and the index keeps it for the next start
    assert GenerateStage(tmp_path / "project").images[0]["file_size"] == image["file_size"]


def test_the_backfill_fills_the_library_and_passes_over_a_file_that_is_gone(tmp_path, db):
    service = GalleryService(db)
    picture = _picture(tmp_path / "fox.png")
    clip = tmp_path / "walk.mp4"
    clip.write_bytes(b"clip")
    # As saved before sizes were recorded: no file_size, no width.
    service.append(
        [
            {"id": "a1", "file": str(picture), "prompt": "fox"},
            {"id": "b2", "file": str(tmp_path / "gone.png")},
            {"id": "c3", "file": str(clip), "kind": "clip"},
            {"id": "d4", "file": str(picture.with_name("kept.png")), "file_size": 5, "width": 3},
        ]
    )

    seen = SizeBackfill(batch=2, rest=0).run("library", service.fill_sizes)

    assert seen == 3  # the one already sized is not looked at
    assert service.entry("a1")["file_size"] == picture.stat().st_size
    assert (service.entry("a1")["width"], service.entry("a1")["height"]) == (12, 7)
    assert service.entry("a1")["prompt"] == "fox"
    assert "file_size" not in service.entry("b2")
    assert service.entry("c3")["file_size"] == 4
    assert "width" not in service.entry("c3")
    assert service.entry("d4")["file_size"] == 5
    # Run again (the next start): nothing is left but the missing file, looked at once more.
    assert SizeBackfill(rest=0).run("library", service.fill_sizes) == 1


def test_the_backfill_keeps_a_size_the_entry_already_holds(tmp_path, db):
    service = GalleryService(db)
    picture = _picture(tmp_path / "sheet.png")
    service.append([{"id": "s1", "file": str(picture), "kind": "sheet", "width": 99, "height": 9}])

    SizeBackfill(rest=0).run("library", service.fill_sizes)

    entry = service.entry("s1")
    assert entry["file_size"] == picture.stat().st_size
    assert (entry["width"], entry["height"]) == (99, 9)


def test_the_backfill_fills_held_renders_and_their_index(tmp_path):
    folder = tmp_path / "project"
    renders = folder / "renders" / "run-1"
    renders.mkdir(parents=True)
    picture = _picture(renders / "fox.png")
    stage = GenerateStage(folder)
    # Held before sizes were recorded: params without a width, no file_size.
    stage.index_file.write(
        [
            {
                "id": "r1",
                "file": "renders/run-1/fox.png",
                "media": "image",
                "params": {"width": None},
            },
            {"id": "r2", "file": "renders/run-1/song.wav", "media": "audio", "params": {}},
        ]
    )
    (renders / "song.wav").write_bytes(b"RIFF")
    stage = GenerateStage(folder)

    assert SizeBackfill(rest=0).run("renders", stage.fill_sizes) == 2

    fox = stage.image("r1")
    assert fox["file_size"] == picture.stat().st_size
    assert (fox["params"]["width"], fox["params"]["height"]) == (12, 7)
    assert stage.image("r2")["file_size"] == 4
    again = GenerateStage(folder)
    assert again.image("r1")["file_size"] == picture.stat().st_size
    assert SizeBackfill(rest=0).run("renders", again.fill_sizes) == 0


def test_a_backfill_starts_once_per_key_and_stops_with_the_server(tmp_path):
    backfill = SizeBackfill(rest=0)
    release = threading.Event()
    calls = []

    def fill(limit, tried):
        calls.append(limit)
        release.wait(5)
        return 0

    assert backfill.start("library x", fill) is True
    assert backfill.start("library x", fill) is False
    release.set()
    backfill.stop()
    assert calls == [50]
    assert backfill.start("library y", fill) is False  # stopping: nothing new starts


def test_a_failing_fill_is_logged_and_ends_its_job(tmp_path, caplog):
    def fill(limit, tried):
        raise OSError("the disk went away")

    assert SizeBackfill(rest=0).run("library x", fill) == 0
    assert "filling in file sizes for library x stopped" in caplog.text
