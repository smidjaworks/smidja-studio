"""Frame sets: renders copied into a folder the build stages read."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import make_folder
from PIL import Image

from asset_workbench import frameset


def make_render(folder: Path, render_id: str, *, seed: int, index: int, size=(8, 8), tags=()):
    path = folder / "renders" / f"{render_id}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (seed % 255, 0, 0)).save(path)
    return {
        "id": render_id,
        "file": str(path),
        "seed": seed,
        "prompt": f"a deer, pose {index}",
        "prompt_index": index,
        "starred": index == 0,
        "tags": list(tags),
    }


@pytest.fixture()
def renders(tmp_path: Path) -> list[dict]:
    return [
        make_render(tmp_path, "c", seed=30, index=2, tags=["walk"]),
        make_render(tmp_path, "a", seed=10, index=0),
        make_render(tmp_path, "b", seed=20, index=1),
    ]


def test_a_set_copies_the_renders_and_remembers_where_each_came_from(tmp_path, renders):
    built = frameset.build_set(tmp_path, renders, "deer-walk", order="prompt")

    folder = tmp_path / "frames" / "deer-walk"
    assert sorted(p.name for p in folder.iterdir()) == [
        "frame_000.png",
        "frame_001.png",
        "frame_002.png",
        "frameset.json",
    ]
    assert [f["render_id"] for f in built["frames"]] == ["a", "b", "c"]
    # A frame's tags are its render's, read when it is packed: the manifest keeps none.
    assert all("tags" not in frame for frame in built["frames"])
    assert built["frames"][0]["starred"] is True
    assert json.loads((folder / "frameset.json").read_text())["name"] == "deer-walk"
    # The renders themselves are untouched.
    assert all(Path(r["file"]).is_file() for r in renders)


def test_order_by_seed_and_as_given(tmp_path, renders):
    by_seed = frameset.build_set(tmp_path, renders, "by-seed", order="seed")
    as_given = frameset.build_set(tmp_path, renders, "as-given", order="given")

    assert [f["seed"] for f in by_seed["frames"]] == [10, 20, 30]
    assert [f["seed"] for f in as_given["frames"]] == [30, 10, 20]


def test_a_name_already_used_is_refused_by_default(tmp_path, renders):
    frameset.build_set(tmp_path, renders, "deer")

    with pytest.raises(FileExistsError):
        frameset.build_set(tmp_path, renders, "deer")


def test_add_appends_new_renders_and_skips_ones_the_set_holds(tmp_path, renders):
    frameset.build_set(tmp_path, renders[:2], "deer")
    more = [renders[1], make_render(tmp_path, "d", seed=40, index=3)]

    built = frameset.build_set(tmp_path, more, "deer", mode="add")

    assert [f["render_id"] for f in built["frames"]] == ["c", "a", "d"]
    assert built["frames"][2]["file"] == "frame_002.png"
    assert any("already in the set" in note for note in built["notes"])
    with pytest.raises(ValueError, match="already in the set"):
        frameset.build_set(tmp_path, more[:1], "deer", mode="add")


def test_replace_swaps_the_whole_set_and_leaves_no_debris(tmp_path, renders):
    frameset.build_set(tmp_path, renders, "deer")

    built = frameset.build_set(tmp_path, renders[:1], "deer", mode="replace")

    assert [f["render_id"] for f in built["frames"]] == ["c"]
    assert sorted(p.name for p in (tmp_path / "frames").iterdir()) == ["deer"]
    assert len(list((tmp_path / "frames" / "deer").glob("frame_*"))) == 1


def test_a_failed_build_changes_nothing(tmp_path, renders):
    frameset.build_set(tmp_path, renders, "deer")
    bad = {**renders[0], "id": "x", "file": str(tmp_path / "gone.png")}

    with pytest.raises(OSError):
        frameset.build_set(tmp_path, [bad], "deer", mode="replace")

    assert [f["render_id"] for f in frameset.read_set(tmp_path, "deer")["frames"]] == [
        "c",
        "a",
        "b",
    ]
    assert sorted(p.name for p in (tmp_path / "frames").iterdir()) == ["deer"]


def test_frames_of_different_sizes_are_noted_not_changed(tmp_path):
    renders = [
        make_render(tmp_path, "a", seed=1, index=0, size=(8, 8)),
        make_render(tmp_path, "b", seed=2, index=1, size=(8, 8)),
        make_render(tmp_path, "c", seed=3, index=2, size=(6, 10)),
    ]

    built = frameset.build_set(tmp_path, renders, "deer")

    assert any("1 of 3 frames differ in size" in note for note in built["notes"])
    assert built["frames"][2]["size"] == [6, 10]


@pytest.mark.parametrize(
    "name",
    [
        "",
        " ",
        "../out",
        "a/b",
        ".hidden",
        "x" * 65,
        "deer.building",
        "deer.replaced",
        "deer.extracting",
        "deer.",
        "NUL",
        "com1.x",  # staging folders, devices
    ],
)
def test_a_name_that_is_not_a_safe_folder_name_is_refused(tmp_path, renders, name):
    with pytest.raises(ValueError, match="set name"):
        frameset.build_set(tmp_path, renders, name)


@pytest.mark.parametrize(
    "chosen, options, message",
    [
        (False, {}, "at least one"),
        (True, {"order": "sideways"}, "order"),
        (True, {"mode": "merge"}, "mode"),
    ],
)
def test_nothing_chosen_and_bad_options_are_refused(tmp_path, renders, chosen, options, message):
    with pytest.raises(ValueError, match=message):
        frameset.build_set(tmp_path, renders if chosen else [], "deer", **options)
    assert not (tmp_path / "frames").exists()


def test_sets_list_newest_first_and_ignore_builds_in_flight(tmp_path, renders):
    frameset.build_set(tmp_path, renders[:1], "first")
    frameset.build_set(tmp_path, renders, "second")
    (tmp_path / "frames" / "third.building").mkdir()

    names = [s["name"] for s in frameset.list_sets(tmp_path)]

    assert names == ["second", "first"]
    assert frameset.list_sets(tmp_path / "nowhere") == []
    with pytest.raises(KeyError):
        frameset.read_set(tmp_path, "missing")


def test_a_set_can_be_made_from_plain_files_with_no_renders(tmp_path):
    files = make_folder(tmp_path / "in", ["a.png", "b.png"])

    made = frameset.import_set(
        tmp_path / "project", files, "walk", source={"kind": "folder", "path": str(tmp_path / "in")}
    )

    assert [f["file"] for f in made["frames"]] == ["frame_000.png", "frame_001.png"]
    assert all(f["render_id"] is None for f in made["frames"])
    assert made["source"]["kind"] == "folder"
    assert frameset.read_set(tmp_path / "project", "walk")["source"]["kind"] == "folder"


def test_importing_into_a_taken_name_is_refused_and_add_skips_files_already_held(tmp_path):
    files = make_folder(tmp_path / "in", ["a.png", "b.png", "c.png"])
    source = {"kind": "folder", "path": str(tmp_path / "in")}
    frameset.import_set(tmp_path / "p", files[:2], "walk", source=source)

    with pytest.raises(FileExistsError):
        frameset.import_set(tmp_path / "p", files, "walk", source=source)

    added = frameset.import_set(tmp_path / "p", files, "walk", source=source, mode="add")
    assert len(added["frames"]) == 3
    assert "2 already in the set, so skipped" in added["notes"]


def test_importing_nothing_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no images"):
        frameset.import_set(tmp_path / "p", [], "walk", source={"kind": "folder", "path": "x"})


def _left_marked(folder: Path, name: str, count: int = 3) -> list[dict]:
    """Renders with one red pixel at the left edge, so a flip is easy to see."""
    out = []
    for i in range(count):
        path = folder / "renders" / f"{name}{i}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        image = Image.new("RGBA", (8, 6), (0, 0, 0, 0))
        image.putpixel((0, 1), (255, 0, 0, 255))
        image.save(path)
        out.append(
            {
                "id": f"{name}{i}",
                "file": str(path),
                "seed": i,
                "prompt": "deer",
                "prompt_index": i,
                "tags": ["walk"],
            }
        )
    return out


def test_a_mirrored_set_flips_every_frame_and_says_where_it_came_from(tmp_path):
    frameset.build_set(tmp_path, _left_marked(tmp_path, "r"), "deer-walk")
    built = frameset.mirror_set(tmp_path, "deer-walk", "deer-walk-left")

    folder = tmp_path / "frames" / "deer-walk-left"
    with Image.open(folder / "frame_000.png") as frame:
        assert frame.getpixel((7, 1)) == (255, 0, 0, 255)  # was at the left edge
        assert frame.getpixel((0, 1))[3] == 0
    assert built["source"] == {"kind": "mirror", "set": "deer-walk", "flip": "horizontal"}
    assert [f["mirrored_from"] for f in built["frames"]] == [
        f"deer-walk/frame_00{i}.png" for i in range(3)
    ]
    assert built["frames"][0]["render_id"] == "r0" and "tags" not in built["frames"][0]
    # The original is untouched.
    with Image.open(tmp_path / "frames" / "deer-walk" / "frame_000.png") as frame:
        assert frame.getpixel((0, 1)) == (255, 0, 0, 255)


def test_a_vertical_mirror_and_the_refusals(tmp_path):
    frameset.build_set(tmp_path, _left_marked(tmp_path, "r"), "deer")
    frameset.mirror_set(tmp_path, "deer", "deer-upside", flip="vertical")
    with Image.open(tmp_path / "frames" / "deer-upside" / "frame_000.png") as frame:
        assert frame.getpixel((0, 4)) == (255, 0, 0, 255)

    with pytest.raises(FileExistsError):
        frameset.mirror_set(tmp_path, "deer", "deer-upside", flip="vertical")
    frameset.mirror_set(tmp_path, "deer", "deer-upside", mode="replace")  # replace is allowed
    with pytest.raises(ValueError, match="flip must be one of"):
        frameset.mirror_set(tmp_path, "deer", "x", flip="diagonal")
    with pytest.raises(ValueError, match="a name of its own"):
        frameset.mirror_set(tmp_path, "deer", "deer")
    with pytest.raises(KeyError):
        frameset.mirror_set(tmp_path, "nope", "nope-left")
    assert not (tmp_path / "frames" / "x").exists()


def test_a_derived_set_holds_the_new_pictures_and_says_what_each_was_made_from(tmp_path):
    frameset.build_set(tmp_path, _left_marked(tmp_path, "r"), "deer")
    before = {p.name: p.read_bytes() for p in (tmp_path / "frames" / "deer").iterdir()}
    small = [(f"frame_00{i}.png", Image.new("RGBA", (4, 4), (0, 0, 255, 255))) for i in range(3)]

    built = frameset.derive_set(
        tmp_path, "deer", "deer-4", small, op="resize", detail={"size": "4x4"}
    )

    assert built["source"] == {"kind": "resize", "set": "deer", "size": "4x4"}
    assert [f["derived_from"] for f in built["frames"]] == [
        f"deer/frame_00{i}.png" for i in range(3)
    ]
    assert built["frames"][0]["render_id"] == "r0" and built["frames"][0]["size"] == [4, 4]
    with Image.open(tmp_path / "frames" / "deer-4" / "frame_000.png") as frame:
        assert frame.size == (4, 4)
    assert {p.name: p.read_bytes() for p in (tmp_path / "frames" / "deer").iterdir()} == before
    listed = {s["name"]: s for s in frameset.list_sets(tmp_path)}
    assert listed["deer-4"]["from"] == "deer" and listed["deer"]["from"] is None


def test_a_frame_s_record_is_found_by_the_name_a_version_gives_it():
    rows = [{"file": "frame_000.webp", "seed": 1}, {"file": "frame_007.webp", "seed": 7}]
    recorded = frameset.frame_records(rows)
    names = ["frame_007.webp", "frame_007.png", "003_frame_007.png", "frame_009.png", "x.png"]
    assert [recorded(name).get("seed") for name in names] == [7, 7, 7, None, None]


def test_a_set_made_of_frames_put_in_order_keeps_what_each_recorded(tmp_path):
    frameset.build_set(tmp_path, _left_marked(tmp_path, "r"), "deer")
    version = tmp_path / "versions"
    version.mkdir()
    files = [version / name for name in ("000_frame_002.png", "001_frame_000.png")]
    for file in files:
        Image.new("RGBA", (8, 6), (9, 9, 9, 255)).save(file)

    for made in (
        frameset.mirror_set(tmp_path, "deer", "deer-left", files=files),
        frameset.duplicate_set(tmp_path, "deer", "deer-copy", files=files),
        frameset.derive_set(
            tmp_path, "deer", "deer-red", [(f.name, Image.open(f)) for f in files], op="recolour"
        ),
    ):
        assert [(f["render_id"], f["seed"]) for f in made["frames"]] == [("r2", 2), ("r0", 0)]


def test_a_derived_set_refuses_its_own_name_a_taken_one_and_an_unknown_op(tmp_path):
    frameset.build_set(tmp_path, _left_marked(tmp_path, "r"), "deer")
    one = [("frame_000.png", Image.new("RGBA", (4, 4)))]
    with pytest.raises(ValueError, match="a name of its own"):
        frameset.derive_set(tmp_path, "deer", "deer", one, op="resize")
    with pytest.raises(ValueError, match="op must be one of"):
        frameset.derive_set(tmp_path, "deer", "deer-x", one, op="blur")
    frameset.derive_set(tmp_path, "deer", "deer-nobg", one, op="remove-background")
    with pytest.raises(FileExistsError):
        frameset.derive_set(tmp_path, "deer", "deer-nobg", one, op="remove-background")
    assert frameset.free_name(tmp_path, "deer-nobg") == "deer-nobg-2"
    assert frameset.free_name(tmp_path, "deer-64") == "deer-64"


def test_a_set_a_crash_left_in_replaced_comes_back_when_the_sets_are_listed(tmp_path):
    frameset.build_set(tmp_path, _left_marked(tmp_path, "r"), "deer")
    live = tmp_path / "frames" / "deer"
    # Stopped between "move the old set aside" and "move the new one in".
    live.rename(live.with_name("deer.replaced"))
    assert not live.exists()

    assert [s["name"] for s in frameset.list_sets(tmp_path)] == ["deer"]
    assert (live / "frameset.json").is_file()
    assert not live.with_name("deer.replaced").exists()


def test_builds_of_one_name_at_once_leave_one_whole_set_and_one_refusal(tmp_path):
    import threading

    renders = _left_marked(tmp_path, "r")
    outcomes: list[str] = []

    def build():
        try:
            frameset.build_set(tmp_path, renders, "deer")
            outcomes.append("built")
        except FileExistsError:
            outcomes.append("refused")

    threads = [threading.Thread(target=build) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(outcomes) == ["built", "refused", "refused", "refused"]
    assert len(frameset.read_set(tmp_path, "deer")["frames"]) == 3
    assert not any(p.suffix in (".building", ".replaced") for p in (tmp_path / "frames").iterdir())


def test_a_listing_beside_a_replace_never_breaks_it(tmp_path):
    import threading

    renders = _left_marked(tmp_path, "r")
    frameset.build_set(tmp_path, renders, "deer")
    done = threading.Event()

    def list_all():
        while not done.wait(0.002):
            frameset.list_sets(tmp_path)

    lister = threading.Thread(target=list_all)
    lister.start()
    try:
        for _ in range(25):
            frameset.build_set(tmp_path, renders, "deer", mode="replace")
    finally:
        done.set()
        lister.join()
    assert len(frameset.read_set(tmp_path, "deer")["frames"]) == 3


def test_a_listing_leaves_a_swap_at_work_alone(tmp_path):
    import threading

    frameset.build_set(tmp_path, _left_marked(tmp_path, "r"), "deer")
    live = tmp_path / "frames" / "deer"
    retired = live.with_name("deer.replaced")
    with frameset._lock_for(tmp_path):  # as the swap holds it, between its two moves
        live.rename(retired)
        listing = threading.Thread(target=frameset.list_sets, args=(tmp_path,))
        listing.start()
        listing.join()
        assert retired.is_dir() and not live.exists()
    assert [s["name"] for s in frameset.list_sets(tmp_path)] == ["deer"]


def test_a_manifest_that_is_no_object_does_not_stop_the_listing(tmp_path):
    frameset.build_set(tmp_path, _left_marked(tmp_path, "r"), "deer")
    broken = tmp_path / "frames" / "odd"
    broken.mkdir()
    (broken / "frameset.json").write_text("[]", encoding="utf-8")
    assert [s["name"] for s in frameset.list_sets(tmp_path)] == ["deer"]


def test_a_folder_opened_as_a_set_can_be_mirrored_and_its_name_becomes_a_stem(tmp_path):
    folder = tmp_path / "My Walk (final)!"
    folder.mkdir()
    for n in (2, 10, 1):
        Image.new("RGBA", (8, 8), (255, 0, 0, 255)).save(folder / f"frame_{n}.png")

    built = frameset.mirror_set(tmp_path, folder.name, "walk-left", folder=folder)

    assert [f["mirrored_from"].split("/")[1] for f in built["frames"]] == [
        "frame_1.png",
        "frame_2.png",
        "frame_10.png",
    ]
    assert built["source"]["set"] == folder.name
    stem = frameset.slug(folder.name)
    assert stem == "My Walk -final"
    assert frameset.clean_name(f"{stem}-64") == "My Walk -final-64"
    assert len(frameset.slug("x" * 200)) == 40 and frameset.slug("???") == "set"
    with pytest.raises(KeyError):
        frameset.mirror_set(tmp_path, "nope", "nope-left")


def test_a_folders_images_list_in_natural_order_and_nothing_else(tmp_path):
    for name in ("frame_10.png", "frame_2.png", "Frame_1.jpg", "notes.txt"):
        (tmp_path / name).write_bytes(b"")
    (tmp_path / "frame_3.png").mkdir()
    assert [f.name for f in frameset.image_files(tmp_path)] == [
        "Frame_1.jpg",
        "frame_2.png",
        "frame_10.png",
    ]
