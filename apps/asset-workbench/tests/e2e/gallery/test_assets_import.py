"""Import into the assets on the page (import canvas 2026-11-15): files chosen or dropped on the
place are kept at once and said in a toast, a file already held or refused is said by name, the
*from disk* chip finds them, and settings › assets chooses what comes in and whether the files
are listed first."""

from __future__ import annotations

import base64
import io
import re
import wave

from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import eventually, open_jobs, rendered


def _wav() -> bytes:
    """A fifth of a second of quiet: a sound the track tile can draw."""
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(8000)
        sound.writeframes(bytes(3200))
    return out.getvalue()


WAV = _wav()


def _png(shade: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (32, 24), (shade, 90, 160)).save(out, "PNG")
    return out.getvalue()


def _on_disk(tmp_path, **files: bytes) -> list[str]:
    """Files written to disk under their names (`fox_png=...` is `fox.png`), as paths."""
    paths = []
    for name, data in files.items():
        path = tmp_path / ".".join(name.rsplit("_", 1))
        path.write_bytes(data)
        paths.append(str(path))
    return paths


def _transfer(page, files: dict[str, bytes]):
    return page.evaluate_handle(
        """(files) => {
        const dt = new DataTransfer();
        for (const f of files) {
            const bytes = Uint8Array.from(atob(f.data), (c) => c.charCodeAt(0));
            dt.items.add(new File([bytes], f.name));
        }
        return dt;
    }""",
        [{"name": name, "data": base64.b64encode(data).decode()} for name, data in files.items()],
    )


def _open(page, workbench):
    page.goto(f"{workbench.base}/#/assets")
    expect(page.get_by_role("button", name="import…")).to_be_visible()


def _choose(page, paths):
    page.get_by_label("choose files to import").set_input_files(paths)


def _kept(workbench) -> list[dict]:
    return get_json(workbench.base, "/assets.json?q=state%3Akept&sort=oldest")["entries"]


def test_chosen_files_are_kept_at_once_and_the_place_shows_them(workbench, page, tmp_path):
    _open(page, workbench)

    _choose(page, _on_disk(tmp_path, fox_png=_png(40), jump_wav=WAV))

    expect(page.locator(".toast", has_text="2 imported and kept")).to_be_visible()
    expect(page.locator(".gallery-tile")).to_have_count(2)
    expect(page).to_have_url(re.compile(r"state=kept"))
    kept = _kept(workbench)
    assert sorted(entry["label"] for entry in kept) == ["fox", "jump"]
    assert all(entry["imported"] for entry in kept)
    assert page.problems == []


def test_a_file_already_here_and_a_refused_one_are_said_and_the_rest_comes_in(
    workbench, page, tmp_path
):
    post_json(
        workbench.base,
        "/assets/import",
        {"files": [{"name": "fox.png", "data": base64.b64encode(_png(40)).decode()}]},
    )
    _open(page, workbench)

    _choose(page, _on_disk(tmp_path, fox_png=_png(40), deer_png=_png(90), notes_txt=b"hello"))

    expect(
        page.locator(".toast", has_text="1 imported and kept · 1 was already here")
    ).to_be_visible()
    expect(page.locator(".toast", has_text="notes.txt is not a picture or a sound")).to_be_visible()
    assert sorted(entry["label"] for entry in _kept(workbench)) == ["deer", "fox"]


def test_files_dragged_over_the_place_dim_it_and_a_drop_imports_them(workbench, page):
    rendered(workbench)
    _open(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)
    place = page.locator(".stage.assets")
    transfer = _transfer(page, {"fox.png": _png(40), "deer.png": _png(90)})

    place.dispatch_event("dragover", {"dataTransfer": transfer})
    veil = page.locator(".drop-veil")
    expect(veil).to_contain_text("drop to import into assets")
    expect(veil).to_contain_text("2 files")
    box = veil.locator(".drop-veil-box").bounding_box()
    main = page.locator(".work-main").bounding_box()
    assert main["y"] <= box["y"] and box["y"] + box["height"] <= main["y"] + main["height"]

    place.dispatch_event("drop", {"dataTransfer": transfer})
    expect(veil).to_have_count(0)
    expect(page.locator(".toast", has_text="2 imported and kept")).to_be_visible()
    expect(page.locator(".gallery-tile")).to_have_count(2)  # the place went to what is kept
    assert page.problems == []


