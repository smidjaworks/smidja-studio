"""A set's colour groups kept beside its hand work, and recolour as a set operation."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench import colours, operations
from sprite_workbench.edit import EditStage
from sprite_workbench.refusals import Invalid

RED, DARK_RED, BLUE, GREY = (200, 40, 44), (120, 24, 28), (40, 70, 170), (128, 128, 130)


def drawn(seed: int) -> Image.Image:
    """A frame with a red half in two shades, a blue band and a grey dot, on a see-through ground."""
    image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for x in range(2, 14):
        for y in range(2, 8):
            image.putpixel((x, y), (*(RED if (x + seed) % 3 else DARK_RED), 255))
        for y in range(8, 12):
            image.putpixel((x, y), (*BLUE, 255))
    image.putpixel((4, 13), (*GREY, 255))
    return image


@pytest.fixture()
def stage(tmp_path: Path) -> EditStage:
    folder = tmp_path / "frames" / "fox"
    folder.mkdir(parents=True)
    for index in range(3):
        drawn(index).save(folder / f"frame_{index:03d}.png")
    return EditStage(folder, output=tmp_path / "cutouts" / "fox")


def group_of(table, colour):
    wanted = "#{:02x}{:02x}{:02x}".format(*colour)
    return next(g for g in table["groups"] if wanted in [s["colour"] for s in g["shades"]])


def test_nothing_is_kept_until_the_groups_are_found(stage):
    assert colours.kept(stage.output) is None
    found = colours.find(stage)
    assert colours.kept(stage.output) == found
    assert found["frames"] == 3
    assert group_of(found, RED)["id"] == group_of(found, DARK_RED)["id"]
    assert group_of(found, RED)["id"] != group_of(found, BLUE)["id"]


def test_finding_hears_every_frame(stage):
    heard = []
    colours.find(stage, on_progress=lambda done, total: heard.append((done, total)))
    assert heard == [(1, 3), (2, 3), (3, 3)]


def test_the_table_is_not_taken_for_a_frame_s_kept_work(stage):
    colours.find(stage)
    assert stage.work()["frames"] == {} and stage.work()["set_aside"] == []


def test_a_name_and_a_lock_are_kept_and_outlive_finding_again(stage):
    found = colours.find(stage)
    reds = group_of(found, RED)
    reds["name"], reds["locked"] = "robe", True
    colours.keep(stage.output, found)
    again = colours.find(stage)
    assert group_of(again, RED)["name"] == "robe" and group_of(again, RED)["locked"] is True
    assert "name" not in group_of(again, BLUE)


def test_a_table_that_does_not_read_is_refused(stage):
    with pytest.raises(Invalid) as refused:
        colours.keep(stage.output, {"groups": [{"id": "robe", "shades": []}]})
    assert refused.value.code == "recolour.table_invalid"
    assert colours.kept(stage.output) is None


def test_recolour_is_an_operation_that_moves_one_group_and_writes_nothing(stage):
    found = colours.find(stage)
    reds = group_of(found, RED)
    knobs = {"name": "green robe", "groups": {reds["id"]: {"hue": 120}}}
    images, info = operations.run(stage, "recolour", None, knobs)
    assert len(images) == 3 and info["look"] == "green robe"
    before, after = drawn(0), images[0]
    assert after.getpixel((3, 9)) == (*BLUE, 255)  # the blue band is as it was
    assert after.getpixel((4, 13)) == (*GREY, 255)
    assert after.getpixel((0, 0)) == before.getpixel((0, 0))
    r, g, b, a = after.getpixel((3, 3))
    assert a == 255 and g > r and g > b
    # The frames on disk are untouched: the operation only answers pictures.
    assert Image.open(stage.paths[0]).convert("RGBA").tobytes() == before.tobytes()
    operation = operations.get("recolour")
    assert operation.suffix(knobs, info) == "green-robe"
    detail = operation.detail(knobs, info)
    assert next(iter(detail.values())) == "green robe"
    assert detail["recolour"]["table"] == found
    assert operation.role == "recoloured from" and operation.field == "recolour"


def test_a_locked_group_is_left_out_of_every_look(stage):
    found = colours.find(stage)
    reds = group_of(found, RED)
    reds["locked"] = True
    colours.keep(stage.output, found)
    images, info = operations.run(
        stage, "recolour", None, {"name": "green", "groups": {reds["id"]: {"hue": 120}}}
    )
    assert info["groups"] == {}
    assert images[0].tobytes() == drawn(0).tobytes()


def test_a_look_carrying_its_own_table_is_laid_on_a_set_that_never_found_its_groups(
    stage, tmp_path
):
    found = colours.find(stage)
    reds = group_of(found, RED)
    other = tmp_path / "frames" / "fox-run"
    other.mkdir()
    drawn(5).save(other / "frame_000.png")
    second = EditStage(other, output=tmp_path / "cutouts" / "fox-run")
    knobs = {"name": "green", "groups": {reds["id"]: {"hue": 120}}, "table": found}
    images, _ = operations.run(second, "recolour", None, knobs)
    r, g, b, _ = images[0].getpixel((3, 3))
    assert g > r and g > b
    assert colours.kept(second.output) is None


@pytest.mark.parametrize(
    "knobs, code",
    [
        ({"name": "", "groups": {}}, "recolour.look_name"),
        ({"name": "x", "groups": {"g1": {"hue": 999}}}, "recolour.look_invalid"),
        ({"name": "x", "groups": {"g99": {"hue": 10}}}, "recolour.look_invalid"),
        ({"name": "x", "groups": {}, "table": {"groups": "no"}}, "recolour.table_invalid"),
    ],
)
def test_a_look_that_does_not_read_is_refused(stage, knobs, code):
    with pytest.raises(Invalid) as refused:
        operations.run(stage, "recolour", None, knobs)
    assert refused.value.code == code


def test_recolour_without_a_look_says_what_it_needs(stage):
    with pytest.raises(Invalid) as refused:
        operations.run(stage, "recolour", None, None)
    assert refused.value.code == "edit.op_needs"
