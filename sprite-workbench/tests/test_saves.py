"""The save flow on its own: repeatable saves and the activity log."""

from __future__ import annotations

from pathlib import Path

import pytest

from sprite_workbench import EventLog, SaveFlow, Workbench
from sprite_workbench.events import MAX_EVENTS
from sprite_workbench.services.gallery_service import GalleryService
from sprite_workbench.services.registry import Registry
from sprite_workbench.services.settings_service import SettingsService

from conftest import runs_of_frames


class Sink:
    """What a host's log looks like to the flow: something that records."""

    def __init__(self) -> None:
        self.events: list[tuple[str, dict]] = []

    def record(self, kind: str, **detail: object) -> None:
        self.events.append((kind, detail))


@pytest.fixture()
def workbench(tmp_path: Path) -> Workbench:
    folder = tmp_path / "capture"
    folder.mkdir()
    runs_of_frames(folder, seeds=[1, 2], per_run=3)
    return Workbench(folder, output_root=tmp_path / "out")


def make_flow(tmp_path: Path, events=None) -> SaveFlow:
    settings = SettingsService(tmp_path / "settings.json")
    registry = Registry(tmp_path / "projects.json")
    gallery = GalleryService(settings, tmp_path / "library.json")
    return SaveFlow(registry, gallery, settings, None, events=events)


def test_a_second_pick_save_is_refused_unless_it_says_to_overwrite(workbench, tmp_path):
    flow = make_flow(tmp_path)
    flow.pick(workbench, [0, 1])

    with pytest.raises(FileExistsError):
        flow.pick(workbench, [0, 1])

    result = flow.pick(workbench, [0], overwrite=True)

    assert result["written"] == 1
    # The stage's own setting is untouched: the next plain save refuses again.
    assert workbench.pick.force is False
    with pytest.raises(FileExistsError):
        flow.pick(workbench, [0])


def test_a_second_pack_and_animate_save_overwrite_only_when_told(workbench, tmp_path):
    flow = make_flow(tmp_path)
    flow.pack(workbench, {})
    flow.animate(workbench, {})

    with pytest.raises(FileExistsError):
        flow.pack(workbench, {})
    with pytest.raises(FileExistsError):
        flow.animate(workbench, {})

    assert flow.pack(workbench, {}, overwrite=True)["output"]
    assert flow.animate(workbench, {}, overwrite=True)["output"]


def test_every_save_is_recorded_in_the_log_it_is_given(workbench, tmp_path):
    sink = Sink()
    flow = make_flow(tmp_path, events=lambda _workbench: sink)

    flow.pick(workbench, [0, 1, 2])
    flow.edit(workbench, None)
    flow.pack(workbench, {})
    flow.animate(workbench, {})

    assert [kind for kind, _ in sink.events] == ["picked", "cutout", "packed", "animated"]
    assert sink.events[0][1] == {"count": 3}
    assert sink.events[2][1]["name"].endswith(".png")


def test_without_a_log_saves_still_work(workbench, tmp_path):
    flow = make_flow(tmp_path)

    assert flow.pick(workbench, [0])["written"] == 1


def test_the_event_log_lists_newest_first_and_stays_bounded(tmp_path):
    log = EventLog(tmp_path)

    for count in range(MAX_EVENTS + 5):
        log.record("picked", count=count)

    recent = log.recent(3)
    assert [event["count"] for event in recent] == [
        MAX_EVENTS + 4,
        MAX_EVENTS + 3,
        MAX_EVENTS + 2,
    ]
    assert len(log.recent(MAX_EVENTS * 2)) == MAX_EVENTS
    assert recent[0]["at"]


def test_a_pack_save_reports_its_exports_and_writes_them_again_beside_the_library_copy(workbench, tmp_path):
    flow = make_flow(tmp_path)
    library = tmp_path / "library"
    library.mkdir()
    flow._settings.update({"library_path": str(library)})

    result = flow.pack(workbench, {"exports": ["godot", "aseprite"], "fps": 10})

    output = Path(result["output"])
    assert [Path(e["file"]).name for e in result["exports"]] == [
        output.stem + ".tres",
        output.stem + ".aseprite.json",
    ]
    copy = Path(result["library_copy"])
    tres = copy.with_suffix(".tres").read_text(encoding="utf-8")
    # The copy is renamed <project>-<sheet>, and its export names that file.
    assert f'path="{copy.name}"' in tres
    assert copy.with_suffix(".aseprite.json").is_file()