def test_the_from_disk_chip_finds_what_was_imported(workbench, page, tmp_path):
    rendered(workbench)
    _open(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)
    expect(page.locator(".fchip.from-disk")).to_have_count(0)  # nothing came from disk yet

    _choose(page, _on_disk(tmp_path, fox_png=_png(40)))
    expect(page.locator(".gallery-tile")).to_have_count(1)
    page.get_by_role("group", name="review state").get_by_role(
        "button", name=re.compile("^all")
    ).click()
    expect(page.locator(".gallery-tile")).to_have_count(9)

    chip = page.locator(".fchip.from-disk")
    expect(chip).to_contain_text("from disk")
    expect(chip).to_contain_text("1")
    chip.click()
    expect(page.locator(".gallery-tile")).to_have_count(1)
    expect(page).to_have_url(re.compile(r"imported(%3A|:)yes"))
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.get_by_role("region", name="file")).to_contain_text(
        re.compile(r"from disk\s*imported ")
    )


def test_a_kind_switched_off_is_not_offered_and_is_refused_by_name(workbench, page, tmp_path):
    post_json(workbench.base, "/settings", {"import_kinds": ["pictures"]})
    _open(page, workbench)

    chooser = page.get_by_label("choose files to import")
    assert ".wav" not in chooser.get_attribute("accept")
    place = page.locator(".stage.assets")
    transfer = _transfer(page, {"jump.wav": WAV, "fox.png": _png(40)})
    place.dispatch_event("dragover", {"dataTransfer": transfer})
    place.dispatch_event("drop", {"dataTransfer": transfer})

    expect(page.locator(".toast", has_text="1 imported and kept")).to_be_visible()
    expect(page.locator(".toast", has_text="jump.wav")).to_be_visible()
    assert [entry["label"] for entry in _kept(workbench)] == ["fox"]


def test_with_the_list_first_nothing_is_kept_until_import_is_pressed(workbench, page, tmp_path):
    post_json(workbench.base, "/settings", {"import_list_first": True})
    post_json(
        workbench.base,
        "/assets/import",
        {"files": [{"name": "fox.png", "data": base64.b64encode(_png(40)).decode()}]},
    )
    _open(page, workbench)

    _choose(page, _on_disk(tmp_path, fox_png=_png(40), deer_png=_png(90), notes_txt=b"hello"))

    dialog = page.get_by_role("dialog", name="import into assets")
    rows = dialog.get_by_role("list", name="files to import").get_by_role("listitem")
    expect(rows).to_have_count(3)
    expect(rows.nth(0)).to_contain_text("already in assets")
    expect(rows.nth(1)).to_contain_text("new")
    expect(rows.nth(1)).to_contain_text("32×24")
    expect(rows.nth(2)).to_contain_text("not a picture or a sound")
    expect(dialog).to_contain_text("1 of 3 will be imported and kept")
    assert len(_kept(workbench)) == 1  # the check kept nothing

    dialog.get_by_label("tags for all of them, optional").fill("hand drawn, fox")
    dialog.get_by_role("button", name="import 1").click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".toast", has_text="1 imported and kept")).to_be_visible()
    deer = next(entry for entry in _kept(workbench) if entry["label"] == "deer")
    assert sorted(deer["tags"]) == ["fox", "hand drawn"]
    assert page.problems == []


def test_settings_assets_holds_what_import_takes_and_one_kind_stays_on(workbench, page):
    page.goto(f"{workbench.base}/#/settings/library")

    takes = page.get_by_role("group", name="import takes")
    pictures, sounds = (
        takes.get_by_role("button", name="pictures"),
        takes.get_by_role("button", name="sounds"),
    )
    expect(pictures).to_have_attribute("aria-pressed", "true")
    expect(sounds).to_have_attribute("aria-pressed", "true")

    sounds.click()
    expect(sounds).to_have_attribute("aria-pressed", "false")
    pictures.click()  # the last one on stays on
    expect(pictures).to_have_attribute("aria-pressed", "true")
    expect(pictures).to_have_attribute("title", "at least one stays on")

    page.locator(".switch", has=page.get_by_label("list the files first")).click()

    def saved():
        settings = get_json(workbench.base, "/settings.json")
        return settings["import_kinds"] == ["pictures"] and settings["import_list_first"] is True

    eventually(saved)


def test_the_palette_opens_the_place_and_its_file_chooser(workbench, page):
    page.goto(f"{workbench.base}/#/catalog")
    expect(page.locator(".place-catalog.on")).to_be_visible()
    page.keyboard.press("Control+k")
    box = page.get_by_role("dialog", name="search everything")
    box.get_by_label("search everything").fill("import into assets")

    with page.expect_file_chooser() as chooser:
        box.locator(".cmdk-row", has_text="import into assets").click()

    assert chooser.value.is_multiple()
    expect(page).to_have_url(re.compile(r"#/assets"))


def test_a_pasted_picture_is_imported_and_a_paste_into_a_field_is_left_alone(workbench, page):
    rendered(workbench)
    _open(page, workbench)
    paste = """([target, transfer]) => target.dispatchEvent(
        new ClipboardEvent("paste", { clipboardData: transfer, bubbles: true, cancelable: true }))"""

    search = page.get_by_label("search the assets")
    search.focus()
    page.evaluate(paste, [search.element_handle(), _transfer(page, {"note.png": _png(10)})])
    page.evaluate(
        paste, [page.locator("body").element_handle(), _transfer(page, {"fox.png": _png(40)})]
    )

    expect(page.locator(".toast", has_text="1 imported and kept")).to_be_visible()
    assert [entry["label"] for entry in _kept(workbench)] == ["fox"]


def _many(tmp_path, count: int) -> list[str]:
    """`count` different pictures on disk: more than one request's worth when over twenty."""
    paths = []
    for at in range(count):
        path = tmp_path / f"tile{at:02d}.png"
        path.write_bytes(_png(at * 5))
        paths.append(str(path))
    return paths


def test_an_import_that_fails_part_way_shows_what_came_in_and_says_what_was_left(
    workbench, page, tmp_path
):
    _open(page, workbench)
    asked = []

    def second_fails(route):
        asked.append(route)
        if len(asked) == 2:
            route.abort()
        else:
            route.continue_()

    page.route("**/assets/import", second_fails)

    _choose(page, _many(tmp_path, 23))

    expect(page.locator(".toast", has_text="20 imported and kept")).to_be_visible()
    expect(page.locator(".toast", has_text="the import failed with 3 files left")).to_be_visible()
    expect(page.locator(".gallery-tile")).to_have_count(20)
    assert len(_kept(workbench)) == 20


def test_a_long_import_is_stopped_from_the_jobs_bar_between_two_requests(workbench, page, tmp_path):
    _open(page, workbench)
    held = []
    page.route("**/assets/import", lambda route: held.append(route))

    _choose(page, _many(tmp_path, 45))
    row = open_jobs(page).locator(".jstrip", has_text="import into assets")
    eventually(lambda: len(held) == 1)
    row.get_by_role("button", name="stop").click()
    held[0].continue_()

    expect(page.locator(".toast", has_text="20 imported and kept")).to_be_visible()
    expect(
        page.locator(".toast", has_text="the import was stopped with 25 files left")
    ).to_be_visible()
    expect(row).to_have_count(0)
    assert len(held) == 1 and len(_kept(workbench)) == 20
